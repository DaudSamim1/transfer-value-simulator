"""Pydantic response models for the player views."""
from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field


class PlayerSummary(BaseModel):
    """Enough to identify a player at a glance in search results."""

    player_id: int
    name: str
    position: str | None = None
    sub_position: str | None = None
    club_name: str | None = None
    league_name: str | None = None
    league_tier: int | None = None
    market_value_eur: float | None = None
    age: float | None = None
    image_url: str | None = None


class SearchResponse(BaseModel):
    query: str
    count: int
    results: list[PlayerSummary]


class ValuationPoint(BaseModel):
    date: date
    market_value_eur: float


class PercentileMetric(BaseModel):
    key: str
    label: str
    value: float
    percentile: float = Field(..., ge=0, le=100)


class PlayerProfile(BaseModel):
    player_id: int
    name: str
    position: str | None = None
    sub_position: str | None = None
    age: float | None = None
    foot: str | None = None
    height_cm: int | None = None
    nationality: str | None = None
    club_name: str | None = None
    league_name: str | None = None
    league_tier: int | None = None
    market_value_eur: float | None = None
    highest_market_value_eur: float | None = None
    image_url: str | None = None
    value_history: list[ValuationPoint]
    percentiles: list[PercentileMetric]
    percentile_context: str = Field(
        ...,
        description="Which population the percentiles are computed against.",
    )
