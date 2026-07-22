"""Assembles player search results and full profiles from the repositories."""
from __future__ import annotations

import pandas as pd

from app.core.utils import clean_float, compute_age, contract_years_remaining
from app.repositories.enrichment_repository import EnrichmentRepository
from app.repositories.player_repository import PlayerRepository
from app.repositories.player_club_stint_repository import PlayerClubStintRepository
from app.repositories.player_transfer_repository import PlayerTransferRepository
from app.repositories.stats_repository import StatsRepository
from app.repositories.valuation_repository import ValuationRepository
from app.schemas.players import (
    ClubFinanceSummary,
    ClubStint,
    ContractEnrichment,
    InjuryRecord,
    PlayerProfile,
    PlayerSummary,
    PlayerTransfer,
    PlayingTime,
    RumorItem,
    ValuationPoint,
    WageInfo,
    XgInfo,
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
        enrichment: EnrichmentRepository,
        percentiles: PercentileService,
    ) -> None:
        self._players = players
        self._valuations = valuations
        self._stats = stats
        self._transfers = transfers
        self._club_stints = club_stints
        self._enrichment = enrichment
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
            playing_time=self._playing_time(player_id),
            contract_enrichment=self._contract_enrichment(player_id),
            wages=self._wages(player_id),
            xg=self._xg(player_id),
            injuries=self._injuries(player_id),
            club_finances=self._club_finances(_opt_int(row.get("current_club_id"))),
            rumors=self._rumors(player_id),
        )

    def _playing_time(self, player_id: int) -> PlayingTime | None:
        row = self._enrichment.minutes(player_id)
        if row is None:
            return None
        return PlayingTime(
            season=_opt_int(row.get("season")),
            minutes=clean_float(row.get("minutes")),
            matches=_opt_int(row.get("matches")),
            minutes_share=clean_float(row.get("minutes_share")),
            starts=_opt_int(row.get("starts")),
            bench_appearances=_opt_int(row.get("bench_appearances")),
        )

    def _contract_enrichment(self, player_id: int) -> ContractEnrichment | None:
        row = self._enrichment.contracts(player_id)
        if row is None:
            return None
        return ContractEnrichment(
            agent_name=_opt_str(row.get("agent_name")),
            release_clause_eur=clean_float(row.get("release_clause_eur")),
            release_clause_source=_opt_str(row.get("release_clause_source")),
            last_transfer_fee_eur=clean_float(row.get("last_transfer_fee_eur")),
            estimated_agent_fee_eur=clean_float(row.get("estimated_agent_fee_eur")),
            agent_fee_is_estimate=bool(row.get("agent_fee_is_estimate") or False),
        )

    def _wages(self, player_id: int) -> WageInfo | None:
        row = self._enrichment.wages(player_id)
        if row is None:
            return None
        return WageInfo(
            season=_opt_int(row.get("season")),
            annual_gross_eur=clean_float(row.get("annual_gross_eur")),
            weekly_gross_eur=clean_float(row.get("weekly_gross_eur")),
            source=_opt_str(row.get("source")),
        )

    def _xg(self, player_id: int) -> XgInfo | None:
        row = self._enrichment.xg(player_id)
        if row is None:
            return None
        return XgInfo(
            season=_opt_int(row.get("season")),
            xg=clean_float(row.get("xg")),
            xa=clean_float(row.get("xa")),
            npxg=clean_float(row.get("npxg")),
            xg_per90=clean_float(row.get("xg_per90")),
            xa_per90=clean_float(row.get("xa_per90")),
            source=_opt_str(row.get("source")),
        )

    def _injuries(self, player_id: int) -> list[InjuryRecord]:
        rows = self._enrichment.injuries(player_id)
        out: list[InjuryRecord] = []
        for _, r in rows.iterrows():
            out.append(
                InjuryRecord(
                    injury_type=_opt_str(r.get("injury_type")),
                    from_date=_opt_date(r.get("from_date")),
                    to_date=_opt_date(r.get("to_date")),
                    days_out=clean_float(r.get("days_out")),
                    games_missed=clean_float(r.get("games_missed")),
                    source=_opt_str(r.get("source")),
                )
            )
        return out

    def _club_finances(self, club_id: int | None) -> ClubFinanceSummary | None:
        row = self._enrichment.club_finances(club_id)
        if row is None or club_id is None:
            return None
        return ClubFinanceSummary(
            club_id=club_id,
            club_name=_opt_str(row.get("club_name")),
            squad_market_value_eur=clean_float(row.get("squad_market_value_eur")),
            net_transfer_record_eur=clean_float(row.get("net_transfer_record_eur")),
            net_transfer_record=_opt_str(row.get("net_transfer_record")),
            stadium_name=_opt_str(row.get("stadium_name")),
            stadium_seats=_opt_int(row.get("stadium_seats")),
            average_age=clean_float(row.get("average_age")),
            foreigners_percentage=clean_float(row.get("foreigners_percentage")),
        )

    def _rumors(self, player_id: int) -> list[RumorItem]:
        rows = self._enrichment.rumors_for_player(player_id)
        out: list[RumorItem] = []
        for _, r in rows.iterrows():
            out.append(
                RumorItem(
                    title=str(r.get("title") or ""),
                    url=_opt_str(r.get("url")),
                    published_at=_opt_date(r.get("published_at")),
                    summary=_opt_str(r.get("summary")),
                    heat=clean_float(r.get("heat")),
                    source=_opt_str(r.get("source")),
                )
            )
        return out


def _opt_str(value: object) -> str | None:
    if value is None or pd.isna(value):
        return None
    return str(value)


def _opt_int(value: object) -> int | None:
    num = pd.to_numeric(value, errors="coerce")
    if pd.isna(num):
        return None
    return int(num)


def _opt_date(value: object):
    if value is None or (isinstance(value, float) and pd.isna(value)) or pd.isna(value):
        return None
    try:
        return pd.Timestamp(value).date()
    except (ValueError, TypeError):
        return None
