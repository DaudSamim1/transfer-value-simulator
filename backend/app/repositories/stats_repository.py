"""Data access for per-90 performance stats and percentiles."""
from __future__ import annotations

import pandas as pd

from app.data.loader import DataStore


class StatsRepository:
    def __init__(self, store: DataStore) -> None:
        self._stats = store.player_stats

    def get(self, player_id: int) -> pd.Series | None:
        row = self._stats[self._stats["player_id"] == player_id]
        if row.empty:
            return None
        return row.iloc[0]
