"""IMF PortWatch ingestion — maritime chokepoint transit tempo.

PortWatch publishes a daily ArcGIS FeatureServer of vessel transit calls through
the world's maritime chokepoints. We take the most recent daily record for each
chokepoint that maps to a monitored theater and store it as the MARITIME domain
indicator. Landlocked theaters (and any chokepoint we can't match) simply stay
NO LIVE FEED.

Field names on the public layer have shifted over time, so lookups are done
defensively against a set of candidate names; if none match, the domain is left
NO LIVE FEED rather than guessed.
"""

from __future__ import annotations

import logging

import httpx

from .. import db
from ..config import settings
from ..registry import SECTORS

log = logging.getLogger("argus.worker.portwatch")

_DATE_FIELDS = ("date", "Date", "DATE", "obs_date", "record_date")
_NAME_FIELDS = ("portname", "chokepoint", "Chokepoint", "CHOKEPOINT", "name", "NAME")
_VOLUME_FIELDS = (
    "n_transit_calls", "n_transits", "transit_calls", "n_total",
    "vessel_count", "portcalls", "n_portcalls", "num_transits",
)


def _pick(attrs: dict, candidates: tuple[str, ...]):
    for key in candidates:
        if key in attrs and attrs[key] is not None:
            return attrs[key]
    return None


async def ingest_portwatch() -> None:
    params = {
        "where": "1=1",
        "outFields": "*",
        "f": "json",
        "resultRecordCount": "2000",
        "orderByFields": "date DESC",
    }
    try:
        async with httpx.AsyncClient(timeout=45) as client:
            resp = await client.get(settings.portwatch_chokepoints_url, params=params)
            resp.raise_for_status()
            payload = resp.json()
    except Exception:  # noqa: BLE001
        log.exception("PortWatch fetch failed")
        await db.set_indicator_live("mar_portwatch_transit", False)
        return

    features = payload.get("features") or []
    if not features:
        log.warning("PortWatch returned no features")
        await db.set_indicator_live("mar_portwatch_transit", False)
        return

    # newest record per chokepoint name
    newest: dict[str, tuple[str, float]] = {}
    for feat in features:
        attrs = feat.get("attributes") or {}
        name = _pick(attrs, _NAME_FIELDS)
        vol = _pick(attrs, _VOLUME_FIELDS)
        date_val = _pick(attrs, _DATE_FIELDS)
        if name is None or vol is None:
            continue
        try:
            vol_f = float(vol)
        except (TypeError, ValueError):
            continue
        key = str(name).strip().lower()
        stamp = str(date_val)
        if key not in newest or stamp > newest[key][0]:
            newest[key] = (stamp, vol_f)

    if not newest:
        log.warning("PortWatch: could not locate name/volume fields on layer")
        await db.set_indicator_live("mar_portwatch_transit", False)
        return

    rows: list[tuple[str, str, float]] = []
    matched_sectors: list[str] = []
    for s in SECTORS:
        if not s.chokepoints:
            continue
        total = 0.0
        hits = 0
        for cp_name, (_, vol) in newest.items():
            if any(frag in cp_name for frag in s.chokepoints):
                total += vol
                hits += 1
        if hits:
            rows.append((s.code, "mar_portwatch_transit", round(total, 2)))
            matched_sectors.append(s.code)

    if not rows:
        log.warning("PortWatch: no chokepoints matched monitored theaters")
        await db.set_indicator_live("mar_portwatch_transit", False)
        return

    await db.save_telemetry(rows)
    await db.set_indicator_live("mar_portwatch_transit", True)
    await db.save_log(
        "mar",
        f"PortWatch daily transit volume ingested for {', '.join(matched_sectors)}",
    )
    log.info("PortWatch ingest ok — %d theaters matched", len(rows))
