"""Pure scoring math — no I/O, no DB. Kept separate so it is trivially testable."""

from __future__ import annotations

import math

_BANDS: tuple[tuple[float, str], ...] = (
    (25.0, "NOMINAL"),
    (50.0, "GUARDED"),
    (70.0, "ELEVATED"),
    (85.0, "HIGH"),
    (float("inf"), "SEVERE"),
)

BAND_ORDER: tuple[str, ...] = tuple(name for _, name in _BANDS)

_ASSESSMENTS = {
    "NOMINAL": "Baseline activity across monitored sectors. No unusual clustering detected.",
    "GUARDED": "Isolated signal clusters observed. Continued monitoring recommended.",
    "ELEVATED": "Cross-domain anomaly clustering detected in multiple sectors.",
    "HIGH": "Simultaneous multi-domain signals consistent with pre-escalation posture.",
    "SEVERE": "Convergent indicators across all monitored domains. Immediate review advised.",
}


def clamp(v: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, v))


def band_for(score: float) -> str:
    for ceiling, name in _BANDS:
        if score < ceiling:
            return name
    return "SEVERE"


def assessment_for(band: str) -> str:
    return _ASSESSMENTS.get(band, _ASSESSMENTS["GUARDED"])


def zscore_to_risk(z: float, direction: int) -> float:
    """Map a z-score to 0-100 risk.

    z == 0 (baseline mean) -> 50. Movement in the risk-raising direction pushes
    toward 100, squashed logistically so outliers saturate instead of overshooting.
    """
    signed = direction * z
    # Logistic squash: ~1.5 sigma -> ELEVATED, ~3 sigma -> HIGH/SEVERE, saturating.
    squashed = 2.0 / (1.0 + math.exp(-signed / 2.2)) - 1.0  # (-1, 1)
    return clamp(50.0 + squashed * 55.0)


def cluster_multiplier(spiked: int, threshold: int, step: float) -> float:
    if spiked < threshold:
        return 1.0
    return round(1.0 + (spiked - (threshold - 1)) * step, 3)
