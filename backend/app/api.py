"""HTTP routes."""

from __future__ import annotations

from fastapi import APIRouter

from . import db
from .config import settings
from .registry import INDICATORS
from .schemas import DashboardState, HealthResponse, MethodologyResponse
from .state import build_state, methodology

router = APIRouter(prefix="/api")


@router.get("/state", response_model=DashboardState)
async def get_state() -> DashboardState:
    """Current composite scores + domain breakdown. Polled by the UI every 30s."""
    return await build_state()


@router.get("/methodology", response_model=MethodologyResponse)
async def get_methodology() -> MethodologyResponse:
    return methodology()


@router.get("/health", response_model=HealthResponse)
async def get_health() -> HealthResponse:
    db_ok = True
    try:
        async with db.pool().acquire() as conn:
            await conn.fetchval("SELECT 1")
    except Exception:  # noqa: BLE001
        db_ok = False

    live_map = await db.indicator_live_map() if db_ok else {}
    async with db.pool().acquire() as conn:
        rows = await conn.fetch("SELECT id, last_ingest_at FROM indicators") if db_ok else []

    return HealthResponse(
        status="ok" if db_ok else "degraded",
        db=db_ok,
        liveIndicators=sorted(i for i, live in live_map.items() if live),
        lastIngest={
            r["id"]: (r["last_ingest_at"].isoformat() if r["last_ingest_at"] else None)
            for r in rows
        },
    )
