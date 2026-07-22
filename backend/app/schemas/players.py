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


class PlayerTransfer(BaseModel):
    """One club-to-club move in the player's career."""

    transfer_date: date
    transfer_season: str | None = None
    from_club_name: str | None = None
    to_club_name: str | None = None
    from_league_name: str | None = None
    to_league_name: str | None = None
    transfer_fee_eur: float | None = None
    market_value_eur: float | None = None


class ClubStint(BaseModel):
    """Time spent at a club inferred from recorded appearances."""

    club_name: str
    league_name: str | None = None
    from_date: date
    to_date: date
    appearances: int = Field(..., ge=1)
    market_value_in_eur: float | None = None
    market_value_out_eur: float | None = None


class PlayingTime(BaseModel):
    """Latest-season minutes and share of club playing time."""

    season: int | None = None
    minutes: float | None = None
    matches: int | None = None
    minutes_share: float | None = Field(
        None,
        description="Player minutes / (club games × 90) — share of available pitch time (0–1).",
    )
    starts: int | None = None
    bench_appearances: int | None = None


class ContractEnrichment(BaseModel):
    agent_name: str | None = None
    release_clause_eur: float | None = None
    release_clause_source: str | None = None
    last_transfer_fee_eur: float | None = None
    estimated_agent_fee_eur: float | None = None
    agent_fee_is_estimate: bool = False


class WageInfo(BaseModel):
    season: int | None = None
    annual_gross_eur: float | None = None
    weekly_gross_eur: float | None = None
    source: str | None = None


class XgInfo(BaseModel):
    season: int | None = None
    xg: float | None = None
    xa: float | None = None
    npxg: float | None = None
    xg_per90: float | None = None
    xa_per90: float | None = None
    source: str | None = None


class InjuryRecord(BaseModel):
    injury_type: str | None = None
    from_date: date | None = None
    to_date: date | None = None
    days_out: float | None = None
    games_missed: float | None = None
    source: str | None = None


class ClubFinanceSummary(BaseModel):
    club_id: int
    club_name: str | None = None
    squad_market_value_eur: float | None = None
    net_transfer_record_eur: float | None = None
    net_transfer_record: str | None = None
    stadium_name: str | None = None
    stadium_seats: int | None = None
    average_age: float | None = None
    foreigners_percentage: float | None = None


class RumorItem(BaseModel):
    title: str
    url: str | None = None
    published_at: date | None = None
    summary: str | None = None
    heat: float | None = None
    source: str | None = None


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
    contract_expires: date | None = None
    contract_years_remaining: float | None = Field(
        None,
        description="Years left on current club contract (0 if expired).",
    )
    value_history: list[ValuationPoint]
    percentiles: list[PercentileMetric]
    percentile_context: str = Field(
        ...,
        description="Which population the percentiles are computed against.",
    )
    transfer_history: list[PlayerTransfer] = Field(
        default_factory=list,
        description="Club moves, most recent first.",
    )
    club_history: list[ClubStint] = Field(
        default_factory=list,
        description="Clubs played for (from appearances), most recent stint first.",
    )
    playing_time: PlayingTime | None = None
    contract_enrichment: ContractEnrichment | None = None
    wages: WageInfo | None = None
    xg: XgInfo | None = None
    injuries: list[InjuryRecord] = Field(default_factory=list)
    club_finances: ClubFinanceSummary | None = None
    rumors: list[RumorItem] = Field(default_factory=list)
