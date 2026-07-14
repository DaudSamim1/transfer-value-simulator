"""Endpoints backing View 3 (the Transition Simulator) and its pickers."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import (
    get_club_repository,
    get_league_repository,
    get_simulation_service,
)
from app.repositories.club_repository import ClubRepository
from app.repositories.league_repository import LeagueRepository
from app.schemas.transitions import (
    ClubOption,
    LeagueOption,
    TransitionSimulation,
)
from app.services.simulation_service import DestinationError, SimulationService

router = APIRouter(prefix="/api", tags=["transitions"])


@router.get("/leagues", response_model=list[LeagueOption])
def list_leagues(
    repo: LeagueRepository = Depends(get_league_repository),
) -> list[LeagueOption]:
    df = repo.all()
    return [
        LeagueOption(
            league_id=str(r["league_id"]),
            league_name=str(r["league_name"]),
            tier=int(r["tier"]),
            country_name=_opt(r.get("country_name")),
            confederation=_opt(r.get("confederation")),
        )
        for _, r in df.iterrows()
    ]


@router.get("/clubs/search", response_model=list[ClubOption])
def search_clubs(
    q: str = Query(..., min_length=1),
    limit: int = Query(20, ge=1, le=50),
    repo: ClubRepository = Depends(get_club_repository),
) -> list[ClubOption]:
    df = repo.search(q, limit=limit)
    return [
        ClubOption(
            club_id=int(r["club_id"]),
            club_name=str(r["club_name"]),
            league_id=_opt(r.get("league_id")),
            league_name=_opt(r.get("league_name")),
            tier=_opt_int(r.get("tier")),
        )
        for _, r in df.iterrows()
    ]


@router.get("/players/{player_id}/simulate", response_model=TransitionSimulation)
def simulate_transition(
    player_id: int,
    to_club_id: int | None = Query(None, description="Destination club id"),
    to_league_id: str | None = Query(None, description="Destination league id"),
    service: SimulationService = Depends(get_simulation_service),
) -> TransitionSimulation:
    if to_club_id is None and to_league_id is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Provide a destination: to_club_id or to_league_id.",
        )
    try:
        result = service.simulate(player_id, to_club_id, to_league_id)
    except DestinationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Player {player_id} not found.",
        )
    return result


def _opt(value: object) -> str | None:
    import pandas as pd

    if value is None or pd.isna(value):
        return None
    return str(value)


def _opt_int(value: object) -> int | None:
    import pandas as pd

    num = pd.to_numeric(value, errors="coerce")
    if pd.isna(num):
        return None
    return int(num)
