"""Two-Speed Risk Model.

composite = structural_weight * structural_prior
          + behavioral_weight * fast_layer

The fast layer is a weighted mean of z-score-normalized domain risks, taken ONLY
over domains that have a live feed with enough history to baseline. Domains
without a live feed are reported as NO LIVE FEED and contribute nothing — missing
data is never replaced with a synthetic number. The behavioral weight is
renormalized over the live domains so the score stays on a 0-100 scale, and
`data_completeness` records how much of the domain weight was actually backed by
live data.
"""

from __future__ import annotations

import logging
import statistics
from dataclasses import dataclass
from datetime import datetime, timezone

from . import db
from .config import settings
from .registry import (
    DOMAINS,
    PROVENANCE_NOTICE,
    SCORING_VERSION,
    SECTORS,
    Sector,
    indicators_for_domain,
)
from .scoring_core import (
    BAND_ORDER,
    assessment_for,
    band_for,
    clamp as _clamp,
    cluster_multiplier as _cluster_multiplier,
    zscore_to_risk,
)

log = logging.getLogger("argus.scoring")

__all__ = [
    "assessment_for",
    "band_for",
    "zscore_to_risk",
    "score_sector",
    "recompute_all",
    "DomainResult",
    "SectorScore",
]


@dataclass
class DomainResult:
    domain_id: str
    label: str
    weight: float
    status: str  # ACTIVE | NO_LIVE_FEED
    score: float | None
    band: str | None
    sources: list[str]
    note: str | None = None


@dataclass
class SectorScore:
    sector: Sector
    composite: float
    fast_layer: float | None
    structural_prior: float
    cluster_multiplier: float
    data_completeness: float
    domains: dict[str, DomainResult]
    spiked_domains: list[str]


async def _domain_risk(
    sector: Sector, domain_id: str, live_map: dict[str, bool]
) -> DomainResult:
    domain = next(d for d in DOMAINS if d.id == domain_id)
    indicators = indicators_for_domain(domain_id)
    live_indicators = [i for i in indicators if live_map.get(i.id)]

    if not live_indicators:
        return DomainResult(
            domain_id, domain.label, domain.weight, "NO_LIVE_FEED",
            None, None, [], note="Feed unconfigured or unreachable",
        )

    contributions: list[float] = []
    sources: list[str] = []
    baselining: list[str] = []

    for ind in live_indicators:
        latest = await db.latest_telemetry(sector.code, ind.id)
        if latest is None:
            continue
        series = await db.baseline_series(
            sector.code, ind.id, settings.baseline_window_days
        )
        if len(series) < settings.min_baseline_samples:
            baselining.append(ind.source)
            continue
        mean = statistics.fmean(series)
        stdev = statistics.pstdev(series)
        if stdev < 1e-9:
            # No variance yet -> treat as exactly at baseline (neutral, not padded).
            z = 0.0
        else:
            z = (latest["raw_value"] - mean) / stdev
        contributions.append(zscore_to_risk(z, ind.direction))
        sources.append(ind.source)

    if not contributions:
        note = (
            f"Baselining ({settings.min_baseline_samples}+ samples needed)"
            if baselining else "No telemetry yet"
        )
        return DomainResult(
            domain_id, domain.label, domain.weight, "NO_LIVE_FEED",
            None, None, sorted(set(baselining)), note=note,
        )

    score = round(statistics.fmean(contributions), 1)
    return DomainResult(
        domain_id, domain.label, domain.weight, "ACTIVE",
        score, band_for(score), sorted(set(sources)),
    )


