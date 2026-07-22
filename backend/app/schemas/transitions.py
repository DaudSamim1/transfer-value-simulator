"""Pydantic models for the Transition Simulator."""
from __future__ import annotations

from datetime import date
from enum import Enum

from pydantic import BaseModel, Field


class Confidence(str, Enum):
    very_low = "very_low"
    low = "low"
    medium = "medium"
    high = "high"


class LeagueOption(BaseModel):
    league_id: str
    league_name: str
    tier: int
    country_name: str | None = None
    confederation: str | None = None


class ClubOption(BaseModel):
    club_id: int
    club_name: str
    league_id: str | None = None
    league_name: str | None = None
    tier: int | None = None


class ClubSquadMember(BaseModel):
    """A player currently on the destination club's books."""

    player_id: int
    name: str
    position: str | None = None
    sub_position: str | None = None
    age: float | None = None
    market_value_eur: float | None = None
    image_url: str | None = None


class ClubSquad(BaseModel):
    club_id: int
    club_name: str
    league_name: str | None = None
    season: int | None = None
    count: int
    members: list[ClubSquadMember]


class Destination(BaseModel):
    """Resolved destination the simulation ran against."""

    kind: str  # "club" or "league"
    club_id: int | None = None
    club_name: str | None = None
    league_id: str | None = None
    league_name: str | None = None
    tier: int | None = None


class ReplacementCandidate(BaseModel):
    """Squad member most likely affected if the signing goes through."""

    player_id: int
    name: str
    position: str | None = None
    sub_position: str | None = None
    age: float | None = None
    market_value_eur: float | None = None
    image_url: str | None = None
    fit_score: float = Field(..., ge=0, le=1)
    rationale: str


class SimilarTransition(BaseModel):
    """A real, named precedent, shown with its before/after value."""

    player_name: str
    transfer_date: date
    age_at_transfer: float
    from_club_name: str | None = None
    to_club_name: str | None = None
    from_league_name: str | None = None
    to_league_name: str | None = None
    from_tier: int
    to_tier: int
    value_before_eur: float
    value_after_eur: float
    delta_pct: float
    delta_pct_adjusted: float
    days_after: int
    similarity: float = Field(..., ge=0, le=1)


class TransitionSimulation(BaseModel):
    player_id: int
    player_name: str
    current_value_eur: float | None
    destination: Destination
    horizon_months: int

    # Headline forecast.
    predicted_low_eur: float
    predicted_high_eur: float
    predicted_mid_eur: float
    expected_delta_low_pct: float
    expected_delta_high_pct: float
    expected_delta_mid_pct: float
    confidence: Confidence

    # Evidence.
    sample_size: int
    share_value_up: float = Field(..., ge=0, le=1)
    share_value_down: float = Field(..., ge=0, le=1)
    median_delta_pct: float
    median_delta_pct_adjusted: float
    comparables: list[SimilarTransition]
    replacement_candidates: list[ReplacementCandidate] = Field(default_factory=list)

    # Honesty layer.
    narrative: str
    uncertainty_note: str | None = None
    method_notes: list[str]
