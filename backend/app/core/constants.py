"""Shared constants used by both the offline ETL and the runtime services.

Keeping these in one place guarantees the transition dataset is built with the
same assumptions the API reasons about (horizon, position grouping, tiers).
"""
from __future__ import annotations

# --- Value-transition horizon -------------------------------------------------
# We measure how a player's market value moved exactly 12 months after a move.
# A transfer's "after" valuation is the one closest to +365 days, and it must
# fall inside the acceptance window below so we never stretch a stale valuation
# across an implausible gap.
HORIZON_DAYS: int = 365
AFTER_WINDOW_MIN_DAYS: int = 180  # earliest a valuation may count as "after"
AFTER_WINDOW_MAX_DAYS: int = 550  # latest a valuation may count as "after"
BEFORE_WINDOW_DAYS: int = 365  # how far back a "before" valuation may be sourced

# --- Position grouping --------------------------------------------------------
# Transfermarkt `position` is already coarse (Goalkeeper/Defender/Midfield/
# Attack). We compare within these groups so a striker is never benchmarked
# against a keeper.
POSITION_GROUPS: tuple[str, ...] = ("Goalkeeper", "Defender", "Midfield", "Attack")

# --- League tiering -----------------------------------------------------------
# Leagues are bucketed 1 (strongest) .. 5 (weakest) using a data-driven strength
# score (see build_transitions.build_league_strength). Tier count is a balance
# between granularity and having enough comps per bucket.
LEAGUE_TIER_COUNT: int = 5

# --- Comparable pool / confidence --------------------------------------------
# Minimum comps before we call a forecast anything better than "low" confidence.
MIN_COMPS_LOW: int = 3
MIN_COMPS_MEDIUM: int = 8
MIN_COMPS_HIGH: int = 20

# Predicted-range percentiles taken across the comparable delta distribution.
RANGE_LOW_PCT: float = 25.0
RANGE_HIGH_PCT: float = 75.0
