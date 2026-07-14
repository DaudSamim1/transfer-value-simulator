"""Tests for the value-delta forecast (range, confidence, direction shares)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from app.schemas.transitions import Confidence
from app.services.valuation_service import ValuationService, weighted_percentile


def _pool(deltas: list[float], similarity: float = 1.0) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "delta_pct": deltas,
            "delta_pct_adjusted": deltas,
            "similarity": [similarity] * len(deltas),
        }
    )


def test_weighted_percentile_equal_weights_matches_median() -> None:
    values = np.array([0.0, 10.0, 20.0, 30.0, 40.0])
    weights = np.ones_like(values)
    assert weighted_percentile(values, weights, 50.0) == pytest.approx(20.0)


def test_weighted_percentile_respects_weights() -> None:
    values = np.array([0.0, 100.0])
    # Almost all weight on the low value pulls the median down toward 0.
    weights = np.array([9.0, 1.0])
    assert weighted_percentile(values, weights, 50.0) < 50.0


def test_forecast_range_maps_deltas_onto_current_value() -> None:
    svc = ValuationService()
    # Symmetric deltas: -20%, 0%, +20% around a 100M value.
    pool = _pool([-0.2, 0.0, 0.2])
    fc = svc.forecast(pool, current_value_eur=100_000_000)
    assert fc.delta_mid_pct == pytest.approx(0.0, abs=1e-6)
    assert fc.predicted_mid_eur == pytest.approx(100_000_000, rel=1e-6)
    assert fc.predicted_low_eur < fc.predicted_mid_eur < fc.predicted_high_eur


def test_forecast_reports_up_down_shares() -> None:
    svc = ValuationService()
    pool = _pool([-0.5, -0.1, 0.1, 0.2])  # 2 down, 2 up
    fc = svc.forecast(pool, current_value_eur=10_000_000)
    assert fc.share_up == pytest.approx(0.5)
    assert fc.share_down == pytest.approx(0.5)


def test_confidence_scales_with_sample_size() -> None:
    svc = ValuationService()
    tiny = svc.forecast(_pool([0.1, 0.2]), 10_000_000)  # n=2
    small = svc.forecast(_pool([0.1] * 5), 10_000_000)  # n=5
    large = svc.forecast(_pool([0.05] * 30), 10_000_000)  # n=30, tight spread
    assert tiny.confidence == Confidence.very_low
    assert small.confidence == Confidence.low
    assert large.confidence == Confidence.high


def test_wide_spread_tempers_confidence() -> None:
    svc = ValuationService()
    # 30 comps but hugely dispersed outcomes -> knocked down from high.
    spread = [-0.9, 2.0] * 15
    fc = svc.forecast(_pool(spread), 10_000_000)
    assert fc.sample_size == 30
    assert fc.confidence != Confidence.high


def test_empty_pool_is_very_low_confidence() -> None:
    svc = ValuationService()
    fc = svc.forecast(_pool([]), 10_000_000)
    assert fc.sample_size == 0
    assert fc.confidence == Confidence.very_low
