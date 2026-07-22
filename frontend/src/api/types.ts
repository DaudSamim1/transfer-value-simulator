// Type definitions mirroring the FastAPI Pydantic response models.

export interface PlayerSummary {
  player_id: number;
  name: string;
  position: string | null;
  sub_position: string | null;
  club_name: string | null;
  league_name: string | null;
  league_tier: number | null;
  market_value_eur: number | null;
  age: number | null;
  image_url: string | null;
}

export interface SearchResponse {
  query: string;
  count: number;
  results: PlayerSummary[];
}

export interface ValuationPoint {
  date: string;
  market_value_eur: number;
}

export interface PercentileMetric {
  key: string;
  label: string;
  value: number;
  percentile: number;
}

export interface PlayerTransfer {
  transfer_date: string;
  transfer_season: string | null;
  from_club_name: string | null;
  to_club_name: string | null;
  from_league_name: string | null;
  to_league_name: string | null;
  transfer_fee_eur: number | null;
  market_value_eur: number | null;
}

export interface ClubStint {
  club_name: string;
  league_name: string | null;
  from_date: string;
  to_date: string;
  appearances: number;
  market_value_in_eur: number | null;
  market_value_out_eur: number | null;
}

export interface PlayerProfile {
  player_id: number;
  name: string;
  position: string | null;
  sub_position: string | null;
  age: number | null;
  foot: string | null;
  height_cm: number | null;
  nationality: string | null;
  club_name: string | null;
  league_name: string | null;
  league_tier: number | null;
  market_value_eur: number | null;
  highest_market_value_eur: number | null;
  image_url: string | null;
  contract_expires: string | null;
  contract_years_remaining: number | null;
  value_history: ValuationPoint[];
  percentiles: PercentileMetric[];
  percentile_context: string;
  transfer_history: PlayerTransfer[];
  club_history: ClubStint[];
}

export interface LeagueOption {
  league_id: string;
  league_name: string;
  tier: number;
  country_name: string | null;
  confederation: string | null;
}

export interface ClubOption {
  club_id: number;
  club_name: string;
  league_id: string | null;
  league_name: string | null;
  tier: number | null;
}

export interface ClubSquadMember {
  player_id: number;
  name: string;
  position: string | null;
  sub_position: string | null;
  age: number | null;
  market_value_eur: number | null;
  image_url: string | null;
}

export interface ClubSquad {
  club_id: number;
  club_name: string;
  league_name: string | null;
  season: number | null;
  count: number;
  members: ClubSquadMember[];
}

export interface Destination {
  kind: string;
  club_id: number | null;
  club_name: string | null;
  league_id: string | null;
  league_name: string | null;
  tier: number | null;
}

export type Confidence = "very_low" | "low" | "medium" | "high";

export interface SimilarTransition {
  player_name: string;
  transfer_date: string;
  age_at_transfer: number;
  from_club_name: string | null;
  to_club_name: string | null;
  from_league_name: string | null;
  to_league_name: string | null;
  from_tier: number;
  to_tier: number;
  value_before_eur: number;
  value_after_eur: number;
  delta_pct: number;
  delta_pct_adjusted: number;
  days_after: number;
  similarity: number;
}

export interface ReplacementCandidate {
  player_id: number;
  name: string;
  position: string | null;
  sub_position: string | null;
  age: number | null;
  market_value_eur: number | null;
  image_url: string | null;
  fit_score: number;
  rationale: string;
}

export interface TransitionSimulation {
  player_id: number;
  player_name: string;
  current_value_eur: number | null;
  destination: Destination;
  horizon_months: number;
  predicted_low_eur: number;
  predicted_high_eur: number;
  predicted_mid_eur: number;
  expected_delta_low_pct: number;
  expected_delta_high_pct: number;
  expected_delta_mid_pct: number;
  confidence: Confidence;
  sample_size: number;
  share_value_up: number;
  share_value_down: number;
  median_delta_pct: number;
  median_delta_pct_adjusted: number;
  comparables: SimilarTransition[];
  replacement_candidates: ReplacementCandidate[];
  narrative: string;
  uncertainty_note: string | null;
  method_notes: string[];
}
