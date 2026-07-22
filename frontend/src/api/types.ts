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

export interface PlayingTime {
  season: number | null;
  minutes: number | null;
  matches: number | null;
  minutes_share: number | null;
  starts: number | null;
  bench_appearances: number | null;
}

export interface ContractEnrichment {
  agent_name: string | null;
  release_clause_eur: number | null;
  release_clause_source: string | null;
  last_transfer_fee_eur: number | null;
  estimated_agent_fee_eur: number | null;
  agent_fee_is_estimate: boolean;
}

export interface WageInfo {
  season: number | null;
  annual_gross_eur: number | null;
  weekly_gross_eur: number | null;
  source: string | null;
}

export interface XgInfo {
  season: number | null;
  xg: number | null;
  xa: number | null;
  npxg: number | null;
  xg_per90: number | null;
  xa_per90: number | null;
  source: string | null;
}

export interface InjuryRecord {
  injury_type: string | null;
  from_date: string | null;
  to_date: string | null;
  days_out: number | null;
  games_missed: number | null;
  source: string | null;
}

export interface ClubFinanceSummary {
  club_id: number;
  club_name: string | null;
  squad_market_value_eur: number | null;
  net_transfer_record_eur: number | null;
  net_transfer_record: string | null;
  stadium_name: string | null;
  stadium_seats: number | null;
  average_age: number | null;
  foreigners_percentage: number | null;
}

export interface RumorItem {
  title: string;
  url: string | null;
  published_at: string | null;
  summary: string | null;
  heat: number | null;
  source: string | null;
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
  playing_time: PlayingTime | null;
  contract_enrichment: ContractEnrichment | null;
  wages: WageInfo | null;
  xg: XgInfo | null;
  injuries: InjuryRecord[];
  club_finances: ClubFinanceSummary | null;
  rumors: RumorItem[];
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

export interface OpportunitySignal {
  key: string;
  label: string;
  score: number;
  detail: string;
}

export interface HotPlayerCard {
  player_id: number;
  name: string;
  position: string | null;
  sub_position: string | null;
  club_name: string | null;
  league_name: string | null;
  league_tier: number | null;
  age: number | null;
  image_url: string | null;
  market_value_eur: number | null;
  highest_market_value_eur: number | null;
  discount_to_peak_pct: number | null;
  contract_years_remaining: number | null;
  annual_wage_eur: number | null;
  release_clause_eur: number | null;
  minutes_share: number | null;
  xg_per90: number | null;
  xa_per90: number | null;
  momentum_pct: number | null;
  opportunity_score: number;
  why: string[];
  signals: OpportunitySignal[];
}

export interface HotPlayersResponse {
  count: number;
  sort: string;
  results: HotPlayerCard[];
  method_notes: string[];
}

export interface SquadPositionBreakdown {
  position: string;
  count: number;
  total_value_eur: number | null;
}

export interface ClubInvestmentStats {
  club_id: number;
  club_name: string;
  league_name: string | null;
  league_tier: number | null;
  season: number | null;
  squad_size: number;
  total_market_value_eur: number | null;
  average_player_value_eur: number | null;
  average_age: number | null;
  net_transfer_record_eur: number | null;
  net_transfer_record: string | null;
  stadium_name: string | null;
  stadium_seats: number | null;
  foreigners_percentage: number | null;
  estimated_wage_bill_eur: number | null;
  wage_coverage: number;
  positions: SquadPositionBreakdown[];
}

export interface SquadInvestmentPlayer {
  player_id: number;
  name: string;
  position: string | null;
  sub_position: string | null;
  age: number | null;
  image_url: string | null;
  market_value_eur: number | null;
  highest_market_value_eur: number | null;
  discount_to_peak_pct: number | null;
  contract_years_remaining: number | null;
  annual_wage_eur: number | null;
  minutes_share: number | null;
  xg_per90: number | null;
  xa_per90: number | null;
  goals_per90: number | null;
  assists_per90: number | null;
  goal_contributions_per90_pct: number | null;
}

export interface SquadInvestmentBoard {
  club: ClubInvestmentStats;
  players: SquadInvestmentPlayer[];
  method_notes: string[];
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
