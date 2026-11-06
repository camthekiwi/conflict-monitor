"""Background ingestion + scoring scheduler (pure asyncio, no external cron)."""

from __future__ import annotations

import asyncio
import logging

from ..config import settings
from ..scoring import recompute_all
from .fred import ingest_fred
from .gdelt import ingest_gdelt
from .portwatch import ingest_portwatch

log = logging.getLogger("argus.scheduler")

_tasks: list[asyncio.Task] = []


async def _safe(coro_fn, name: str) -> None:
    try:
        await coro_fn()
    except Exception:  # noqa: BLE001
        log.exception("%s worker raised", name)


async def _fast_tier_loop() -> None:
    while True:
        await _safe(ingest_gdelt, "gdelt")
        await _safe(ingest_fred, "fred")
        await asyncio.sleep(settings.fast_tier_interval)


async def _slow_tier_loop() -> None:
    while True:
        await _safe(ingest_portwatch, "portwatch")
        await asyncio.sleep(settings.slow_tier_interval)


async def _scoring_loop() -> None:
    while True:
        await _safe(recompute_all, "scoring")
        await asyncio.sleep(settings.sync_interval)


async def run_startup_wave() -> None:
    """One ingestion pass + first score, run in the background so the API can
    start serving immediately."""
    await _safe(ingest_gdelt, "gdelt")
    await _safe(ingest_fred, "fred")
    await _safe(ingest_portwatch, "portwatch")
    await _safe(recompute_all, "scoring")
    log.info("startup ingestion wave complete")


def start() -> None:
    loop = asyncio.get_event_loop()
    _tasks.append(loop.create_task(run_startup_wave()))
    _tasks.append(loop.create_task(_fast_tier_loop()))
    _tasks.append(loop.create_task(_slow_tier_loop()))
    _tasks.append(loop.create_task(_scoring_loop()))
    log.info("scheduler started (fast=%ss slow=%ss scoring=%ss)",
             settings.fast_tier_interval, settings.slow_tier_interval,
             settings.sync_interval)


async def stop() -> None:
    for t in _tasks:
        t.cancel()
    await asyncio.gather(*_tasks, return_exceptions=True)
    _tasks.clear()