async def score_sector(sector: Sector, live_map: dict[str, bool]) -> SectorScore:
    domain_results: dict[str, DomainResult] = {}
    for d in DOMAINS:
        domain_results[d.id] = await _domain_risk(sector, d.id, live_map)

    active = [r for r in domain_results.values() if r.status == "ACTIVE"]
    total_weight = sum(d.weight for d in DOMAINS)
    live_weight = sum(r.weight for r in active)
    data_completeness = round(live_weight / total_weight, 3) if total_weight else 0.0

    spiked = [r.domain_id for r in active if (r.score or 0.0) >= settings.spike_risk_level]
    cluster_multiplier = _cluster_multiplier(
        len(spiked), settings.cluster_spike_threshold, settings.cluster_spike_step
    )

    if active:
        raw_fast = sum(r.score * r.weight for r in active) / live_weight  # type: ignore[operator]
        fast_layer = _clamp(raw_fast * cluster_multiplier)

        prev = await db.latest_composite(sector.code)
        prev_fast = prev["fast_layer"] if prev else None
        if prev_fast is not None and fast_layer < prev_fast:
            # De-escalation lag: decay slowly. Escalation is applied immediately.
            fast_layer = (
                settings.deescalation_retain * prev_fast
                + (1.0 - settings.deescalation_retain) * fast_layer
            )
        fast_layer = round(fast_layer, 1)
        composite = round(
            settings.structural_weight * sector.structural_prior
            + settings.behavioral_weight * fast_layer
        )
    else:
        # Nothing live for this theater -> the score is the structural prior alone.
        fast_layer = None
        composite = round(sector.structural_prior)

    return SectorScore(
        sector=sector,
        composite=float(composite),
        fast_layer=fast_layer,
        structural_prior=sector.structural_prior,
        cluster_multiplier=cluster_multiplier,
        data_completeness=data_completeness,
        domains=domain_results,
        spiked_domains=spiked,
    )


async def recompute_all() -> list[SectorScore]:
    """Recompute + persist composite scores for every theater."""
    live_map = await db.indicator_live_map()
    ts = datetime.now(timezone.utc)
    results: list[SectorScore] = []
    for sector in SECTORS:
        s = await score_sector(sector, live_map)
        await db.save_composite(
            sector.code, s.composite, s.fast_layer, s.structural_prior,
            s.cluster_multiplier, s.data_completeness, ts=ts,
        )
        results.append(s)

    completeness = (
        statistics.fmean([s.data_completeness for s in results]) if results else 0.0
    )
    log.info(
        "recomputed %d theaters, mean composite %.0f, data completeness %.0f%%",
        len(results),
        statistics.fmean([s.composite for s in results]) if results else 0.0,
        completeness * 100,
    )
    await _maybe_emit_briefs(results)
    return results


async def _maybe_emit_briefs(results: list[SectorScore]) -> None:
    """Emit a brief only on a real signal: a theater crossing into a higher band
    than its previous reading. No random generation, no synthetic filler."""
    for s in results:
        history = await db.composite_history(s.sector.code, limit=2)
        if len(history) < 2:
            continue
        prev_band = band_for(history[0]["score"])
        cur_band = band_for(history[1]["score"])
        if BAND_ORDER.index(cur_band) <= BAND_ORDER.index(prev_band):
            continue
        brief_id = f"brf_{s.sector.code}_{int(history[1]['time'].timestamp())}"
        top_domains = ", ".join(
            f"{d.label} {d.score:.0f}"
            for d in sorted(
                (d for d in s.domains.values() if d.status == "ACTIVE"),
                key=lambda d: d.score or 0.0,
                reverse=True,
            )[:3]
        ) or "structural prior only"
        await db.upsert_brief(
            brief_id,
            tag="ESCALATION",
            headline=f"{s.sector.name} crossed {prev_band} -> {cur_band}",
            body=(
                f"Composite for Sector {s.sector.code} moved to {int(history[1]['score'])}/100 "
                f"(structural prior {s.structural_prior:.0f}, fast layer "
                f"{'n/a' if s.fast_layer is None else f'{s.fast_layer:.0f}'}). "
                f"Leading domains: {top_domains}."
            ),
            ref_sector_code=s.sector.code,
            composite_score=s.composite,
        )
        await db.save_log(
            "mil",
            f"Band change {prev_band}->{cur_band} in {s.sector.name} "
            f"(composite {int(history[1]['score'])})",
        )
