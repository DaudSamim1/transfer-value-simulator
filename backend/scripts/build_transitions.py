"""Offline ETL: turn raw Transfermarkt CSVs into the prepared artefacts the API
serves at runtime.

Outputs (written to ``data/prep`` as parquet):
  - players.parquet        slim player profiles for search + profile views
  - valuations.parquet     historical market-value timeline per player
  - clubs.parquet          club -> league lookup for the destination picker
  - leagues.parquet        league metadata + data-driven strength score + tier
  - transitions.parquet    the analytical core: one row per real transfer with
                           value before / value 12 months after (raw + inflation
                           adjusted), age, position, and origin/destination tiers
  - player_stats.parquet   per-90 performance metrics + within-position percentiles
  - meta.json              build parameters and row counts for transparency

Design decisions (also documented in the README):
  * Horizon = 12 months (see app/core/constants). The "after" valuation is the
    one nearest +365 days within an acceptance window.
  * "Similar league" is defined by a data-driven strength score (90th-percentile
    market value of the league's players) bucketed into 5 tiers, rather than a
    hand-maintained ranking we would have to defend line by line.
  * Confounding: we store both the raw delta and a delta adjusted for general
    market inflation (median market value over time), so the UI/model can strip
    out "the whole market went up" from "this move added value".

Run from the backend/ directory:  python scripts/build_transitions.py
"""
from __future__ import annotations

import gzip
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

# Allow "from app.core..." when run as a script from backend/.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.core.constants import (  # noqa: E402
    AFTER_WINDOW_MAX_DAYS,
    AFTER_WINDOW_MIN_DAYS,
    BEFORE_WINDOW_DAYS,
    HORIZON_DAYS,
    LEAGUE_TIER_COUNT,
)

RAW_DIR = Path("data/raw")
PREP_DIR = Path("data/prep")
# Guard against Transfermarkt's occasional far-future/garbage transfer dates.
MAX_VALID_DATE = pd.Timestamp("2026-08-01")
# Only summarise recent seasons for the "current level" percentile view.
STATS_SINCE = pd.Timestamp("2021-07-01")


def _read_csv(name: str, **kwargs) -> pd.DataFrame:
    path = RAW_DIR / f"{name}.csv.gz"
    with gzip.open(path, "rt", encoding="utf-8", newline="") as fh:
        return pd.read_csv(fh, **kwargs)


def load_players() -> pd.DataFrame:
    df = _read_csv("players")
    keep = [
        "player_id",
        "name",
        "position",
        "sub_position",
        "date_of_birth",
        "foot",
        "height_in_cm",
        "country_of_citizenship",
        "current_club_id",
        "current_club_name",
        "current_club_domestic_competition_id",
        "market_value_in_eur",
        "highest_market_value_in_eur",
        "image_url",
        "last_season",
    ]
    df = df[keep].copy()
    df["date_of_birth"] = pd.to_datetime(df["date_of_birth"], errors="coerce")
    df["market_value_in_eur"] = pd.to_numeric(df["market_value_in_eur"], errors="coerce")
    df["highest_market_value_in_eur"] = pd.to_numeric(
        df["highest_market_value_in_eur"], errors="coerce"
    )
    df["position"] = df["position"].fillna("Unknown")
    return df


def load_valuations() -> pd.DataFrame:
    df = _read_csv("player_valuations")
    df = df[["player_id", "date", "market_value_in_eur", "current_club_id"]].copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df["market_value_in_eur"] = pd.to_numeric(df["market_value_in_eur"], errors="coerce")
    df = df.dropna(subset=["date", "market_value_in_eur"])
    df = df[df["market_value_in_eur"] > 0]
    df = df.sort_values(["player_id", "date"]).reset_index(drop=True)
    return df


def load_clubs() -> pd.DataFrame:
    df = _read_csv("clubs")
    df = df[["club_id", "name", "domestic_competition_id"]].copy()
    df = df.rename(columns={"name": "club_name", "domestic_competition_id": "league_id"})
    return df


def load_competitions() -> pd.DataFrame:
    df = _read_csv("competitions")
    df = df[
        ["competition_id", "name", "sub_type", "type", "country_name", "confederation"]
    ].copy()
    # Domestic leagues only for club-to-club tiering.
    df = df[df["type"] == "domestic_league"].copy()
    df = df.rename(columns={"competition_id": "league_id", "name": "league_name"})
    return df


