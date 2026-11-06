"""Async Postgres/TimescaleDB access layer (asyncpg pool)."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path

import asyncpg

from .config import settings
from .registry import INDICATORS, SECTORS

log = logging.getLogger("argus.db")

_pool: asyncpg.Pool | None = None
_SCHEMA_PATH = Path(__file__).with_name("schema.sql")

# Statements that require the timescaledb extension; tolerated if it is absent so
# the app still runs against a vanilla Postgres for local experimentation.
_TIMESCALE_MARKERS = ("timescaledb", "create_hypertable", "add_retention_policy")


def pool() -> asyncpg.Pool:
    if _pool is None:  # pragma: no cover - defensive
        raise RuntimeError("DB pool not initialised; call db.connect() first")
    return _pool


async def connect() -> None:
    global _pool
    if _pool is not None:
        return
    _pool = await asyncpg.create_pool(
        dsn=settings.database_url,
        min_size=settings.db_pool_min,
        max_size=settings.db_pool_max,
        command_timeout=30,
    )
    log.info("connected to %s", settings.database_url.rsplit("@", 1)[-1])
    await _apply_schema()
    await _seed()


async def disconnect() -> None:
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None


async def _apply_schema() -> None:
    sql = _SCHEMA_PATH.read_text(encoding="utf-8")
    statements = [s.strip() for s in sql.split(";") if s.strip()]
    async with pool().acquire() as conn:
        for stmt in statements:
            try:
                await conn.execute(stmt)
            except asyncpg.PostgresError as exc:
                lowered = stmt.lower()
                if any(m in lowered for m in _TIMESCALE_MARKERS):
                    log.warning("skipping TimescaleDB statement (%s): %s",
                                exc.__class__.__name__, stmt.splitlines()[0])
                    continue
                raise
    log.info("schema applied (%d statements)", len(statements))


async def _seed() -> None:
    async with pool().acquire() as conn:
        for s in SECTORS:
            await conn.execute(
                """
                INSERT INTO entities (code, name, latitude, longitude, structural_prior)
                VALUES ($1, $2, $3, $4, $5)
                ON CONFLICT (code) DO UPDATE
                    SET name = EXCLUDED.name,
                        latitude = EXCLUDED.latitude,
                        longitude = EXCLUDED.longitude,
                        structural_prior = EXCLUDED.structural_prior
                """,
                s.code, s.name, s.lat, s.lon, s.structural_prior,
            )
        for i in INDICATORS:
            await conn.execute(
                """
                INSERT INTO indicators
                    (id, domain, label, unit, source, direction, refresh_seconds)
                VALUES ($1, $2, $3, $4, $5, $6, $7)
                ON CONFLICT (id) DO UPDATE
                    SET domain = EXCLUDED.domain,
                        label = EXCLUDED.label,
                        unit = EXCLUDED.unit,
                        source = EXCLUDED.source,
                        direction = EXCLUDED.direction,
                        refresh_seconds = EXCLUDED.refresh_seconds
                """,
                i.id, i.domain, i.label, i.unit, i.source, i.direction, i.refresh_seconds,
            )
    log.info("seeded %d sectors / %d indicators", len(SECTORS), len(INDICATORS))


# --------------------------------------------------------------------------- #
# Telemetry
# --------------------------------------------------------------------------- #
async def save_telemetry(
    rows: list[tuple[str, str, float]],
    ts: datetime | None = None,
) -> None:
    """rows: (entity_code, indicator_id, raw_value)."""
    if not rows:
        return
    ts = ts or datetime.now(timezone.utc)
    records = [(ts, ec, iid, val) for (ec, iid, val) in rows]
    async with pool().acquire() as conn:
        await conn.executemany(
            """
            INSERT INTO telemetry (time, entity_code, indicator_id, raw_value)
            VALUES ($1, $2, $3, $4)
            ON CONFLICT (time, entity_code, indicator_id) DO UPDATE
                SET raw_value = EXCLUDED.raw_value
            """,
            records,
        )


async def latest_telemetry(entity_code: str, indicator_id: str) -> asyncpg.Record | None:
    async with pool().acquire() as conn:
        return await conn.fetchrow(
            """
            SELECT time, raw_value FROM telemetry
            WHERE entity_code = $1 AND indicator_id = $2
            ORDER BY time DESC LIMIT 1
            """,
            entity_code, indicator_id,
        )


async def baseline_series(
    entity_code: str, indicator_id: str, window_days: int
) -> list[float]:
    async with pool().acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT raw_value FROM telemetry
            WHERE entity_code = $1 AND indicator_id = $2
              AND time >= now() - ($3 || ' days')::interval
            ORDER BY time
            """,
            entity_code, indicator_id, str(window_days),
        )
    return [r["raw_value"] for r in rows]


