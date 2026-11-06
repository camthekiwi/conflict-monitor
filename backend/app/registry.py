"""Static registries: monitored theaters, indicators, domains, weights.

This is the single source of truth for the seed data. The scoring engine and the
ingestion workers both import from here.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Sector:
    code: str
    name: str
    lat: float
    lon: float
    structural_prior: float  # 0-100 slow structural base rate (PITF/UCDP-derived)
    # PortWatch chokepoint name fragments that geographically belong to this theater.
    chokepoints: tuple[str, ...] = ()


@dataclass(frozen=True)
class Indicator:
    id: str
    domain: str
    label: str
    unit: str
    source: str
    # +1 : higher raw value => higher risk.  -1 : lower raw value => higher risk.
    direction: int
    refresh_seconds: int


@dataclass(frozen=True)
class Domain:
    id: str
    label: str
    weight: float
    # Human-readable description of the feed backing this domain, shown in the
    # provenance panel.
    source: str


# --------------------------------------------------------------------------- #
# Theaters (Tier-1 registry)
# --------------------------------------------------------------------------- #
SECTORS: tuple[Sector, ...] = (
    Sector("HZ", "Strait of Hormuz", 26.6, 56.3, 45.0, ("hormuz",)),
    Sector("BM", "Bab el-Mandeb", 12.6, 43.3, 50.0, ("bab-el-mandeb", "bab el-mandeb", "mandeb")),
    Sector("TS", "Taiwan Strait", 24.4, 119.5, 40.0, ("taiwan",)),
    Sector("SC", "South China Sea", 12.0, 113.0, 35.0, ("malacca", "south china", "luzon")),
    Sector("UK", "Ukraine Frontier", 48.3, 38.0, 65.0, ()),
    Sector("KP", "Korean Peninsula", 37.9, 126.7, 30.0, ()),
    Sector("KB", "Kashmir Border", 34.2, 74.5, 48.0, ()),
    Sector("IG", "Israel-Gaza Border", 31.5, 34.4, 70.0, ("suez",)),
)

SECTOR_BY_CODE: dict[str, Sector] = {s.code: s for s in SECTORS}


# --------------------------------------------------------------------------- #
# Domains and their weights.  Weights sum to 1.0.  The fast behavioral layer
# renormalizes over whichever domains actually have a live feed for a theater —
# missing feeds are never padded with synthetic values.
# --------------------------------------------------------------------------- #
DOMAINS: tuple[Domain, ...] = (
    Domain("mil", "MILITARY / OSINT", 0.28, "GDELT 2.0 event tempo"),
    Domain("mar", "MARITIME", 0.18, "IMF PortWatch chokepoint transits"),
    Domain("mkt", "MARKETS", 0.12, "FRED VIX (CBOE volatility)"),
    Domain("osi", "OSINT / MEDIA", 0.10, "GDELT 2.0 average tone"),
    Domain("avi", "AVIATION", 0.12, "OpenSky Network (Phase 2)"),
    Domain("dip", "DIPLOMATIC", 0.12, "UCDP candidate events (Phase 2)"),
    Domain("cyb", "CYBER", 0.08, "CISA advisories (Phase 2)"),
)

DOMAIN_BY_ID: dict[str, Domain] = {d.id: d for d in DOMAINS}
DOMAIN_WEIGHTS: dict[str, float] = {d.id: d.weight for d in DOMAINS}


# --------------------------------------------------------------------------- #
# Indicators.  Only indicators wired to a Phase-1 feed (GDELT, PortWatch, FRED)
# can ever go live; the rest stay NO LIVE FEED until their worker lands.
# --------------------------------------------------------------------------- #
INDICATORS: tuple[Indicator, ...] = (
    Indicator("mil_gdelt_tempo", "mil", "MILITARY / OSINT", "EVT/15M", "GDELT 2.0", +1, 900),
    Indicator("mil_gdelt_goldstein", "mil", "MILITARY / OSINT", "GOLDSTEIN", "GDELT 2.0", -1, 900),
    Indicator("osi_gdelt_tone", "osi", "OSINT / MEDIA", "AVGTONE", "GDELT 2.0", -1, 900),
    Indicator("mkt_fred_vix", "mkt", "MARKETS", "IDX", "FRED VIXCLS", +1, 900),
    Indicator("mar_portwatch_transit", "mar", "MARITIME", "TRANSITS/D", "IMF PortWatch", -1, 21600),
    # Phase-2 placeholders (no worker yet -> never marked live).
    Indicator("avi_opensky_dev", "avi", "AVIATION", "% DEV", "OpenSky Network", -1, 300),
    Indicator("dip_ucdp_events", "dip", "DIPLOMATIC", "EVENTS", "UCDP GED", +1, 86400),
    Indicator("cyb_cisa_alerts", "cyb", "CYBER", "INDEX", "CISA RSS", +1, 3600),
)

INDICATOR_BY_ID: dict[str, Indicator] = {i.id: i for i in INDICATORS}


def indicators_for_domain(domain_id: str) -> list[Indicator]:
    return [i for i in INDICATORS if i.domain == domain_id]


SCORING_VERSION = "v2.0.0-two-speed-zscore"
PROVENANCE_NOTICE = (
    "Open-source aggregated indicator composite. Not a proprietary war forecast. "
    "Domains without a live feed fall back to NO LIVE FEED and are excluded from "
    "the score — missing data is never padded with synthetic values."
)