def build_league_strength(
    players: pd.DataFrame, competitions: pd.DataFrame
) -> pd.DataFrame:
    """Strength = 90th-percentile market value of a league's players.

    Using a high percentile (rather than the mean) captures the level of top
    talent a league sustains while being robust to the long tail of fringe
    squad players. Leagues are then bucketed into tiers by quantile.
    """
    valued = players[players["market_value_in_eur"] > 0]
    grp = valued.groupby("current_club_domestic_competition_id")["market_value_in_eur"]
    strength = grp.quantile(0.90).rename("strength_score")
    counts = grp.size().rename("player_count")
    league = pd.concat([strength, counts], axis=1).reset_index()
    league = league.rename(columns={"current_club_domestic_competition_id": "league_id"})
    # Ignore leagues with too few valued players to tier reliably.
    league = league[league["player_count"] >= 20].copy()

    league["strength_rank"] = league["strength_score"].rank(ascending=False, method="min")
    # Tier 1 = strongest. qcut on the *negative* score so tier 1 gets top scores.
    league["tier"] = pd.qcut(
        -league["strength_score"], LEAGUE_TIER_COUNT, labels=range(1, LEAGUE_TIER_COUNT + 1)
    ).astype(int)

    league = league.merge(competitions, on="league_id", how="left")
    league["league_name"] = league["league_name"].fillna(league["league_id"])
    return league


def _nearest_before(dates: np.ndarray, values: np.ndarray, target: np.datetime64,
                    min_date: np.datetime64) -> float | None:
    """Latest valuation with date <= target and >= min_date."""
    mask = (dates <= target) & (dates >= min_date)
    if not mask.any():
        return None
    idx = np.where(mask)[0][-1]  # dates are sorted ascending
    return float(values[idx])


def _nearest_after(dates: np.ndarray, values: np.ndarray, transfer: np.datetime64,
                   horizon: np.timedelta64, lo: np.datetime64, hi: np.datetime64
                   ) -> tuple[float, int] | None:
    """Valuation closest to transfer+horizon within [lo, hi]."""
    mask = (dates >= lo) & (dates <= hi) & (dates > transfer)
    if not mask.any():
        return None
    cand_idx = np.where(mask)[0]
    target = transfer + horizon
    diffs = np.abs(dates[cand_idx] - target)
    best = cand_idx[int(np.argmin(diffs))]
    days_after = int((dates[best] - transfer) / np.timedelta64(1, "D"))
    return float(values[best]), days_after


def build_inflation_index(valuations: pd.DataFrame) -> pd.Series:
    """Monthly median market value across all players -> a market-inflation index.

    We compare a transfer's before/after against this index to separate general
    market drift from the effect of the move itself.
    """
    idx = valuations.set_index("date")["market_value_in_eur"].resample("MS").median()
    idx = idx.ffill().bfill()
    return idx


def _index_at(index: pd.Series, when: pd.Timestamp) -> float:
    month = pd.Timestamp(year=when.year, month=when.month, day=1)
    if month in index.index:
        return float(index.loc[month])
    # Clamp to range.
    if month < index.index[0]:
        return float(index.iloc[0])
    return float(index.iloc[-1])


