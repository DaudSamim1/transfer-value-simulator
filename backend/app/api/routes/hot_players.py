"""Hot Players discovery board endpoint."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_hot_players_service
from app.schemas.hot_players import HotPlayersResponse
from app.services.hot_players_service import HotPlayersService

router = APIRouter(prefix="/api/hot-players", tags=["hot-players"])


@router.get("", response_model=HotPlayersResponse)
def list_hot_players(
    limit: int = Query(40, ge=1, le=100),
    sort: str = Query(
        "opportunity",
        description="opportunity | rising | bargain | expiring",
    ),
    position: str | None = Query(None, description="Attack, Midfield, Defender, Goalkeeper…"),
    max_age: float | None = Query(None, ge=15, le=45),
    max_value_eur: float | None = Query(None, ge=0),
    min_tier: int | None = Query(None, ge=1, le=5),
    max_tier: int | None = Query(None, ge=1, le=5),
    min_contract_years: float | None = Query(None, ge=0, le=10),
    max_contract_years: float | None = Query(None, ge=0, le=10),
    service: HotPlayersService = Depends(get_hot_players_service),
) -> HotPlayersResponse:
    return service.list_hot(
        limit=limit,
        sort=sort,
        position=position,
        max_age=max_age,
        max_value_eur=max_value_eur,
        min_tier=min_tier,
        max_tier=max_tier,
        min_contract_years=min_contract_years,
        max_contract_years=max_contract_years,
    )
