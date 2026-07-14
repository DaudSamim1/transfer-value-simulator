"""Data access for leagues and their data-driven strength/tier."""
from __future__ import annotations

import pandas as pd

from app.data.loader import DataStore


class LeagueRepository:
    def __init__(self, store: DataStore) -> None:
        self._leagues = store.leagues

    def all(self) -> pd.DataFrame:
        return self._leagues.sort_values(["tier", "strength_score"], ascending=[True, False])

    def get(self, league_id: str) -> pd.Series | None:
        row = self._leagues[self._leagues["league_id"] == league_id]
        if row.empty:
            return None
        return row.iloc[0]