def build_transitions(
    players: pd.DataFrame,
    valuations: pd.DataFrame,
    clubs: pd.DataFrame,
    league: pd.DataFrame,
) -> pd.DataFrame:
    transfers = _read_csv("transfers")
    transfers = transfers[
        ["player_id", "transfer_date", "from_club_id", "to_club_id",
         "from_club_name", "to_club_name", "market_value_in_eur", "player_name"]
    ].copy()
    transfers["transfer_date"] = pd.to_datetime(transfers["transfer_date"], errors="coerce")
    transfers = transfers.dropna(subset=["transfer_date", "from_club_id", "to_club_id"])
    transfers = transfers[transfers["transfer_date"] <= MAX_VALID_DATE]
    transfers = transfers[transfers["from_club_id"] != transfers["to_club_id"]]

    club_league = clubs.set_index("club_id")["league_id"].to_dict()
    tier_map = league.set_index("league_id")["tier"].to_dict()
    strength_map = league.set_index("league_id")["strength_score"].to_dict()
    lname_map = league.set_index("league_id")["league_name"].to_dict()

    pmeta = players.set_index("player_id")[["position", "sub_position", "date_of_birth"]]
    pmeta_dob = pmeta["date_of_birth"].to_dict()
    pmeta_pos = pmeta["position"].to_dict()
    pmeta_sub = pmeta["sub_position"].to_dict()

    inflation = build_inflation_index(valuations)

    # Pre-group valuations per player into sorted numpy arrays for fast lookup.
    val_by_player: dict[int, tuple[np.ndarray, np.ndarray]] = {}
    for pid, sub in valuations.groupby("player_id"):
        val_by_player[int(pid)] = (
            sub["date"].values.astype("datetime64[ns]"),
            sub["market_value_in_eur"].values.astype(float),
        )

    horizon = np.timedelta64(HORIZON_DAYS, "D")
    rows: list[dict] = []
    for t in transfers.itertuples(index=False):
        pid = int(t.player_id)
        arrs = val_by_player.get(pid)
        if arrs is None:
            continue
        dates, values = arrs
        tdate = np.datetime64(t.transfer_date)

        before = _nearest_before(
            dates, values, tdate,
            tdate - np.timedelta64(BEFORE_WINDOW_DAYS, "D"),
        )
        if before is None:
            # Fall back to the market value stamped on the transfer record.
            mv = pd.to_numeric(t.market_value_in_eur, errors="coerce")
            before = float(mv) if pd.notna(mv) and mv > 0 else None
        if not before:
            continue

        after = _nearest_after(
            dates, values, tdate, horizon,
            tdate + np.timedelta64(AFTER_WINDOW_MIN_DAYS, "D"),
            tdate + np.timedelta64(AFTER_WINDOW_MAX_DAYS, "D"),
        )
        if after is None:
            continue
        after_value, days_after = after

        from_league = club_league.get(int(t.from_club_id))
        to_league = club_league.get(int(t.to_club_id))
        from_tier = tier_map.get(from_league)
        to_tier = tier_map.get(to_league)
        if from_tier is None or to_tier is None:
            continue

        tdate_ts = pd.Timestamp(t.transfer_date)
        dob = pmeta_dob.get(pid)
        age = (
            round((tdate_ts - dob).days / 365.25, 1)
            if pd.notna(dob) else None
        )
        if age is None or age < 15 or age > 45:
            continue

        after_ts = tdate_ts + pd.Timedelta(days=days_after)
        infl_factor = _index_at(inflation, after_ts) / _index_at(inflation, tdate_ts)
        after_adjusted = after_value / infl_factor if infl_factor else after_value

        delta = after_value / before - 1.0
        delta_adj = after_adjusted / before - 1.0

        rows.append(
            {
                "player_id": pid,
                "player_name": t.player_name,
                "transfer_date": tdate_ts,
                "from_club_name": t.from_club_name,
                "to_club_name": t.to_club_name,
                "from_league_id": from_league,
                "to_league_id": to_league,
                "from_league_name": lname_map.get(from_league, from_league),
                "to_league_name": lname_map.get(to_league, to_league),
                "from_tier": int(from_tier),
                "to_tier": int(to_tier),
                "tier_change": int(from_tier) - int(to_tier),  # +ve = step up
                "from_strength": strength_map.get(from_league),
                "to_strength": strength_map.get(to_league),
                "position": pmeta_pos.get(pid, "Unknown"),
                "sub_position": pmeta_sub.get(pid),
                "age_at_transfer": age,
                "value_before": before,
                "value_after": after_value,
                "value_after_adjusted": after_adjusted,
                "delta_pct": delta,
                "delta_pct_adjusted": delta_adj,
                "days_after": days_after,
            }
        )

    out = pd.DataFrame(rows)
    # Drop absurd deltas that indicate data errors, not real moves.
    out = out[(out["delta_pct"] > -0.95) & (out["delta_pct"] < 10.0)]
    # The inflation index is noisy in sparse early years; clip the adjusted
    # figure so a single wild ratio can't distort the "controlled" view.
    out["delta_pct_adjusted"] = out["delta_pct_adjusted"].clip(-0.95, 10.0)
    return out.reset_index(drop=True)


