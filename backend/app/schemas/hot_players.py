"""Response models for the Hot Players discovery board."""
from __future__ import annotations

from pydantic import BaseModel, Field


class OpportunitySignal(BaseModel):
    key: str
    label: str
    score: float = Field(..., ge=0, le=100)
    detail: str


class HotPlayerCard(BaseModel):
    player_id: int
    name: str
    position: str | None = None
    sub_position: str | None = None
    club_name: str | None = None
    league_name: str | None = None
    league_tier: int | None = None
    age: float | None = None
    image_url: str | None = None
    market_value_eur: float | None = None
    highest_market_value_eur: float | None = None
    discount_to_peak_pct: float | None = Field(
        None, description="How far below peak value (0 = at peak)."
    )
    contract_years_remaining: float | None = None
    annual_wage_eur: float | None = None
    release_clause_eur: float | None = None
    minutes_share: float | None = None
    xg_per90: float | None = None
    xa_per90: float | None = None
    momentum_pct: float | None = Field(
        None, description="Approx. 12-month market-value change (%)."
    )
    opportunity_score: float = Field(..., ge=0, le=100)
    why: list[str] = Field(default_factory=list)
    signals: list[OpportunitySignal] = Field(default_factory=list)


class HotPlayersResponse(BaseModel):
    count: int
    sort: str
    results: list[HotPlayerCard]
    method_notes: list[str] = Field(default_factory=list)
