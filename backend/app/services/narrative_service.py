"""Generates the plain-language summary and honesty notes for a simulation.

The narrative stitches the comps together the way a scout would explain them, and
the notes make the model's limits explicit on screen (survivorship, confounding,
small-N) rather than burying them in a README.
"""
from __future__ import annotations

import pandas as pd

from app.schemas.transitions import Confidence, Destination
from app.services.valuation_service import Forecast

_CONFIDENCE_WORD: dict[Confidence, str] = {
    Confidence.very_low: "very low",
    Confidence.low: "low",
    Confidence.medium: "moderate",
    Confidence.high: "high",
}


def _fmt_pct(value: float) -> str:
    sign = "+" if value >= 0 else ""
    return f"{sign}{value:.0f}%"


def _direction(value: float) -> str:
    if value > 3:
        return "gained"
    if value < -3:
        return "lost"
    return "roughly held"


class NarrativeService:
    def build_narrative(
        self,
        forecast: Forecast,
        pool: pd.DataFrame,
        destination: Destination,
    ) -> str:
        dest = destination.club_name or destination.league_name or "this destination"
        if forecast.sample_size == 0:
            return (
                f"We could not find comparable historical moves to {dest} for a "
                "player with this profile, so no evidence-based forecast is possible."
            )

        direction = _direction(forecast.median_delta_pct)
        magnitude = abs(forecast.median_delta_pct)
        top = pool.head(2)["player_name"].tolist()
        names = " and ".join(top) if top else "the closest precedents"

        base = (
            f"Players with a similar profile moving to clubs like {dest} have historically "
            f"{direction} a median of {magnitude:.0f}% in market value within 12 "
            f"months. Of {forecast.sample_size} comparable moves, "
            f"{forecast.share_up * 100:.0f}% gained value and "
            f"{forecast.share_down * 100:.0f}% lost it. {names} are among the "
            "closest precedents."
        )
        adj = forecast.median_delta_pct_adjusted
        if abs(adj - forecast.median_delta_pct) >= 5:
            base += (
                f" Stripping out general market inflation, the typical move looks "
                f"more like {_fmt_pct(adj)} -- {_direction(adj)} value."
            )
        return base

    def build_uncertainty_note(self, forecast: Forecast) -> str | None:
        if forecast.sample_size == 0:
            return (
                "No comparable precedents were found for this exact profile. Treat "
                "any number here as a guess, not a forecast."
            )
        if forecast.confidence in (Confidence.very_low, Confidence.low):
            return (
                f"This is a thin sample ({forecast.sample_size} comparable moves), so "
                f"confidence is {_CONFIDENCE_WORD[forecast.confidence]}. The range is "
                "wide on purpose -- do not read the midpoint as a precise estimate."
            )
        return None

    def method_notes(self, forecast: Forecast) -> list[str]:
        return [
            "Horizon: value change measured 12 months after the transfer, applied "
            "consistently to every comparable.",
            "Similarity: same position group (hard filter), then weighted on "
            "origin club, destination club (exact club match scores highest), "
            "club strength tier, age and pre-move value.",
            "Survivorship: comparables that lost value are included -- "
            f"{forecast.share_down * 100:.0f}% of this pool went down.",
            "Confounding: the median is also reported adjusted for general market "
            "inflation; age-curve, playing time and injuries are not controlled for.",
            "Range = 25th-75th percentile of comparable outcomes, weighted by "
            "similarity; it is the middle of the evidence, not a point estimate.",
        ]