def build_player_stats(players: pd.DataFrame) -> pd.DataFrame:
    """Per-90 performance metrics over recent seasons + within-position percentiles."""
    apps = _read_csv("appearances")
    apps = apps[[
        "player_id", "date", "goals", "assists", "minutes_played",
        "yellow_cards", "red_cards",
    ]].copy()
    apps["date"] = pd.to_datetime(apps["date"], errors="coerce")
    apps = apps.dropna(subset=["date"])
    apps = apps[apps["date"] >= STATS_SINCE]
    for col in ["goals", "assists", "minutes_played", "yellow_cards", "red_cards"]:
        apps[col] = pd.to_numeric(apps[col], errors="coerce").fillna(0)

    agg = apps.groupby("player_id").agg(
        minutes=("minutes_played", "sum"),
        goals=("goals", "sum"),
        assists=("assists", "sum"),
        yellow=("yellow_cards", "sum"),
        red=("red_cards", "sum"),
        matches=("date", "count"),
    ).reset_index()
    agg = agg[agg["minutes"] >= 900]  # ~10 full matches minimum to be meaningful

    per90 = 90.0 / agg["minutes"]
    agg["goals_per90"] = agg["goals"] * per90
    agg["assists_per90"] = agg["assists"] * per90
    agg["goal_contributions_per90"] = (agg["goals"] + agg["assists"]) * per90
    agg["cards_per90"] = (agg["yellow"] + agg["red"]) * per90

    agg = agg.merge(players[["player_id", "position"]], on="player_id", how="left")
    agg["position"] = agg["position"].fillna("Unknown")

    metrics = [
        "goals_per90", "assists_per90", "goal_contributions_per90",
        "minutes", "matches",
    ]
    for m in metrics:
        agg[f"{m}_pct"] = (
            agg.groupby("position")[m].rank(pct=True) * 100.0
        ).round(1)
    return agg


def main() -> None:
    PREP_DIR.mkdir(parents=True, exist_ok=True)
    print("Loading raw tables...")
    players = load_players()
    valuations = load_valuations()
    clubs = load_clubs()
    competitions = load_competitions()

    print("Building league strength / tiers...")
    league = build_league_strength(players, competitions)

    print("Building transitions (this is the analytical core)...")
    transitions = build_transitions(players, valuations, clubs, league)

    print("Building performance percentiles...")
    stats = build_player_stats(players)

    # Attach league name + tier onto players/clubs for the API.
    lslim = league[["league_id", "league_name", "tier", "strength_score"]]
    players = players.merge(
        lslim.rename(columns={"league_id": "current_club_domestic_competition_id",
                              "league_name": "league_name",
                              "tier": "league_tier"}),
        on="current_club_domestic_competition_id", how="left",
    )
    clubs = clubs.merge(lslim, on="league_id", how="left")

    print("Writing parquet artefacts...")
    players.to_parquet(PREP_DIR / "players.parquet", index=False)
    valuations.to_parquet(PREP_DIR / "valuations.parquet", index=False)
    clubs.to_parquet(PREP_DIR / "clubs.parquet", index=False)
    league.to_parquet(PREP_DIR / "leagues.parquet", index=False)
    transitions.to_parquet(PREP_DIR / "transitions.parquet", index=False)
    stats.to_parquet(PREP_DIR / "player_stats.parquet", index=False)

    meta = {
        "horizon_days": HORIZON_DAYS,
        "after_window_days": [AFTER_WINDOW_MIN_DAYS, AFTER_WINDOW_MAX_DAYS],
        "before_window_days": BEFORE_WINDOW_DAYS,
        "league_tier_count": LEAGUE_TIER_COUNT,
        "stats_since": STATS_SINCE.strftime("%Y-%m-%d"),
        "counts": {
            "players": int(len(players)),
            "valuations": int(len(valuations)),
            "clubs": int(len(clubs)),
            "leagues": int(len(league)),
            "transitions": int(len(transitions)),
            "player_stats": int(len(stats)),
        },
    }
    with open(PREP_DIR / "meta.json", "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2)

    print("Done. Row counts:")
    print(json.dumps(meta["counts"], indent=2))


if __name__ == "__main__":
    main()
