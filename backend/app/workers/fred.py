"""FRED VIX ingestion — market-macro layer.

The CBOE Volatility Index (series VIXCLS) is a global signal, so the same reading
is written to the MARKETS domain of every theater. Requires a free FRED API key;
without one the MARKETS domain stays NO LIVE FEED (never padded).
"""

from __future__ import annotations

import logging

import httpx

from .. import db
from ..config import settings
from ..registry import SECTORS

log = logging.getLogger("argus.worker.fred")


async def ingest_fred() -> None:
    if not settings.fred_api_key:
        log.info("no FRED_API_KEY configured — MARKETS domain stays NO LIVE FEED")
        await db.set_indicator_live("mkt_fred_vix", False)
        return

    params = {
        "series_id": "VIXCLS",
        "api_key": settings.fred_api_key,
        "file_type": "json",
        "sort_order": "desc",
        "limit": "1",
    }
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.get(settings.fred_series_url, params=params)
            resp.raise_for_status()
            data = resp.json()
    except Exception as exc:  # noqa: BLE001
        # httpx errors quote the request URL, which holds the API key, so never log the
        # message or traceback here.
        status = exc.response.status_code if isinstance(exc, httpx.HTTPStatusError) else "none"
        log.error("FRED fetch failed (%s, HTTP status %s)", type(exc).__name__, status)
        await db.set_indicator_live("mkt_fred_vix", False)
        return

    obs = (data.get("observations") or [])
    value = None
    for o in obs:
        try:
            value = float(o["value"])
            break
        except (KeyError, TypeError, ValueError):
            continue

    if value is None:
        log.warning("FRED returned no numeric VIX observation")
        await db.set_indicator_live("mkt_fred_vix", False)
        return

    rows = [(s.code, "mkt_fred_vix", value) for s in SECTORS]
    await db.save_telemetry(rows)
    await db.set_indicator_live("mkt_fred_vix", True)
    await db.save_log("mkt", f"FRED VIX = {value:.2f} applied to all theaters")
    log.info("FRED ingest ok — VIX %.2f", value)
