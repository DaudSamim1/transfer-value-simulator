"""Data access for clubs (used by the destination picker)."""
from __future__ import annotations

import pandas as pd

from app.data.loader import DataStore, normalize_text


class ClubRepository:
    def __init__(self, store: DataStore) -> None:
        self._clubs = store.clubs.copy()
        self._clubs["name_norm"] = self._clubs["club_name"].map(normalize_text)

    def get(self, club_id: int) -> pd.Series | None:
        row = self._clubs[self._clubs["club_id"] == club_id]
        if row.empty:
            return None
        return row.iloc[0]

    def search(self, query: str, limit: int = 20) -> pd.DataFrame:
        norm = normalize_text(query)
        if not norm:
            return self._clubs.iloc[0:0]
        mask = self._clubs["name_norm"].str.contains(norm, regex=False, na=False)
        hits = self._clubs[mask].copy()
        # Prefer clubs that sit in a known (tiered) league.
        hits = hits.sort_values("tier", na_position="last")
        return hits.head(limit)
