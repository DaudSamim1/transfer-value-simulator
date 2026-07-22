"""Tests for the comparable-transition matching (the evidence engine)."""
from __future__ import annotations

import pandas as pd
import pytest

from app.services.comparables_service import (
    SAME_CLUB_SCORE,
    SIMILARITY_FLOOR,
    ComparablesService,
    TransitionQuery,
)


def _transitions() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {
                "position": "Attack",
                "from_club_id": 100,
                "to_club_id": 200,
                "from_club_tier": 2,
                "to_club_tier": 1,
                "from_tier": 2,
                "to_tier": 1,
                "age_at_transfer": 24.0,
                "value_before": 20_000_000,
                "delta_pct": 0.30,
                "delta_pct_adjusted": 0.20,
                "player_name": "Ideal Match",
            },
            {
                "position": "Attack",
                "from_club_id": 999,
                "to_club_id": 888,
                "from_club_tier": 5,
                "to_club_tier": 5,
                "from_tier": 5,
                "to_tier": 5,
                "age_at_transfer": 35.0,
                "value_before": 300_000,
                "delta_pct": -0.5,
                "delta_pct_adjusted": -0.6,
                "player_name": "Distant Attack",
            },
            {
                "position": "Attack",
                "from_club_id": 100,
                "to_club_id": 200,
                "from_club_tier": 2,
                "to_club_tier": 1,
                "from_tier": 2,
                "to_tier": 1,
                "age_at_transfer": 24.0,
                "value_before": 20_000_000,
                "delta_pct": 0.15,
                "delta_pct_adjusted": 0.10,
                "player_name": "Same Club Move",
            },
            {
                "position": "Goalkeeper",
                "from_club_id": 100,
                "to_club_id": 200,
                "from_club_tier": 2,
                "to_club_tier": 1,
                "from_tier": 2,
                "to_tier": 1,
                "age_at_transfer": 24.0,
                "value_before": 20_000_000,
                "delta_pct": 0.10,
                "delta_pct_adjusted": 0.05,
                "player_name": "Wrong Position",
            },
        ]
    )


@pytest.fixture
def service() -> ComparablesService:
    return ComparablesService(_transitions())


@pytest.fixture
def query() -> TransitionQuery:
    return TransitionQuery(
        position="Attack",
        age=24.0,
        from_club_id=100,
        to_club_id=200,
        from_club_tier=2,
        to_club_tier=1,
        from_tier=2,
        to_tier=1,
        market_value_eur=20_000_000,
    )


def test_position_is_a_hard_filter(service: ComparablesService, query: TransitionQuery) -> None:
    pool = service.find(query)
    assert (pool["position"] == "Attack").all()
    assert "Wrong Position" not in pool["player_name"].tolist()


def test_identical_club_move_scores_highest(
    service: ComparablesService, query: TransitionQuery
) -> None:
    pool = service.find(query)
    top = pool.iloc[0]
    assert top["similarity"] == pytest.approx(SAME_CLUB_SCORE, abs=1e-6)


def test_ranking_orders_by_similarity(service: ComparablesService, query: TransitionQuery) -> None:
    pool = service.find(query)
    sims = pool["similarity"].tolist()
    assert sims == sorted(sims, reverse=True)


def test_dissimilar_move_is_filtered_below_floor(
    service: ComparablesService, query: TransitionQuery
) -> None:
    pool = service.find(query)
    assert "Distant Attack" not in pool["player_name"].tolist()
    assert (pool["similarity"] >= SIMILARITY_FLOOR).all()


def test_empty_pool_for_absent_position() -> None:
    svc = ComparablesService(_transitions())
    q = TransitionQuery(
        position="Midfield",
        age=24.0,
        from_club_id=100,
        to_club_id=200,
        from_club_tier=2,
        to_club_tier=1,
        market_value_eur=20_000_000,
    )
    assert svc.find(q).empty
