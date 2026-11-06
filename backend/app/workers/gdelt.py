"""GDELT 2.0 ingestion — global event tempo, Goldstein tone, media tone.

Pulls the newest 15-minute Events export, geolocates each event to the nearest
monitored theater (<= match radius) and records:

  * mil_gdelt_tempo      — count of material-conflict events in the window
  * mil_gdelt_goldstein  — mean Goldstein score of matched events
  * osi_gdelt_tone       — mean article tone of matched events

Cross-platform: the export ZIP is read with the stdlib ``zipfile`` module — no
shelling out to PowerShell/unzip.
"""

from __future__ import annotations

import io
import logging
import statistics
import zipfile

import httpx

from .. import db
from ..config import settings
from ..registry import SECTORS
from .geo import distance_km

log = logging.getLogger("argus.worker.gdelt")

# 0-based column offsets in the GDELT 2.0 Events export.
_COL_EVENT_ROOT = 28
_COL_QUADCLASS = 29
_COL_GOLDSTEIN = 30
_COL_AVGTONE = 34
_COL_ACTION_LAT = 56
_COL_ACTION_LON = 57
_MIN_COLS = 58

_CONFLICT_ROOTS = {"14", "15", "16", "17", "18", "19", "20"}


def _to_float(value: str) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


async def _fetch_latest_csv(client: httpx.AsyncClient) -> bytes:
    manifest = (await client.get(settings.gdelt_lastupdate_url)).text
    first_line = manifest.splitlines()[0].strip()
    parts = first_line.split()
    if len(parts) < 3 or not parts[2].startswith("http"):
        raise ValueError(f"unexpected GDELT manifest line: {first_line!r}")
    zip_url = parts[2]
    log.info("downloading %s", zip_url.rsplit("/", 1)[-1])
    zip_bytes = (await client.get(zip_url)).content
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        name = next((n for n in zf.namelist() if n.lower().endswith(".csv")), None)
        if name is None:
            raise ValueError("no CSV member in GDELT export zip")
        return zf.read(name)


async def ingest_gdelt() -> None:
    try:
        async with httpx.AsyncClient(timeout=60, follow_redirects=True) as client:
            csv_bytes = await _fetch_latest_csv(client)
    except Exception:  # noqa: BLE001 - worker must never crash the scheduler
        log.exception("GDELT fetch failed")
        return

    text = csv_bytes.decode("latin-1", errors="replace")

    tempo: dict[str, int] = {s.code: 0 for s in SECTORS}
    goldstein: dict[str, list[float]] = {s.code: [] for s in SECTORS}
    tone: dict[str, list[float]] = {s.code: [] for s in SECTORS}
    matched = 0

    for line in text.splitlines():
        if not line:
            continue
        cols = line.split("\t")
        if len(cols) < _MIN_COLS:
            continue
        lat = _to_float(cols[_COL_ACTION_LAT])
        lon = _to_float(cols[_COL_ACTION_LON])
        if lat is None or lon is None:
            continue

        g = _to_float(cols[_COL_GOLDSTEIN])
        t = _to_float(cols[_COL_AVGTONE])
        root = cols[_COL_EVENT_ROOT].strip()
        quad = cols[_COL_QUADCLASS].strip()
        is_conflict = root in _CONFLICT_ROOTS or quad == "4"

        for s in SECTORS:
            if distance_km(lat, lon, s.lat, s.lon) > settings.event_match_radius_km:
                continue
            matched += 1
            if is_conflict:
                tempo[s.code] += 1
            if g is not None:
                goldstein[s.code].append(g)
            if t is not None:
                tone[s.code].append(t)

    rows: list[tuple[str, str, float]] = []
    for s in SECTORS:
        # Tempo is always recorded — zero conflict events is a real observation.
        rows.append((s.code, "mil_gdelt_tempo", float(tempo[s.code])))
        if goldstein[s.code]:
            rows.append((s.code, "mil_gdelt_goldstein",
                         round(statistics.fmean(goldstein[s.code]), 3)))
        if tone[s.code]:
            rows.append((s.code, "osi_gdelt_tone",
                         round(statistics.fmean(tone[s.code]), 3)))

    await db.save_telemetry(rows)
    await db.set_indicator_live("mil_gdelt_tempo", True)
    await db.set_indicator_live("mil_gdelt_goldstein",
                                any(goldstein[s.code] for s in SECTORS))
    await db.set_indicator_live("osi_gdelt_tone",
                                any(tone[s.code] for s in SECTORS))

    hottest = max(SECTORS, key=lambda s: tempo[s.code])
    if tempo[hottest.code] > 0:
        await db.save_log(
            "mil",
            f"GDELT: {tempo[hottest.code]} material-conflict events near "
            f"{hottest.name} in last 15m export ({matched} geo-matched total)",
        )
    log.info("GDELT ingest ok — %d geo-matched event/sector pairs", matched)
