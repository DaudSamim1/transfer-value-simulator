"""Heuristic squad-replacement hints for a hypothetical signing.

This is not a prediction of who will be sold — it surfaces incumbents at the
destination club in the same position group who would most likely feel the
squeeze (similar role/value, or lower value in the same line).
"""
from __future__ import annotations

import math

import pandas as pd

from app.core.utils import clean_float, compute_age
from app.repositories.player_repository import PlayerRepository
from app.schemas.transitions import ReplacementCandidate

MAX_REPLACEMENTS: int = 5


def _replacement_score_and_rationale(
    incoming_value: float,
    incumbent_value: float,
    incoming_sub: str | None,
    incumbent_sub: str | None,
) -> tuple[float, str]:
    score = 0.35
    parts: list[str] = ["Same position group"]

    if incoming_sub and incumbent_sub and incoming_sub == incumbent_sub:
        score += 0.15
        parts.append(f"same role ({incumbent_sub})")

    if incoming_value <= 0 or incumbent_value <= 0:
        rationale = " · ".join(parts) + " · value data incomplete"
        return min(1.0, score), rationale

    ratio = incumbent_value / incoming_value
    if incumbent_value <= incoming_value * 0.9:
        score += 0.45
        parts.append("lower market value — often displaced on an upgrade signing")
    elif ratio <= 1.15:
        score += 0.4
        parts.append("similar market value — direct competition for minutes")
    else:
        proximity = math.exp(-((math.log(ratio)) ** 2) / 0.8)
        score += 0.25 * proximity
        parts.append("higher squad value — competes for the same line")

    return min(1.0, score), " · ".join(parts)


class ReplacementService:
    def __init__(self, players: PlayerRepository) -> None:
        self._players = players

    def suggest(
        self,
        club_id: int | None,
        signing_player_id: int,
        signing_row: pd.Series,
        incoming_value: float,
    ) -> list[ReplacementCandidate]:
        if club_id is None:
            return []

        position = str(signing_row.get("position") or "")
        if not position or position == "Unknown":
            return []

        squad = self._players.for_club(club_id, limit=80)
        if squad.empty:
            return []

        pool = squad[squad["position"] == position].copy()
        pool = pool[pool["player_id"] != signing_player_id]
        if pool.empty:
            return []

        signing_sub = _opt_str(signing_row.get("sub_position"))
        scored: list[tuple[float, ReplacementCandidate]] = []

        for _, r in pool.iterrows():
            inc_val = clean_float(r.get("market_value_in_eur")) or 0.0
            fit, rationale = _replacement_score_and_rationale(
                incoming_value, inc_val, signing_sub, _opt_str(r.get("sub_position"))
            )
            scored.append(
                (
                    fit,
                    ReplacementCandidate(
                        player_id=int(r["player_id"]),
                        name=str(r["name"]),
                        position=_opt_str(r.get("position")),
                        sub_position=_opt_str(r.get("sub_position")),
                        age=compute_age(r.get("date_of_birth")),
                        market_value_eur=clean_float(r.get("market_value_in_eur")),
                        image_url=_opt_str(r.get("image_url")),
                        fit_score=round(fit, 3),
                        rationale=rationale,
                    ),
                )
            )

        scored.sort(key=lambda x: x[0], reverse=True)
        return [item[1] for item in scored[:MAX_REPLACEMENTS]]


def _opt_str(value: object) -> str | None:
    if value is None or pd.isna(value):
        return None
    return str(value)
