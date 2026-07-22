"""Orchestrates the Transition Simulator end to end.

Resolves the destination, builds the comparable pool, forecasts the value range,
and stitches the narrative -- keeping the endpoint handler thin, as the brief
requires (matching / modelling / narrative each live in their own service).
"""
from __future__ import annotations

import pandas as pd

from app.core.constants import HORIZON_DAYS, LEAGUE_TIER_COUNT
from app.core.utils import clean_float, compute_age
from app.repositories.club_repository import ClubRepository
from app.repositories.league_repository import LeagueRepository
from app.repositories.player_repository import PlayerRepository
from app.repositories.valuation_repository import ValuationRepository
from app.schemas.transitions import (
    Destination,
    SimilarTransition,
    TransitionSimulation,
)
from app.services.comparables_service import ComparablesService, TransitionQuery
from app.services.narrative_service import NarrativeService
from app.services.replacement_service import ReplacementService
from app.services.valuation_service import ValuationService

MAX_NAMED_COMPS: int = 8


class DestinationError(ValueError):
    """Raised when the requested destination cannot be resolved."""


class SimulationService:
    def __init__(
        self,
        players: PlayerRepository,
        valuations: ValuationRepository,
        clubs: ClubRepository,
        leagues: LeagueRepository,
        comparables: ComparablesService,
        valuation: ValuationService,
        narrative: NarrativeService,
        replacements: ReplacementService,
    ) -> None:
        self._players = players
        self._valuations = valuations
        self._clubs = clubs
        self._leagues = leagues
        self._comparables = comparables
        self._valuation = valuation
        self._narrative = narrative
        self._replacements = replacements

    def _current_value(self, player_row: pd.Series, player_id: int) -> float:
        value = clean_float(player_row.get("market_value_in_eur"))
        if value and value > 0:
            return value
        history = self._valuations.history(player_id)
        if not history.empty:
            return float(history.iloc[-1]["market_value_in_eur"])
        return 0.0

    def _resolve_destination(
        self, club_id: int | None, league_id: str | None
    ) -> tuple[Destination, int]:
        if club_id is not None:
            club = self._clubs.get(club_id)
            if club is None:
                raise DestinationError(f"Club {club_id} not found.")
            tier = _tier_or_default(club.get("tier"))
            dest = Destination(
                kind="club",
                club_id=int(club["club_id"]),
                club_name=str(club["club_name"]),
                league_id=_opt_str(club.get("league_id")),
                league_name=_opt_str(club.get("league_name")),
                tier=tier,
            )
            return dest, tier
        if league_id is not None:
            league = self._leagues.get(league_id)
            if league is None:
                raise DestinationError(f"League '{league_id}' not found.")
            tier = _tier_or_default(league.get("tier"))
            dest = Destination(
                kind="league",
                league_id=str(league["league_id"]),
                league_name=str(league["league_name"]),
                tier=tier,
            )
            return dest, tier
        raise DestinationError("Provide either a destination club or league.")

    def simulate(
        self, player_id: int, club_id: int | None, league_id: str | None
    ) -> TransitionSimulation | None:
        player = self._players.get(player_id)
        if player is None:
            return None

        destination, to_tier = self._resolve_destination(club_id, league_id)
        from_tier = _tier_or_default(player.get("league_tier"))
        from_club_id = _opt_int(player.get("current_club_id"))
        to_club_id = destination.club_id
        from_club_tier = _club_tier(self._clubs, from_club_id, from_tier)
        to_club_tier = _club_tier(self._clubs, to_club_id, to_tier)
        age = compute_age(player.get("date_of_birth")) or 25.0
        current_value = self._current_value(player, player_id)
        position = str(player.get("position") or "Unknown")

        query = TransitionQuery(
            position=position,
            age=age,
            from_tier=from_tier,
            to_tier=to_tier,
            from_club_id=from_club_id,
            to_club_id=to_club_id,
            from_club_tier=from_club_tier,
            to_club_tier=to_club_tier,
            market_value_eur=current_value,
        )
        pool = self._comparables.find(query)
        forecast = self._valuation.forecast(pool, current_value)

        comps = [
            SimilarTransition(
                player_name=str(r["player_name"]),
                transfer_date=pd.Timestamp(r["transfer_date"]).date(),
                age_at_transfer=float(r["age_at_transfer"]),
                from_club_name=_opt_str(r.get("from_club_name")),
                to_club_name=_opt_str(r.get("to_club_name")),
                from_league_name=_opt_str(r.get("from_league_name")),
                to_league_name=_opt_str(r.get("to_league_name")),
                from_tier=int(r["from_tier"]),
                to_tier=int(r["to_tier"]),
                value_before_eur=float(r["value_before"]),
                value_after_eur=float(r["value_after"]),
                delta_pct=float(r["delta_pct"]) * 100.0,
                delta_pct_adjusted=float(r["delta_pct_adjusted"]) * 100.0,
                days_after=int(r["days_after"]),
                similarity=round(float(r["similarity"]), 3),
            )
            for _, r in pool.head(MAX_NAMED_COMPS).iterrows()
        ]

        replacement_candidates = self._replacements.suggest(
            destination.club_id,
            player_id,
            player,
            current_value,
        )

        return TransitionSimulation(
            player_id=player_id,
            player_name=str(player["name"]),
            current_value_eur=current_value or None,
            destination=destination,
            horizon_months=round(HORIZON_DAYS / 30.44),
            predicted_low_eur=round(forecast.predicted_low_eur),
            predicted_high_eur=round(forecast.predicted_high_eur),
            predicted_mid_eur=round(forecast.predicted_mid_eur),
            expected_delta_low_pct=round(forecast.delta_low_pct, 1),
            expected_delta_high_pct=round(forecast.delta_high_pct, 1),
            expected_delta_mid_pct=round(forecast.delta_mid_pct, 1),
            confidence=forecast.confidence,
            sample_size=forecast.sample_size,
            share_value_up=round(forecast.share_up, 3),
            share_value_down=round(forecast.share_down, 3),
            median_delta_pct=round(forecast.median_delta_pct, 1),
            median_delta_pct_adjusted=round(forecast.median_delta_pct_adjusted, 1),
            comparables=comps,
            replacement_candidates=replacement_candidates,
            narrative=self._narrative.build_narrative(forecast, pool, destination),
            uncertainty_note=self._narrative.build_uncertainty_note(forecast),
            method_notes=self._narrative.method_notes(forecast),
        )


def _tier_or_default(value: object) -> int:
    num = pd.to_numeric(value, errors="coerce")
    if pd.isna(num):
        # Untiered/obscure league -> treat as the weakest tier and move on.
        return LEAGUE_TIER_COUNT
    return int(num)


def _club_tier(
    clubs: ClubRepository, club_id: int | None, league_tier_fallback: int
) -> int:
    if club_id is None:
        return league_tier_fallback
    row = clubs.get(club_id)
    if row is None:
        return league_tier_fallback
    ct = pd.to_numeric(row.get("club_tier"), errors="coerce")
    if pd.notna(ct):
        return int(ct)
    lt = pd.to_numeric(row.get("tier"), errors="coerce")
    if pd.notna(lt):
        return int(lt)
    return league_tier_fallback


def _opt_int(value: object) -> int | None:
    num = pd.to_numeric(value, errors="coerce")
    if pd.isna(num):
        return None
    return int(num)


def _opt_str(value: object) -> str | None:
    if value is None or pd.isna(value):
        return None
    return str(value)
