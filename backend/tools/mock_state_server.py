"""Dev-only mock of the ARGUS-9 API.

Serves a shape-valid /api/state and /api/methodology (built from the real Pydantic
schemas + registry) so the frontend can be run without TimescaleDB. NOT part of
the product — the numbers here are fabricated for UI development only.

    python -m tools.mock_state_server        # from backend/, listens on :8000
"""

from __future__ import annotations

import json
import random
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from app.registry import DOMAINS, SECTORS
from app.schemas import (
    BriefCard,
    DashboardState,
    DomainIndicatorRef,
    DomainTelemetry,
    LogLine,
    Sector,
    SectorDomainDetail,
)
from app.scoring_core import band_for
from app.state import methodology

random.seed(9)
_LIVE_DOMAINS = {"mil", "mar", "mkt", "osi"}
_SOURCE = {
    "mil": "GDELT 2.0", "mar": "IMF PortWatch", "mkt": "FRED VIXCLS",
    "osi": "GDELT 2.0",
}


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _build_state() -> DashboardState:
    sectors: list[Sector] = []
    composites: list[float] = []
    for s in SECTORS:
        breakdown: dict[str, SectorDomainDetail] = {}
        live_scores: list[tuple[float, float]] = []
        for d in DOMAINS:
            if d.id in _LIVE_DOMAINS and random.random() > 0.15:
                score = round(random.uniform(20, 92), 1)
                breakdown[d.id] = SectorDomainDetail(
                    status="ACTIVE", score=score, band=band_for(score),
                    weight=d.weight,
                    indicators=[DomainIndicatorRef(source=_SOURCE.get(d.id, d.source))],
                    note=None,
                )
                live_scores.append((score, d.weight))
            else:
                breakdown[d.id] = SectorDomainDetail(
                    status="NO_LIVE_FEED", score=None, band=None, weight=d.weight,
                    indicators=[], note="Baselining (8+ samples needed)"
                    if d.id in _LIVE_DOMAINS else "Phase 2 feed",
                )
        lw = sum(w for _, w in live_scores)
        fast = round(sum(sc * w for sc, w in live_scores) / lw, 1) if lw else None
        composite = round(0.35 * s.structural_prior + 0.65 * (fast or s.structural_prior))
        completeness = round(lw / sum(x.weight for x in DOMAINS), 3)
        prev = composite + random.randint(-4, 4)
        sectors.append(Sector(
            code=s.code, name=s.name, latitude=s.lat, longitude=s.lon,
            risk=float(composite), prevRisk=float(prev), delta=float(composite - prev),
            band=band_for(composite), lastUpdated=_now(),
            structuralPrior=s.structural_prior, fastLayerScore=fast,
            clusterMultiplier=1.0, dataCompleteness=completeness,
            domainBreakdown=breakdown,
            integratedSources=["GDELT 2.0", "IMF PortWatch", "FRED VIXCLS"],
            unintegratedSources=["OpenSky Network", "UCDP GED", "CISA RSS"],
            scoringVersion="v2.0.0-two-speed-zscore",
            provenanceNotice=(
                "Open-source aggregated indicator composite. Not a proprietary war "
                "forecast. Missing feeds are shown as NO LIVE FEED, never padded."
            ),
        ))
        composites.append(composite)

    comp = round(sum(composites) / len(composites))
    domains = [
        DomainTelemetry(
            id=d.id, label=d.label,
            unit="RISK" if d.id in _LIVE_DOMAINS else "—",
            value=round(random.uniform(30, 80), 1) if d.id in _LIVE_DOMAINS else 0.0,
            prevValue=0.0, delta=0.0,
            status=band_for(55) if d.id in _LIVE_DOMAINS else "NOMINAL",
            history=[round(random.uniform(20, 90), 1) for _ in range(16)]
            if d.id in _LIVE_DOMAINS else [],
            lastUpdated=_now(), isLive=d.id in _LIVE_DOMAINS,
        )
        for d in DOMAINS
    ]
    return DashboardState(
        generatedAt=_now(), compositeRisk=float(comp), prevComposite=float(comp - 1),
        bandName=band_for(comp),
        assessmentText="MOCK DATA — cross-domain anomaly clustering detected.",
        dataCompleteness=round(sum(s.dataCompleteness for s in sectors) / len(sectors), 3),
        sectors=sectors, domains=domains,
        logs=[
            LogLine(timestamp=_now(), domainId="mil",
                    message="GDELT: 14 material-conflict events near Taiwan Strait"),
            LogLine(timestamp=_now(), domainId="mkt", message="FRED VIX = 21.4"),
            LogLine(timestamp=_now(), domainId="mar",
                    message="PortWatch daily transit volume ingested for HZ, BM, TS, SC"),
        ],
        briefs=[
            BriefCard(id="brf_TS_mock", tag="ESCALATION", timestamp=_now(),
                      headline="Taiwan Strait crossed ELEVATED -> HIGH",
                      body="Composite moved to 74/100 (structural prior 40, fast layer 92).",
                      refSectorCode="TS", compositeScore=74.0),
        ],
    )


class Handler(BaseHTTPRequestHandler):
    def _send(self, payload: str) -> None:
        body = payload.encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        if self.path.startswith("/api/state"):
            self._send(_build_state().model_dump_json())
        elif self.path.startswith("/api/methodology"):
            self._send(methodology().model_dump_json())
        elif self.path.startswith("/api/health"):
            self._send(json.dumps({"status": "ok", "db": False,
                                   "liveIndicators": [], "lastIngest": {}}))
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, *_: object) -> None:
        pass


if __name__ == "__main__":
    print("mock ARGUS-9 API on http://localhost:8000  (Ctrl+C to stop)")
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
