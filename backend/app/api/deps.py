"""FastAPI dependency providers.

Wires the data store -> repositories -> services graph. Endpoints depend only on
services, never on the DataStore or DataFrames directly.
"""
from __future__ import annotations

from functools import lru_cache

from app.data.loader import DataStore, get_data_store
from app.repositories.club_repository import ClubRepository
from app.repositories.enrichment_repository import EnrichmentRepository
from app.repositories.league_repository import LeagueRepository
from app.repositories.player_repository import PlayerRepository
from app.repositories.player_club_stint_repository import PlayerClubStintRepository
from app.repositories.player_transfer_repository import PlayerTransferRepository
from app.repositories.stats_repository import StatsRepository
from app.repositories.transition_repository import TransitionRepository
from app.repositories.valuation_repository import ValuationRepository
from app.services.comparables_service import ComparablesService
from app.services.hot_players_service import HotPlayersService
from app.services.narrative_service import NarrativeService
from app.services.percentile_service import PercentileService
from app.services.player_service import PlayerService
from app.services.replacement_service import ReplacementService
from app.services.simulation_service import SimulationService
from app.services.squad_board_service import SquadBoardService
from app.services.valuation_service import ValuationService


@lru_cache(maxsize=1)
def _store() -> DataStore:
    return get_data_store()


@lru_cache(maxsize=1)
def get_player_service() -> PlayerService:
    store = _store()
    return PlayerService(
        players=PlayerRepository(store),
        valuations=ValuationRepository(store),
        stats=StatsRepository(store),
        transfers=PlayerTransferRepository(store),
        club_stints=PlayerClubStintRepository(store),
        enrichment=EnrichmentRepository(store),
        percentiles=PercentileService(),
    )


@lru_cache(maxsize=1)
def get_simulation_service() -> SimulationService:
    store = _store()
    return SimulationService(
        players=PlayerRepository(store),
        valuations=ValuationRepository(store),
        clubs=ClubRepository(store),
        leagues=LeagueRepository(store),
        comparables=ComparablesService(TransitionRepository(store).all()),
        valuation=ValuationService(),
        narrative=NarrativeService(),
        replacements=ReplacementService(PlayerRepository(store)),
    )


@lru_cache(maxsize=1)
def get_hot_players_service() -> HotPlayersService:
    return HotPlayersService(_store())


@lru_cache(maxsize=1)
def get_squad_board_service() -> SquadBoardService:
    store = _store()
    return SquadBoardService(
        store=store,
        clubs=ClubRepository(store),
        players=PlayerRepository(store),
    )


@lru_cache(maxsize=1)
def get_club_repository() -> ClubRepository:
    return ClubRepository(_store())


@lru_cache(maxsize=1)
def get_league_repository() -> LeagueRepository:
    return LeagueRepository(_store())


@lru_cache(maxsize=1)
def get_player_repository() -> PlayerRepository:
    return PlayerRepository(_store())
