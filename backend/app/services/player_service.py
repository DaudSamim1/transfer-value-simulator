"""Assembles player search results and full profiles from the repositories."""
from __future__ import annotations

import pandas as pd

from app.core.utils import clean_float, compute_age, contract_years_remaining
from app.repositories.player_repository import PlayerRepository
from app.repositories.player_club_stint_repository import PlayerClubStintRepository
from app.repositories.player_transfer_repository import PlayerTransferRepository
from app.repositories.stats_repository import StatsRepository
from app.repositories.valuation_repository import ValuationRepository
from app.schemas.players import (
    PlayerProfile,
    PlayerSummary,
    ClubStint,
    PlayerTransfer,
    ValuationPoint,
)
from app.services.percentile_service import PercentileService


class PlayerService:
    def __init__(
        self,
        players: PlayerRepository,
        valuations: ValuationRepository,
        stats: StatsRepository,
        transfers: PlayerTransferRepository,
        club_stints: PlayerClubStintRepository,
        percentiles: PercentileService,
    ) -> None:
        self._players = players
        self._valuations = valuations
        self._stats = stats
        self._transfers = transfers
        self._club_stints = club_stints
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

        transfer_rows = self._transfers.for_player(player_id)
        transfer_history = [
            PlayerTransfer(
                transfer_date=pd.Timestamp(r["transfer_date"]).date(),
                transfer_season=_opt_str(r.get("transfer_season")),
                from_club_name=_opt_str(r.get("from_club_name")),
                to_club_name=_opt_str(r.get("to_club_name")),
                from_league_name=_opt_str(r.get("from_league_name")),
                to_league_name=_opt_str(r.get("to_league_name")),
                transfer_fee_eur=clean_float(r.get("transfer_fee_eur")),
                market_value_eur=clean_float(r.get("market_value_eur")),
            )
            for _, r in transfer_rows.iterrows()
        ]

        stint_rows = self._club_stints.for_player(player_id)
        club_history = [
            ClubStint(
                club_name=str(r["club_name"]),
                league_name=_opt_str(r.get("league_name")),
                from_date=pd.Timestamp(r["from_date"]).date(),
                to_date=pd.Timestamp(r["to_date"]).date(),
                appearances=int(r["appearances"]),
                market_value_in_eur=clean_float(r.get("market_value_in_eur")),
                market_value_out_eur=clean_float(r.get("market_value_out_eur")),
            )
            for _, r in stint_rows.iterrows()
        ]

        contract_exp = row.get("contract_expiration_date")
        contract_expires = None
        if contract_exp is not None and not pd.isna(contract_exp):
            contract_expires = pd.Timestamp(contract_exp).date()
        years_left = contract_years_remaining(contract_exp)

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
            contract_expires=contract_expires,
            contract_years_remaining=years_left,
            value_history=value_history,
            percentiles=percentiles,
            percentile_context=(
                f"Percentiles vs other {row.get('position', 'players')}s "
                "(recent seasons, min. 900 minutes)."
            ),
            transfer_history=transfer_history,
            club_history=club_history,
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
