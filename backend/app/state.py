"""Assemble the DashboardState payload the frontend polls (read-only)."""

from __future__ import annotations

import statistics
from datetime import datetime, timezone

from . import db
from .config import settings
from .registry import (
    DOMAINS,
    INDICATOR_BY_ID,
    INDICATORS,
    PROVENANCE_NOTICE,
    SCORING_VERSION,
    SECTORS,
    indicators_for_domain,
)
from .schemas import (
    BriefCard,
    DashboardState,
    DomainIndicatorRef,
    DomainTelemetry,
    LogLine,
    MethodologyResponse,
    Sector,
    SectorDomainDetail,
)
from .scoring import assessment_for, band_for, recompute_all, score_sector

_ISO = "%Y-%m-%dT%H:%M:%S.%fZ"


def _iso(dt: datetime | None) -> str:
    dt = dt or datetime.now(timezone.utc)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).strftime(_ISO)


async def build_state() -> DashboardState:
    live_map = await db.indicator_live_map()
    now = datetime.now(timezone.utc)

    sector_models: list[Sector] = []
    composites: list[float] = []
    prev_composites: list[float] = []
    completeness_vals: list[float] = []
    # domain_id -> list of ACTIVE per-sector scores, for the SIGNAL FEED aggregate
    domain_active_scores: dict[str, list[float]] = {d.id: [] for d in DOMAINS}

    for sector in SECTORS:
        s = await score_sector(sector, live_map)

        prev_row = await db.latest_composite(sector.code)
        prev_risk = float(prev_row["score"]) if prev_row else s.composite
        last_updated = _iso(prev_row["time"] if prev_row else now)

        breakdown: dict[str, SectorDomainDetail] = {}
        for d_id, dr in s.domains.items():
            breakdown[d_id] = SectorDomainDetail(
                status=dr.status,
                score=dr.score,
                band=dr.band,
                weight=dr.weight,
                indicators=[DomainIndicatorRef(source=src) for src in dr.sources],
                note=dr.note,
            )
            if dr.status == "ACTIVE" and dr.score is not None:
                domain_active_scores[d_id].append(dr.score)

        integrated = sorted({
            INDICATOR_BY_ID[i_id].source
            for i_id, live in live_map.items()
            if live and i_id in INDICATOR_BY_ID
        })
        unintegrated = sorted({
            ind.source for ind in INDICATORS if not live_map.get(ind.id)
        } - set(integrated))

        sector_models.append(Sector(
            code=sector.code,
            name=sector.name,
            latitude=sector.lat,
            longitude=sector.lon,
            risk=s.composite,
            prevRisk=prev_risk,
            delta=round(s.composite - prev_risk, 1),
            band=band_for(s.composite),
            lastUpdated=last_updated,
            structuralPrior=s.structural_prior,
            fastLayerScore=s.fast_layer,
            clusterMultiplier=s.cluster_multiplier,
            dataCompleteness=s.data_completeness,
            domainBreakdown=breakdown,
            integratedSources=integrated,
            unintegratedSources=unintegrated,
            scoringVersion=SCORING_VERSION,
            provenanceNotice=PROVENANCE_NOTICE,
        ))
        composites.append(s.composite)
        prev_composites.append(prev_risk)
        completeness_vals.append(s.data_completeness)

    composite_risk = round(statistics.fmean(composites)) if composites else 0.0
    prev_composite = round(statistics.fmean(prev_composites)) if prev_composites else 0.0
    band = band_for(composite_risk)
    mean_completeness = (
        round(statistics.fmean(completeness_vals), 3) if completeness_vals else 0.0
    )

    domains = await _build_domain_feed(live_map, domain_active_scores)
    logs = [
        LogLine(timestamp=_iso(r["time"]), domainId=r["domain_id"], message=r["message"])
        for r in await db.latest_logs(20)
    ]
    briefs = [
        BriefCard(
            id=r["id"], tag=r["tag"], timestamp=_iso(r["time"]),
            headline=r["headline"], body=r["body"],
            refSectorCode=r["ref_sector_code"], compositeScore=float(r["composite_score"]),
        )
        for r in await db.latest_briefs(12)
    ]

    return DashboardState(
        generatedAt=_iso(now),
        compositeRisk=composite_risk,
        prevComposite=prev_composite,
        bandName=band,
        assessmentText=assessment_for(band),
        dataCompleteness=mean_completeness,
        sectors=sector_models,
        domains=domains,
        logs=logs,
        briefs=briefs,
    )


async def _build_domain_feed(
    live_map: dict[str, bool], domain_active_scores: dict[str, list[float]]
) -> list[DomainTelemetry]:
    feed: list[DomainTelemetry] = []
    for d in DOMAINS:
        indicators = indicators_for_domain(d.id)
        is_live = any(live_map.get(i.id) for i in indicators)
        scores = domain_active_scores.get(d.id, [])
        value = round(statistics.fmean(scores), 1) if scores else 0.0

        # Sparkline: real trailing normalized risk isn't stored per-domain, so use
        # the raw history of the domain's primary indicator on its hottest theater.
        history: list[float] = []
        primary = indicators[0].id if indicators else None
        if is_live and primary:
            best_code = None
            best_val = -1.0
            for code, _ in [(s.code, s.name) for s in SECTORS]:
                row = await db.latest_telemetry(code, primary)
                if row and row["raw_value"] > best_val:
                    best_val, best_code = row["raw_value"], code
            if best_code:
                history = await db.telemetry_history(best_code, primary, 16)

        last_row = None
        if primary:
            for s in SECTORS:
                r = await db.latest_telemetry(s.code, primary)
                if r and (last_row is None or r["time"] > last_row["time"]):
                    last_row = r

        feed.append(DomainTelemetry(
            id=d.id,
            label=d.label,
            unit="RISK" if is_live else "—",
            value=value,
            prevValue=value,
            delta=0.0,
            status=band_for(value) if is_live else "NOMINAL",
            history=history,
            lastUpdated=_iso(last_row["time"] if last_row else None),
            isLive=is_live,
        ))
    return feed


def methodology() -> MethodologyResponse:
    return MethodologyResponse(
        version=SCORING_VERSION,
        title="ARGUS-9 Two-Speed Risk Model",
        structuralPriorWeight=settings.structural_weight,
        behavioralWeight=settings.behavioral_weight,
        normalization=(
            "Each indicator is z-score normalized against its own trailing "
            f"{settings.baseline_window_days}-day baseline "
            f"(minimum {settings.min_baseline_samples} samples), then mapped to a "
            "0-100 risk via a logistic squash."
        ),
        domainWeights={d.id: d.weight for d in DOMAINS},
        clusteringSynergyPenalty=(
            f">= {settings.cluster_spike_threshold} live domains above "
            f"{settings.spike_risk_level:.0f} risk trigger a "
            f"+{settings.cluster_spike_step:.0%} per extra domain multiplier."
        ),
        deEscalationLag=(
            f"When the fast layer falls, {settings.deescalation_retain:.0%} of the "
            "previous value is retained; escalation is applied immediately."
        ),
        missingDataPolicy=(
            "Domains without a live feed report NO LIVE FEED and are excluded from "
            "the fast layer (weight renormalized over live domains). Missing data is "
            "never padded with synthetic values; dataCompleteness reports the live "
            "fraction of domain weight."
        ),
    )


async def recompute_and_build() -> DashboardState:
    await recompute_all()
    return await build_state()
