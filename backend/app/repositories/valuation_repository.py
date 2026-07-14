"""Data access for the historical market-value timeline."""
from __future__ import annotations

import pandas as pd

from app.data.loader import DataStore


class ValuationRepository:
    def __init__(self, store: DataStore) -> None:
        self._valuations = store.valuations

    def history(self, player_id: int) -> pd.DataFrame:
        df = self._valuations
        hist = df[df["player_id"] == player_id]
        return hist.sort_values("date")
