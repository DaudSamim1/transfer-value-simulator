"""Builds the "performance in context" metrics for the player profile.

Raw per-90 numbers mean little on their own, so we express each as a percentile
within the player's position group (e.g. "88th percentile for goals per 90 among
attackers"). This directly answers the brief's ask to show metrics in context.
"""
from __future__ import annotations

import pandas as pd

from app.schemas.players import PercentileMetric

# (stats column, percentile column, human label) tuples rendered on the profile.
_METRICS: list[tuple[str, str, str]] = [
    ("goals_per90", "goals_per90_pct", "Goals per 90"),
    ("assists_per90", "assists_per90_pct", "Assists per 90"),
    ("goal_contributions_per90", "goal_contributions_per90_pct", "Goal contributions per 90"),
    ("minutes", "minutes_pct", "Minutes played"),
    ("matches", "matches_pct", "Matches played"),
]


class PercentileService:
    def build(self, stats: pd.Series | None) -> list[PercentileMetric]:
        if stats is None:
            return []
        metrics: list[PercentileMetric] = []
        for value_col, pct_col, label in _METRICS:
            if pct_col not in stats or pd.isna(stats.get(pct_col)):
                continue
            metrics.append(
                PercentileMetric(
                    key=value_col,
                    label=label,
                    value=round(float(stats[value_col]), 2),
                    percentile=float(stats[pct_col]),
                )
            )
        return metrics