async def telemetry_history(
    entity_code: str, indicator_id: str, limit: int = 16
) -> list[float]:
    async with pool().acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT raw_value FROM telemetry
            WHERE entity_code = $1 AND indicator_id = $2
            ORDER BY time DESC LIMIT $3
            """,
            entity_code, indicator_id, limit,
        )
    return [r["raw_value"] for r in reversed(rows)]


# --------------------------------------------------------------------------- #
# Indicator live-status
# --------------------------------------------------------------------------- #
async def set_indicator_live(indicator_id: str, is_live: bool) -> None:
    async with pool().acquire() as conn:
        await conn.execute(
            "UPDATE indicators SET is_live = $2, last_ingest_at = now() WHERE id = $1",
            indicator_id, is_live,
        )


async def indicator_live_map() -> dict[str, bool]:
    async with pool().acquire() as conn:
        rows = await conn.fetch("SELECT id, is_live FROM indicators")
    return {r["id"]: r["is_live"] for r in rows}


# --------------------------------------------------------------------------- #
# Composite scores
# --------------------------------------------------------------------------- #
async def save_composite(
    entity_code: str,
    score: float,
    fast_layer: float | None,
    structural_prior: float,
    cluster_multiplier: float,
    data_completeness: float,
    ts: datetime | None = None,
) -> None:
    ts = ts or datetime.now(timezone.utc)
    async with pool().acquire() as conn:
        await conn.execute(
            """
            INSERT INTO composite_scores
                (time, entity_code, score, fast_layer, structural_prior,
                 cluster_multiplier, data_completeness)
            VALUES ($1, $2, $3, $4, $5, $6, $7)
            ON CONFLICT (time, entity_code) DO UPDATE
                SET score = EXCLUDED.score,
                    fast_layer = EXCLUDED.fast_layer,
                    structural_prior = EXCLUDED.structural_prior,
                    cluster_multiplier = EXCLUDED.cluster_multiplier,
                    data_completeness = EXCLUDED.data_completeness
            """,
            ts, entity_code, score, fast_layer, structural_prior,
            cluster_multiplier, data_completeness,
        )


async def latest_composite(entity_code: str) -> asyncpg.Record | None:
    async with pool().acquire() as conn:
        return await conn.fetchrow(
            """
            SELECT time, score, fast_layer, structural_prior,
                   cluster_multiplier, data_completeness
            FROM composite_scores
            WHERE entity_code = $1
            ORDER BY time DESC LIMIT 1
            """,
            entity_code,
        )


async def composite_history(entity_code: str, limit: int = 2) -> list[asyncpg.Record]:
    async with pool().acquire() as conn:
        rows = await conn.fetch(
            """
            SELECT time, score FROM composite_scores
            WHERE entity_code = $1
            ORDER BY time DESC LIMIT $2
            """,
            entity_code, limit,
        )
    return list(reversed(rows))


# --------------------------------------------------------------------------- #
# Logs & briefs
# --------------------------------------------------------------------------- #
async def save_log(domain_id: str, message: str, ts: datetime | None = None) -> None:
    ts = ts or datetime.now(timezone.utc)
    async with pool().acquire() as conn:
        await conn.execute(
            "INSERT INTO logs (time, domain_id, message) VALUES ($1, $2, $3)",
            ts, domain_id, message,
        )


async def latest_logs(limit: int = 20) -> list[asyncpg.Record]:
    async with pool().acquire() as conn:
        return await conn.fetch(
            "SELECT time, domain_id, message FROM logs ORDER BY time DESC LIMIT $1",
            limit,
        )


async def upsert_brief(
    brief_id: str, tag: str, headline: str, body: str,
    ref_sector_code: str, composite_score: float, ts: datetime | None = None,
) -> None:
    ts = ts or datetime.now(timezone.utc)
    async with pool().acquire() as conn:
        await conn.execute(
            """
            INSERT INTO briefs
                (id, time, tag, headline, body, ref_sector_code, composite_score)
            VALUES ($1, $2, $3, $4, $5, $6, $7)
            ON CONFLICT (id) DO NOTHING
            """,
            brief_id, ts, tag, headline, body, ref_sector_code, composite_score,
        )


async def latest_briefs(limit: int = 12) -> list[asyncpg.Record]:
    async with pool().acquire() as conn:
        return await conn.fetch(
            """
            SELECT id, time, tag, headline, body, ref_sector_code, composite_score
            FROM briefs ORDER BY time DESC LIMIT $1
            """,
            limit,
        )
