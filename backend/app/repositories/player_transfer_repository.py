"""Data access for a player's career transfer log."""
from __future__ import annotations

import pandas as pd

from app.data.loader import DataStore


class PlayerTransferRepository:
    def __init__(self, store: DataStore) -> None:
        self._transfers = store.player_transfers

    def for_player(self, player_id: int) -> pd.DataFrame:
        hist = self._transfers[self._transfers["player_id"] == player_id]
        return hist.sort_values("transfer_date", ascending=False)
