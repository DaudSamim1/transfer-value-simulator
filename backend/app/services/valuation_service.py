"""Turn a comparable pool into a forecast: a value range, a confidence level,
and a plain-language narrative a club owner would actually say out loud.

The forecast is deliberately *empirical* -- it is the distribution of what
actually happened to comparable players, not a black-box regression. That keeps
the "why" (named precedent) and the "what" (predicted range) consistent: the
number is literally the middle of the evidence shown below it.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.core.constants import (
    MIN_COMPS_HIGH,
    MIN_COMPS_LOW,
    MIN_COMPS_MEDIUM,
    RANGE_HIGH_PCT,
    RANGE_LOW_PCT,
)
from app.schemas.transitions import Confidence

# If the middle-50% band of comp outcomes is wider than this (in delta terms),
# knock confidence down a notch -- a wide spread means the precedents disagree.
WIDE_SPREAD_IQR: float = 1.0


@dataclass(frozen=True)
class Forecast:
    predicted_low_eur: float
    predicted_high_eur: float
    predicted_mid_eur: float
    delta_low_pct: float
    delta_high_pct: float
    delta_mid_pct: float
    confidence: Confidence
    sample_size: int
    share_up: float
    share_down: float
    median_delta_pct: float
    median_delta_pct_adjusted: float


def weighted_percentile(
    values: np.ndarray, weights: np.ndarray, pct: float
) -> float:
    """Percentile of ``values`` weighted by ``weights`` (pct in [0, 100])."""
    if len(values) == 0:
        return 0.0
    order = np.argsort(values)
    values, weights = values[order], weights[order]
    cum = np.cumsum(weights) - 0.5 * weights
    cum /= np.sum(weights)
    return float(np.interp(pct / 100.0, cum, values))


class ValuationService:
    def _confidence(self, n: int, iqr: float) -> Confidence:
        if n < MIN_COMPS_LOW:
            return Confidence.very_low
        if n < MIN_COMPS_MEDIUM:
            level = Confidence.low
        elif n < MIN_COMPS_HIGH:
            level = Confidence.medium
        else:
            level = Confidence.high
        # Wide disagreement among comps -> temper the confidence.
        if iqr > WIDE_SPREAD_IQR and level != Confidence.low:
            level = {
                Confidence.high: Confidence.medium,
                Confidence.medium: Confidence.low,
            }.get(level, level)
        return level

    def forecast(self, pool: pd.DataFrame, current_value_eur: float) -> Forecast:
        n = len(pool)
        if n == 0 or current_value_eur <= 0:
            return Forecast(
                predicted_low_eur=current_value_eur,
                predicted_high_eur=current_value_eur,
                predicted_mid_eur=current_value_eur,
                delta_low_pct=0.0,
                delta_high_pct=0.0,
                delta_mid_pct=0.0,
                confidence=Confidence.very_low,
                sample_size=0,
                share_up=0.0,
                share_down=0.0,
                median_delta_pct=0.0,
                median_delta_pct_adjusted=0.0,
            )

        deltas = pool["delta_pct"].to_numpy()
        weights = pool["similarity"].to_numpy()

        d_low = weighted_percentile(deltas, weights, RANGE_LOW_PCT)
        d_high = weighted_percentile(deltas, weights, RANGE_HIGH_PCT)
        d_mid = weighted_percentile(deltas, weights, 50.0)
        iqr = d_high - d_low

        return Forecast(
            predicted_low_eur=current_value_eur * (1.0 + d_low),
            predicted_high_eur=current_value_eur * (1.0 + d_high),
            predicted_mid_eur=current_value_eur * (1.0 + d_mid),
            delta_low_pct=d_low * 100.0,
            delta_high_pct=d_high * 100.0,
            delta_mid_pct=d_mid * 100.0,
            confidence=self._confidence(n, iqr),
            sample_size=n,
            share_up=float((deltas > 0).mean()),
            share_down=float((deltas < 0).mean()),
            median_delta_pct=float(np.median(deltas)) * 100.0,
            median_delta_pct_adjusted=float(np.median(pool["delta_pct_adjusted"]))
            * 100.0,
        )
