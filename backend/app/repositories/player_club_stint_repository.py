"""Data access for clubs a player has appeared for (from match records)."""
from __future__ import annotations

import pandas as pd

from app.data.loader import DataStore


class PlayerClubStintRepository:
    def __init__(self, store: DataStore) -> None:
        self._stints = store.player_club_stints

    def for_player(self, player_id: int) -> pd.DataFrame:
        hist = self._stints[self._stints["player_id"] == player_id]
        return hist.sort_values("from_date", ascending=False)
