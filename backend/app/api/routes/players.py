"""Endpoints backing View 1 (search) and View 2 (profile)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import get_player_service
from app.schemas.players import PlayerProfile, SearchResponse
from app.services.player_service import PlayerService

router = APIRouter(prefix="/api/players", tags=["players"])


@router.get("/search", response_model=SearchResponse)
def search_players(
    q: str = Query(..., min_length=1, description="Player name (partial, accent-insensitive)"),
    limit: int = Query(20, ge=1, le=50),
    service: PlayerService = Depends(get_player_service),
) -> SearchResponse:
    results = service.search(q, limit=limit)
    return SearchResponse(query=q, count=len(results), results=results)


@router.get("/{player_id}", response_model=PlayerProfile)
def get_player_profile(
    player_id: int,
    service: PlayerService = Depends(get_player_service),
) -> PlayerProfile:
    profile = service.profile(player_id)
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Player {player_id} not found.",
        )
    return profile
