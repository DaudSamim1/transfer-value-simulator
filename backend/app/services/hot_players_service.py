"""Hot Players: explainable buy-low opportunity ranking.

Scores active players on discount-to-peak, value momentum, age window,
contract leverage, minutes, xG vs price, and wage efficiency — then returns
an ordered board with plain-language reasons.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from app.core.utils import clean_float, compute_age, contract_years_remaining
from app.data.loader import DataStore
from app.schemas.hot_players import HotPlayerCard, HotPlayersResponse, OpportunitySignal

# Ideal age bands by broad position (buy-low / develop-and-sell window).
_AGE_BANDS: dict[str, tuple[float, float]] = {
    "Goalkeeper": (23.0, 32.0),
    "Defender": (21.0, 28.0),
    "Midfield": (20.0, 27.0),
    "Attack": (19.0, 27.0),
}
_DEFAULT_AGE_BAND = (20.0, 28.0)

METHOD_NOTES = [
    "Opportunity score blends discount to peak, 12-month value momentum, "
    "age window, contract length, minutes share, xG vs price, and wage efficiency.",
    "Scores are relative within the active Big-value pool — not a transfer price prediction.",
    "Missing enrichment (wage / xG) simply omits that signal; it does not penalise the player.",
]


def _age_band(position: object) -> tuple[float, float]:
    pos = str(position or "")
    for key, band in _AGE_BANDS.items():
        if key.lower() in pos.lower():
            return band
    return _DEFAULT_AGE_BAND


def _clip01(x: float) -> float:
    return float(np.clip(x, 0.0, 1.0))


class HotPlayersService:
    def __init__(self, store: DataStore) -> None:
        self._store = store
        self._board: pd.DataFrame | None = None

    def _ensure_board(self) -> pd.DataFrame:
        if self._board is None:
            self._board = self._build_board()
        return self._board

    def _build_board(self) -> pd.DataFrame:
        players = self._store.players.copy()
        players["last_season"] = pd.to_numeric(players["last_season"], errors="coerce")
        players["market_value_in_eur"] = pd.to_numeric(
            players["market_value_in_eur"], errors="coerce"
        )
        players["highest_market_value_in_eur"] = pd.to_numeric(
            players["highest_market_value_in_eur"], errors="coerce"
        )
        # Commercially relevant, recently active pool.
        pool = players[
            (players["last_season"] >= 2024)
            & (players["market_value_in_eur"].fillna(0) >= 5_000_000)
            & (players["league_tier"].fillna(99) <= 3)
        ].copy()
        if pool.empty:
            return pool

        pool["age"] = pool["date_of_birth"].map(compute_age)
        pool["contract_years_remaining"] = pool["contract_expiration_date"].map(
            contract_years_remaining
        )
        peak = pool["highest_market_value_in_eur"]
        cur = pool["market_value_in_eur"]
        pool["discount_to_peak_pct"] = np.where(
            (peak > 0) & cur.notna(),
            np.clip((1.0 - cur / peak) * 100.0, 0.0, 100.0),
            np.nan,
        )

        # 12-month momentum from valuations (vectorised).
        pool = pool.merge(self._momentum(pool["player_id"]), on="player_id", how="left")

        # Enrichment joins (latest tables).
        minutes = self._store.player_minutes_latest
        if not minutes.empty and "player_id" in minutes.columns:
            pool = pool.merge(
                minutes[["player_id", "minutes_share", "minutes"]].rename(
                    columns={"minutes": "season_minutes"}
                ),
                on="player_id",
                how="left",
            )
        else:
            pool["minutes_share"] = np.nan
            pool["season_minutes"] = np.nan

        wages = self._store.player_wages_latest
        if not wages.empty and "player_id" in wages.columns:
            pool = pool.merge(
                wages[["player_id", "annual_gross_eur"]],
                on="player_id",
                how="left",
            )
        else:
            pool["annual_gross_eur"] = np.nan

        xg = self._store.player_xg_latest
        if not xg.empty and "player_id" in xg.columns:
            keep = [c for c in ["player_id", "xg_per90", "xa_per90", "xg"] if c in xg.columns]
            pool = pool.merge(xg[keep], on="player_id", how="left")
        else:
            pool["xg_per90"] = np.nan
            pool["xa_per90"] = np.nan

        contracts = self._store.player_contracts_ext
        if not contracts.empty and "player_id" in contracts.columns:
            keep = [
                c
                for c in ["player_id", "release_clause_eur", "agent_name"]
                if c in contracts.columns
            ]
            pool = pool.merge(contracts[keep], on="player_id", how="left")
        else:
            pool["release_clause_eur"] = np.nan

        stats = self._store.player_stats
        if not stats.empty and "player_id" in stats.columns:
            keep = [
                c
                for c in [
                    "player_id",
                    "goal_contributions_per90_pct",
                    "goals_per90_pct",
                ]
                if c in stats.columns
            ]
            pool = pool.merge(stats[keep], on="player_id", how="left")
        else:
            pool["goal_contributions_per90_pct"] = np.nan

        pool = self._score(pool)
        return pool

    def _momentum(self, player_ids: pd.Series) -> pd.DataFrame:
        vals = self._store.valuations
        if vals.empty:
            return pd.DataFrame({"player_id": [], "momentum_pct": []})
        v = vals[vals["player_id"].isin(player_ids)].copy()
        if v.empty:
            return pd.DataFrame({"player_id": player_ids.unique(), "momentum_pct": np.nan})
        v["date"] = pd.to_datetime(v["date"], errors="coerce")
        v["market_value_in_eur"] = pd.to_numeric(v["market_value_in_eur"], errors="coerce")
        v = v.dropna(subset=["date", "market_value_in_eur", "player_id"])
        latest = (
            v.sort_values("date")
            .groupby("player_id", as_index=False)
            .tail(1)[["player_id", "date", "market_value_in_eur"]]
            .rename(columns={"date": "latest_date", "market_value_in_eur": "latest_value"})
        )
        target = latest.copy()
        target["target_date"] = target["latest_date"] - pd.Timedelta(days=365)
        hist = v.merge(target[["player_id", "target_date"]], on="player_id", how="inner")
        hist = hist[hist["date"] <= hist["target_date"]]
        if hist.empty:
            latest["momentum_pct"] = np.nan
            return latest[["player_id", "momentum_pct"]]
        past = (
            hist.sort_values("date")
            .groupby("player_id", as_index=False)
            .tail(1)[["player_id", "market_value_in_eur"]]
            .rename(columns={"market_value_in_eur": "past_value"})
        )
        out = latest.merge(past, on="player_id", how="left")
        # Ignore toy baselines (academy values) that create 1000%+ spikes.
        out["momentum_pct"] = np.where(
            (out["past_value"] >= 500_000) & out["latest_value"].notna(),
            np.clip(
                (out["latest_value"] / out["past_value"] - 1.0) * 100.0,
                -90.0,
                250.0,
            ),
            np.nan,
        )
        return out[["player_id", "momentum_pct"]]

    def _score(self, pool: pd.DataFrame) -> pd.DataFrame:
        rows = []
        for _, r in pool.iterrows():
            signals: list[dict] = []
            weights: list[tuple[float, float]] = []

            # 1) Discount to peak — bargain if below peak but still valuable.
            disc = clean_float(r.get("discount_to_peak_pct"))
            if disc is not None and disc > 5:
                # Sweet spot 15–45% off peak; extreme dumps score a bit less.
                if disc < 15:
                    s = disc / 15 * 55
                elif disc <= 45:
                    s = 55 + (disc - 15) / 30 * 35
                else:
                    s = 90 - min(disc - 45, 40) * 0.5
                s = _clip01(s / 100) * 100
                signals.append(
                    {
                        "key": "discount",
                        "label": "Discount to peak",
                        "score": round(s, 1),
                        "detail": f"{disc:.0f}% below career peak value",
                    }
                )
                weights.append((s, 1.4))

            # 2) Momentum — rising value is hotter.
            mom = clean_float(r.get("momentum_pct"))
            if mom is not None:
                s = _clip01((mom + 20) / 60) * 100  # -20%→0, +40%→100
                signals.append(
                    {
                        "key": "momentum",
                        "label": "Value momentum",
                        "score": round(s, 1),
                        "detail": (
                            f"{mom:+.0f}% market value over ~12 months"
                            if abs(mom) >= 1
                            else "Flat market value over ~12 months"
                        ),
                    }
                )
                weights.append((s, 1.2))

            # 3) Age window
            age = clean_float(r.get("age"))
            if age is not None:
                lo, hi = _age_band(r.get("position"))
                if lo <= age <= hi:
                    mid = (lo + hi) / 2
                    s = 100 - abs(age - mid) / max(hi - lo, 1) * 40
                elif age < lo:
                    s = max(20, 70 - (lo - age) * 10)
                else:
                    s = max(10, 70 - (age - hi) * 12)
                signals.append(
                    {
                        "key": "age",
                        "label": "Age window",
                        "score": round(s, 1),
                        "detail": f"Age {age:.0f} · target band {lo:.0f}–{hi:.0f}",
                    }
                )
                weights.append((s, 1.0))

            # 4) Contract leverage — 0.5–2.5y left is often negotiable.
            years = clean_float(r.get("contract_years_remaining"))
            if years is not None:
                if 0.5 <= years <= 2.5:
                    s = 85 + (1.5 - abs(years - 1.5)) * 10
                elif years < 0.5:
                    s = 55  # free-agent chaos / short window
                elif years <= 4:
                    s = 50 - (years - 2.5) * 8
                else:
                    s = 25
                signals.append(
                    {
                        "key": "contract",
                        "label": "Contract leverage",
                        "score": round(max(0, min(100, s)), 1),
                        "detail": f"{years:.1f} years left on contract",
                    }
                )
                weights.append((max(0, min(100, s)), 0.9))

            # 5) Minutes reliability
            share = clean_float(r.get("minutes_share"))
            if share is not None:
                s = _clip01(share / 0.75) * 100
                signals.append(
                    {
                        "key": "minutes",
                        "label": "Playing time",
                        "score": round(s, 1),
                        "detail": f"{share * 100:.0f}% of available club minutes",
                    }
                )
                weights.append((s, 0.8))

            # 6) xG vs price — high xG/90 at mid value
            xg90 = clean_float(r.get("xg_per90"))
            value = clean_float(r.get("market_value_in_eur"))
            if xg90 is not None and value is not None and value > 0:
                # Rough: 0.4 xG/90 is elite attacker; scale by value band.
                raw = xg90 / 0.45
                value_factor = 1.0 - _clip01(np.log10(max(value, 1)) / 9)  # cheaper → higher
                s = _clip01(raw * 0.65 + value_factor * 0.35) * 100
                signals.append(
                    {
                        "key": "xg",
                        "label": "xG vs price",
                        "score": round(s, 1),
                        "detail": f"{xg90:.2f} xG/90 at {value/1e6:.1f}M value",
                    }
                )
                weights.append((s, 1.1))

            # 7) Wage efficiency — value per € wage (higher = more asset-like)
            wage = clean_float(r.get("annual_gross_eur"))
            if wage is not None and wage > 0 and value is not None:
                ratio = value / wage  # market value / annual wage
                s = _clip01((ratio - 2) / 12) * 100  # 2×→0, 14×→100
                signals.append(
                    {
                        "key": "wage",
                        "label": "Wage efficiency",
                        "score": round(s, 1),
                        "detail": f"Value ≈ {ratio:.1f}× annual wage",
                    }
                )
                weights.append((s, 0.9))

            # 8) Clause accessibility
            clause = clean_float(r.get("release_clause_eur"))
            if clause is not None and value is not None and value > 0:
                mult = clause / value
                # Clause near or below ~1.3× MV is more "buyable"
                s = _clip01((2.5 - mult) / 1.5) * 100
                signals.append(
                    {
                        "key": "clause",
                        "label": "Release clause",
                        "score": round(s, 1),
                        "detail": f"Clause ≈ {mult:.1f}× market value",
                    }
                )
                weights.append((s, 0.7))

            # 9) Performance percentiles vs price
            pct = clean_float(r.get("goal_contributions_per90_pct"))
            if pct is not None and value is not None:
                value_factor = 1.0 - _clip01(np.log10(max(value, 1)) / 9)
                s = _clip01(pct / 100 * 0.7 + value_factor * 0.3) * 100
                signals.append(
                    {
                        "key": "output",
                        "label": "Output vs peers",
                        "score": round(s, 1),
                        "detail": f"{pct:.0f}th percentile goal contributions / 90",
                    }
                )
                weights.append((s, 0.8))

            if not weights:
                score = 0.0
            else:
                num = sum(s * w for s, w in weights)
                den = sum(w for _, w in weights)
                score = round(num / den, 1)

            why = [
                sig["detail"]
                for sig in sorted(signals, key=lambda x: x["score"], reverse=True)[:3]
            ]
            rows.append(
                {
                    **r.to_dict(),
                    "opportunity_score": score,
                    "signals_json": signals,
                    "why": why,
                }
            )

        scored = pd.DataFrame(rows)
        if scored.empty:
            return scored
        return scored.sort_values("opportunity_score", ascending=False).reset_index(
            drop=True
        )

    def list_hot(
        self,
        *,
        limit: int = 40,
        sort: str = "opportunity",
        position: str | None = None,
        max_age: float | None = None,
        max_value_eur: float | None = None,
        min_tier: int | None = None,
        max_tier: int | None = None,
        min_contract_years: float | None = None,
        max_contract_years: float | None = None,
    ) -> HotPlayersResponse:
        board = self._ensure_board().copy()
        if board.empty:
            return HotPlayersResponse(
                count=0, sort=sort, results=[], method_notes=METHOD_NOTES
            )

        if position:
            pos = position.casefold()
            mask = board["position"].fillna("").str.casefold().str.contains(pos, regex=False)
            mask |= board["sub_position"].fillna("").str.casefold().str.contains(
                pos, regex=False
            )
            board = board[mask]
        if max_age is not None:
            board = board[board["age"].fillna(99) <= max_age]
        if max_value_eur is not None:
            board = board[board["market_value_in_eur"].fillna(1e18) <= max_value_eur]
        if min_tier is not None:
            board = board[board["league_tier"].fillna(99) >= min_tier]
        if max_tier is not None:
            board = board[board["league_tier"].fillna(0) <= max_tier]
        if min_contract_years is not None:
            board = board[
                board["contract_years_remaining"].fillna(-1) >= min_contract_years
            ]
        if max_contract_years is not None:
            board = board[
                board["contract_years_remaining"].fillna(99) <= max_contract_years
            ]

        sort_key = sort.casefold()
        if sort_key in {"rising", "momentum", "fastest_risers"}:
            board = board.sort_values(
                "momentum_pct", ascending=False, na_position="last"
            )
            sort_out = "rising"
        elif sort_key in {"bargain", "discount"}:
            board = board.sort_values(
                "discount_to_peak_pct", ascending=False, na_position="last"
            )
            sort_out = "bargain"
        elif sort_key in {"expiring", "contract"}:
            board = board.sort_values(
                "contract_years_remaining", ascending=True, na_position="last"
            )
            sort_out = "expiring"
        else:
            board = board.sort_values(
                "opportunity_score", ascending=False, na_position="last"
            )
            sort_out = "opportunity"

        board = board.head(limit)
        results = [self._to_card(r) for _, r in board.iterrows()]
        return HotPlayersResponse(
            count=len(results),
            sort=sort_out,
            results=results,
            method_notes=METHOD_NOTES,
        )

    def _to_card(self, r: pd.Series) -> HotPlayerCard:
        signals_raw = r.get("signals_json") or []
        signals = [
            OpportunitySignal(
                key=str(s["key"]),
                label=str(s["label"]),
                score=float(s["score"]),
                detail=str(s["detail"]),
            )
            for s in signals_raw
        ]
        why = r.get("why") or []
        if isinstance(why, np.ndarray):
            why = why.tolist()
        return HotPlayerCard(
            player_id=int(r["player_id"]),
            name=str(r["name"]),
            position=_opt_str(r.get("position")),
            sub_position=_opt_str(r.get("sub_position")),
            club_name=_opt_str(r.get("current_club_name")),
            league_name=_opt_str(r.get("league_name")),
            league_tier=_opt_int(r.get("league_tier")),
            age=clean_float(r.get("age")),
            image_url=_opt_str(r.get("image_url")),
            market_value_eur=clean_float(r.get("market_value_in_eur")),
            highest_market_value_eur=clean_float(r.get("highest_market_value_in_eur")),
            discount_to_peak_pct=clean_float(r.get("discount_to_peak_pct")),
            contract_years_remaining=clean_float(r.get("contract_years_remaining")),
            annual_wage_eur=clean_float(r.get("annual_gross_eur")),
            release_clause_eur=clean_float(r.get("release_clause_eur")),
            minutes_share=clean_float(r.get("minutes_share")),
            xg_per90=clean_float(r.get("xg_per90")),
            xa_per90=clean_float(r.get("xa_per90")),
            momentum_pct=clean_float(r.get("momentum_pct")),
            opportunity_score=float(r.get("opportunity_score") or 0),
            why=[str(x) for x in why],
            signals=signals,
        )


def _opt_str(value: object) -> str | None:
    if value is None or (isinstance(value, float) and pd.isna(value)) or pd.isna(value):
        return None
    return str(value)


def _opt_int(value: object) -> int | None:
    num = pd.to_numeric(value, errors="coerce")
    if pd.isna(num):
        return None
    return int(num)