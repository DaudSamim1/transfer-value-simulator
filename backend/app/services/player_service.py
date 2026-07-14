"""Assembles player search results and full profiles from the repositories."""
from __future__ import annotations

import pandas as pd

from app.core.utils import clean_float, compute_age
from app.repositories.player_repository import PlayerRepository
from app.repositories.stats_repository import StatsRepository
from app.repositories.valuation_repository import ValuationRepository
from app.schemas.players import (
    PlayerProfile,
    PlayerSummary,
    ValuationPoint,
)
from app.services.percentile_service import PercentileService


class PlayerService:
    def __init__(
        self,
        players: PlayerRepository,
        valuations: ValuationRepository,
        stats: StatsRepository,
        percentiles: PercentileService,
    ) -> None:
        self._players = players
        self._valuations = valuations
        self._stats = stats
        self._percentiles = percentiles

    def _to_summary(self, row: pd.Series) -> PlayerSummary:
        return PlayerSummary(
            player_id=int(row["player_id"]),
            name=str(row["name"]),
            position=_opt_str(row.get("position")),
            sub_position=_opt_str(row.get("sub_position")),
            club_name=_opt_str(row.get("current_club_name")),
            league_name=_opt_str(row.get("league_name")),
            league_tier=_opt_int(row.get("league_tier")),
            market_value_eur=clean_float(row.get("market_value_in_eur")),
            age=compute_age(row.get("date_of_birth")),
            image_url=_opt_str(row.get("image_url")),
        )

    def search(self, query: str, limit: int = 20) -> list[PlayerSummary]:
        hits = self._players.search(query, limit=limit)
        return [self._to_summary(row) for _, row in hits.iterrows()]

    def profile(self, player_id: int) -> PlayerProfile | None:
        row = self._players.get(player_id)
        if row is None:
            return None

        history = self._valuations.history(player_id)
        value_history = [
            ValuationPoint(
                date=pd.Timestamp(r["date"]).date(),
                market_value_eur=float(r["market_value_in_eur"]),
            )
            for _, r in history.iterrows()
        ]

        stats = self._stats.get(player_id)
        percentiles = self._percentiles.build(stats)

        return PlayerProfile(
            player_id=int(row["player_id"]),
            name=str(row["name"]),
            position=_opt_str(row.get("position")),
            sub_position=_opt_str(row.get("sub_position")),
            age=compute_age(row.get("date_of_birth")),
            foot=_opt_str(row.get("foot")),
            height_cm=_opt_int(row.get("height_in_cm")),
            nationality=_opt_str(row.get("country_of_citizenship")),
            club_name=_opt_str(row.get("current_club_name")),
            league_name=_opt_str(row.get("league_name")),
            league_tier=_opt_int(row.get("league_tier")),
            market_value_eur=clean_float(row.get("market_value_in_eur")),
            highest_market_value_eur=clean_float(row.get("highest_market_value_in_eur")),
            image_url=_opt_str(row.get("image_url")),
            value_history=value_history,
            percentiles=percentiles,
            percentile_context=(
                f"Percentiles vs other {row.get('position', 'players')}s "
                "(recent seasons, min. 900 minutes)."
            ),
        )


def _opt_str(value: object) -> str | None:
    if value is None or pd.isna(value):
        return None
    return str(value)


def _opt_int(value: object) -> int | None:
    num = pd.to_numeric(value, errors="coerce")
    if pd.isna(num):
        return None
    return int(num)
