"""Comparable-transition matching.

Given a player and a resolved destination, score every historical transition by
how similar the *move* is, and return a ranked pool. This is the evidence engine
behind every forecast, so the similarity definition is deliberately explicit and
documented (see README "How we define similar").
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.core.constants import LEAGUE_TIER_COUNT

# Feature weights for the similarity score (sum to 1.0). Destination and origin
# tier dominate because the brief's question is fundamentally about the *shape*
# of the move (where from -> where to); age and value refine within that.
WEIGHT_TO_TIER: float = 0.35
WEIGHT_FROM_TIER: float = 0.30
WEIGHT_AGE: float = 0.20
WEIGHT_VALUE: float = 0.15

AGE_SCALE_YEARS: float = 3.0  # ~1 age band; larger gaps decay similarity
VALUE_LOG_SCALE: float = 1.0  # ~2.7x value ratio halves the value similarity
# Below this score a transition is too dissimilar to count as evidence.
SIMILARITY_FLOOR: float = 0.35
MAX_POOL: int = 60  # cap the distribution pool for stable percentiles


@dataclass(frozen=True)
class TransitionQuery:
    """The move we want precedents for."""

    position: str
    age: float
    from_tier: int
    to_tier: int
    market_value_eur: float


def _tier_similarity(diff: np.ndarray) -> np.ndarray:
    return np.clip(1.0 - np.abs(diff) / LEAGUE_TIER_COUNT, 0.0, 1.0)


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
        """Return same-position transitions ranked by similarity to ``query``.

        Position is a hard filter (a striker's value dynamics are not evidence
        for a keeper's). Everything else is a soft, weighted score.
        """
        df = self._transitions
        pool = df[df["position"] == query.position].copy()
        if pool.empty:
            return pool.assign(similarity=[])

        to_sim = _tier_similarity(pool["to_tier"].to_numpy() - query.to_tier)
        from_sim = _tier_similarity(pool["from_tier"].to_numpy() - query.from_tier)
        age_sim = _age_similarity(pool["age_at_transfer"].to_numpy() - query.age)
        value_sim = _value_similarity(
            pool["value_before"].to_numpy(), query.market_value_eur
        )

        pool["similarity"] = (
            WEIGHT_TO_TIER * to_sim
            + WEIGHT_FROM_TIER * from_sim
            + WEIGHT_AGE * age_sim
            + WEIGHT_VALUE * value_sim
        )
        pool = pool[pool["similarity"] >= SIMILARITY_FLOOR]
        pool = pool.sort_values("similarity", ascending=False).head(MAX_POOL)
        return pool.reset_index(drop=True)
