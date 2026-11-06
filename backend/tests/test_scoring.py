"""Unit tests for the pure scoring helpers (no DB / asyncpg required)."""

from app.config import settings
from app.scoring_core import band_for, cluster_multiplier, zscore_to_risk


def test_band_thresholds():
    assert band_for(0) == "NOMINAL"
    assert band_for(24.9) == "NOMINAL"
    assert band_for(25) == "GUARDED"
    assert band_for(49.9) == "GUARDED"
    assert band_for(50) == "ELEVATED"
    assert band_for(69.9) == "ELEVATED"
    assert band_for(70) == "HIGH"
    assert band_for(84.9) == "HIGH"
    assert band_for(85) == "SEVERE"
    assert band_for(100) == "SEVERE"


def test_zscore_at_baseline_is_neutral():
    assert zscore_to_risk(0.0, +1) == 50.0
    assert zscore_to_risk(0.0, -1) == 50.0


def test_zscore_direction():
    # +1 direction: a positive z (above baseline) raises risk
    assert zscore_to_risk(2.0, +1) > 60
    assert zscore_to_risk(-2.0, +1) < 40
    # -1 direction: a negative z (below baseline) raises risk
    assert zscore_to_risk(-2.0, -1) > 60
    assert zscore_to_risk(2.0, -1) < 40


def test_zscore_saturates_within_bounds():
    assert zscore_to_risk(50.0, +1) <= 100.0
    assert zscore_to_risk(-50.0, +1) >= 0.0


def test_cluster_multiplier():
    assert cluster_multiplier(0, 3, 0.10) == 1.0
    assert cluster_multiplier(2, 3, 0.10) == 1.0
    assert cluster_multiplier(3, 3, 0.10) == 1.1
    assert cluster_multiplier(5, 3, 0.10) == 1.3


def test_two_speed_weights_sum_to_one():
    assert round(settings.structural_weight + settings.behavioral_weight, 6) == 1.0
