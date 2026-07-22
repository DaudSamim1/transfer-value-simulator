"""Data access for players. No other layer touches the players DataFrame."""
from __future__ import annotations

import pandas as pd

from app.data.loader import DataStore, normalize_text


class PlayerRepository:
    def __init__(self, store: DataStore) -> None:
        self._players = store.players

    def search(self, query: str, limit: int = 20) -> pd.DataFrame:
        """Case- and accent-insensitive substring match on player name.

        Results are ranked by current market value (highest first) so the most
        commercially relevant players surface at the top for board-level review.
        """
        norm = normalize_text(query)
        if not norm:
            return self._players.iloc[0:0]
        df = self._players
        mask = df["name_norm"].str.contains(norm, regex=False, na=False)
        hits = df[mask].copy()
        hits = hits.sort_values(
            "market_value_in_eur",
            ascending=False,
            na_position="last",
        )
        return hits.head(limit)

    def get(self, player_id: int) -> pd.Series | None:
        df = self._players
        row = df[df["player_id"] == player_id]
        if row.empty:
            return None
        return row.iloc[0]

    def for_club(self, club_id: int, limit: int = 40) -> pd.DataFrame:
        """Current squad at ``club_id`` — players whose last recorded season
        matches the club's most recent season, ranked by market value.
        """
        df = self._players
        squad = df[df["current_club_id"] == club_id].copy()
        if squad.empty:
            return squad
        seasons = pd.to_numeric(squad["last_season"], errors="coerce")
        latest = seasons.max()
        if pd.notna(latest):
            squad = squad[seasons == latest]
        squad = squad.sort_values(
            "market_value_in_eur",
            ascending=False,
            na_position="last",
        )
        return squad.head(limit)
