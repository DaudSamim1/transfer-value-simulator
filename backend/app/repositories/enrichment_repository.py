"""Data access for enrichment tables (minutes, contracts, wages, xG, etc.)."""
from __future__ import annotations

import pandas as pd

from app.data.loader import DataStore


class EnrichmentRepository:
    def __init__(self, store: DataStore) -> None:
        self._minutes = store.player_minutes_latest
        self._contracts = store.player_contracts_ext
        self._finances = store.club_finances
        self._injuries = store.player_injuries
        self._wages = store.player_wages_latest
        self._xg = store.player_xg_latest
        self._rumors = store.rumors

    def minutes(self, player_id: int) -> pd.Series | None:
        return self._row(self._minutes, "player_id", player_id)

    def contracts(self, player_id: int) -> pd.Series | None:
        return self._row(self._contracts, "player_id", player_id)

    def wages(self, player_id: int) -> pd.Series | None:
        return self._row(self._wages, "player_id", player_id)

    def xg(self, player_id: int) -> pd.Series | None:
        return self._row(self._xg, "player_id", player_id)

    def injuries(self, player_id: int, limit: int = 5) -> pd.DataFrame:
        if self._injuries.empty or "player_id" not in self._injuries.columns:
            return self._injuries.iloc[0:0]
        hist = self._injuries[self._injuries["player_id"] == player_id].copy()
        if hist.empty:
            return hist
        if "from_date" in hist.columns:
            hist = hist.sort_values("from_date", ascending=False)
        return hist.head(limit)

    def club_finances(self, club_id: int | None) -> pd.Series | None:
        if club_id is None:
            return None
        return self._row(self._finances, "club_id", club_id)

    def rumors_for_player(self, player_id: int, limit: int = 5) -> pd.DataFrame:
        if self._rumors.empty or "player_id" not in self._rumors.columns:
            return self._rumors.iloc[0:0] if not self._rumors.empty else pd.DataFrame()
        hist = self._rumors[self._rumors["player_id"] == player_id].copy()
        if hist.empty:
            return hist
        if "published_at" in hist.columns:
            hist = hist.sort_values("published_at", ascending=False)
        return hist.head(limit)

    @staticmethod
    def _row(df: pd.DataFrame, key: str, value: int) -> pd.Series | None:
        if df.empty or key not in df.columns:
            return None
        row = df[df[key] == value]
        if row.empty:
            return None
        return row.iloc[0]
