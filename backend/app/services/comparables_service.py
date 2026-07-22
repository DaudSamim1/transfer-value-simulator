"""Comparable-transition matching.

Given a player and a resolved destination club, score historical transitions by
how similar the *club-to-club move* is (same destination club, similar origin
club, age and pre-move value). League tiers are only a fallback when club ids
are missing from the query.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.core.constants import LEAGUE_TIER_COUNT

# Club-to-club move shape dominates; age and value refine within that.
WEIGHT_TO_CLUB: float = 0.35
WEIGHT_FROM_CLUB: float = 0.30
WEIGHT_AGE: float = 0.20
WEIGHT_VALUE: float = 0.15

SAME_CLUB_SCORE: float = 1.0
SAME_CLUB_TIER_SCORE: float = 0.72

AGE_SCALE_YEARS: float = 3.0
VALUE_LOG_SCALE: float = 1.0
SIMILARITY_FLOOR: float = 0.35
MAX_POOL: int = 60


@dataclass(frozen=True)
class TransitionQuery:
    """The move we want precedents for."""

    position: str
    age: float
    market_value_eur: float
    from_club_id: int | None = None
    to_club_id: int | None = None
    from_club_tier: int | None = None
    to_club_tier: int | None = None
    # League-tier fallback (legacy / league-only destinations).
    from_tier: int = LEAGUE_TIER_COUNT
    to_tier: int = LEAGUE_TIER_COUNT


def _tier_similarity(diff: np.ndarray) -> np.ndarray:
    return np.clip(1.0 - np.abs(diff) / LEAGUE_TIER_COUNT, 0.0, 1.0)


def _club_similarity(
    pool_club_ids: np.ndarray,
    pool_club_tiers: np.ndarray,
    target_club_id: int | None,
    target_club_tier: int | None,
    pool_league_tiers: np.ndarray | None,
    target_league_tier: int | None,
) -> np.ndarray:
    """Score how close each comp's club side is to the target club."""
    if target_club_tier is not None:
        tier_sim = _tier_similarity(pool_club_tiers - float(target_club_tier))
        same_tier = np.isclose(pool_club_tiers, float(target_club_tier))
        sim = np.where(same_tier, np.maximum(tier_sim, SAME_CLUB_TIER_SCORE), tier_sim)
    elif target_league_tier is not None and pool_league_tiers is not None:
        sim = _tier_similarity(pool_league_tiers - float(target_league_tier))
    else:
        sim = np.full(len(pool_club_ids), 0.5)

    if target_club_id is not None:
        same_club = pool_club_ids.astype(int) == int(target_club_id)
        sim = np.where(same_club, SAME_CLUB_SCORE, sim)
    return sim


def _age_similarity(age_diff: np.ndarray) -> np.ndarray:
    return np.exp(-((age_diff / AGE_SCALE_YEARS) ** 2))


def _value_similarity(value_before: np.ndarray, target_value: float) -> np.ndarray:
    if target_value <= 0:
        return np.ones_like(value_before)
    safe = np.where(value_before > 0, value_before, np.nan)
    log_ratio = np.abs(np.log(safe / target_value))
    sim = np.exp(-((log_ratio / VALUE_LOG_SCALE) ** 2))
    return np.nan_to_num(sim, nan=0.0)


class ComparablesService:
    def __init__(self, transitions: pd.DataFrame) -> None:
        self._transitions = transitions

    def find(self, query: TransitionQuery) -> pd.DataFrame:
        """Return same-position transitions ranked by club-move similarity."""
        df = self._transitions
        pool = df[df["position"] == query.position].copy()
        if pool.empty:
            return pool.assign(similarity=[])

        has_club_cols = "to_club_id" in pool.columns and "from_club_id" in pool.columns

        if has_club_cols and (
            query.to_club_id is not None or query.to_club_tier is not None
        ):
            to_sim = _club_similarity(
                pool["to_club_id"].to_numpy(),
                pool["to_club_tier"].to_numpy()
                if "to_club_tier" in pool.columns
                else pool["to_tier"].to_numpy(),
                query.to_club_id,
                query.to_club_tier,
                pool["to_tier"].to_numpy(),
                query.to_tier,
            )
            from_sim = _club_similarity(
                pool["from_club_id"].to_numpy(),
                pool["from_club_tier"].to_numpy()
                if "from_club_tier" in pool.columns
                else pool["from_tier"].to_numpy(),
                query.from_club_id,
                query.from_club_tier,
                pool["from_tier"].to_numpy(),
                query.from_tier,
            )
        else:
            to_sim = _tier_similarity(pool["to_tier"].to_numpy() - query.to_tier)
            from_sim = _tier_similarity(pool["from_tier"].to_numpy() - query.from_tier)

        age_sim = _age_similarity(pool["age_at_transfer"].to_numpy() - query.age)
        value_sim = _value_similarity(
            pool["value_before"].to_numpy(), query.market_value_eur
        )

        pool["similarity"] = (
            WEIGHT_TO_CLUB * to_sim
            + WEIGHT_FROM_CLUB * from_sim
            + WEIGHT_AGE * age_sim
            + WEIGHT_VALUE * value_sim
        )
        pool = pool[pool["similarity"] >= SIMILARITY_FLOOR]
        pool = pool.sort_values("similarity", ascending=False).head(MAX_POOL)
        return pool.reset_index(drop=True)
