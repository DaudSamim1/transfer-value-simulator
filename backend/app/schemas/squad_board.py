"""Squad investment board response models."""
from __future__ import annotations

from pydantic import BaseModel, Field


class SquadPositionBreakdown(BaseModel):
    position: str
    count: int
    total_value_eur: float | None = None


class ClubInvestmentStats(BaseModel):
    club_id: int
    club_name: str
    league_name: str | None = None
    league_tier: int | None = None
    season: int | None = None
    squad_size: int
    total_market_value_eur: float | None = None
    average_player_value_eur: float | None = None
    average_age: float | None = None
    net_transfer_record_eur: float | None = None
    net_transfer_record: str | None = None
    stadium_name: str | None = None
    stadium_seats: int | None = None
    foreigners_percentage: float | None = None
    estimated_wage_bill_eur: float | None = Field(
        None,
        description="Sum of known annual wages for squad members (partial coverage).",
    )
    wage_coverage: int = Field(
        0, description="How many squad members have a known wage."
    )
    positions: list[SquadPositionBreakdown] = Field(default_factory=list)


class SquadInvestmentPlayer(BaseModel):
    player_id: int
    name: str
    position: str | None = None
    sub_position: str | None = None
    age: float | None = None
    image_url: str | None = None
    market_value_eur: float | None = None
    highest_market_value_eur: float | None = None
    discount_to_peak_pct: float | None = None
    contract_years_remaining: float | None = None
    annual_wage_eur: float | None = None
    minutes_share: float | None = None
    xg_per90: float | None = None
    xa_per90: float | None = None
    goals_per90: float | None = None
    assists_per90: float | None = None
    goal_contributions_per90_pct: float | None = None


class SquadInvestmentBoard(BaseModel):
    club: ClubInvestmentStats
    players: list[SquadInvestmentPlayer]
    method_notes: list[str] = Field(default_factory=list)
