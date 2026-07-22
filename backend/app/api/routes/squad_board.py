"""Squad investment board endpoint."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.deps import get_squad_board_service
from app.schemas.squad_board import SquadInvestmentBoard
from app.services.squad_board_service import SquadBoardService

router = APIRouter(prefix="/api/clubs", tags=["squad-board"])


@router.get("/{club_id}/investment", response_model=SquadInvestmentBoard)
def get_squad_investment_board(
    club_id: int,
    limit: int = Query(60, ge=1, le=80),
    service: SquadBoardService = Depends(get_squad_board_service),
) -> SquadInvestmentBoard:
    board = service.board(club_id, limit=limit)
    if board is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Club {club_id} not found.",
        )
    return board
