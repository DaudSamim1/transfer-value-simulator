"""Build enrichment artefacts: minutes, contracts/agents, club finances, injuries stub, rumors.

Sources for this pass:
  - Transfermarkt mirror (appearances, game_lineups, players, clubs, transfers)
  - BBC Sport football RSS for rumor headlines (optional; skipped if offline)

Wages / xG / release clauses from Capology/Understat are built by
``scripts/download_external_enrichment.py`` when network + deps are available,
then merged here if present under data/raw/external/.

Run from backend/:  python scripts/build_enrichment.py
"""
from __future__ import annotations

import gzip
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.core.constants import HORIZON_DAYS  # noqa: E402
from app.data.loader import normalize_text  # noqa: E402

RAW_DIR = Path("data/raw")
PREP_DIR = Path("data/prep")
EXTERNAL_DIR = RAW_DIR / "external"
STATS_SINCE = pd.Timestamp("2021-07-01")
MAX_VALID_DATE = pd.Timestamp("2026-08-01")
AGENT_FEE_RATE = 0.05  # industry heuristic when true fee unknown
BBC_FOOTBALL_RSS = "https://feeds.bbci.co.uk/sport/football/rss.xml"
EA_FC_PLAYERS = EXTERNAL_DIR / "ea_fc25_players.csv"


def _read_csv(name: str, **kwargs) -> pd.DataFrame:
    path = RAW_DIR / f"{name}.csv.gz"
    with gzip.open(path, "rt", encoding="utf-8", newline="") as fh:
        return pd.read_csv(fh, **kwargs)


def _parse_money(text: object) -> float | None:
    """Parse Transfermarkt-style money strings like '+€5.90m' / '-£1.2bn'."""
    if text is None or (isinstance(text, float) and np.isnan(text)):
        return None
    s = str(text).strip()
    if not s or s in {"-", "?", "nan"}:
        return None
    s = s.replace("€", "").replace("£", "").replace("$", "").replace(",", "").strip()
    sign = 1.0
    if s.startswith("+"):
        s = s[1:]
    elif s.startswith("-"):
        sign = -1.0
        s = s[1:]
    s = s.strip().lower()
    mult = 1.0
    if s.endswith("bn"):
        mult = 1_000_000_000
        s = s[:-2]
    elif s.endswith("m"):
        mult = 1_000_000
        s = s[:-1]
    elif s.endswith("k"):
        mult = 1_000
        s = s[:-1]
    try:
        return sign * float(s) * mult
    except ValueError:
        return None


def _load_ea_fc_players() -> pd.DataFrame:
    """EA FC / SoFIFA dump with release_clause + weekly wage (EUR)."""
    if not EA_FC_PLAYERS.exists():
        return pd.DataFrame()
    usecols = [
        "name",
        "full_name",
        "club_name",
        "release_clause",
        "wage",
        "value",
    ]
    header = list(pd.read_csv(EA_FC_PLAYERS, nrows=0).columns)
    cols = [c for c in usecols if c in header]
    if "name" not in cols and "full_name" not in cols:
        return pd.DataFrame()
    ea = pd.read_csv(EA_FC_PLAYERS, usecols=cols)
    ea["release_clause"] = pd.to_numeric(ea.get("release_clause"), errors="coerce")
    ea["wage"] = pd.to_numeric(ea.get("wage"), errors="coerce")
    ea["value"] = pd.to_numeric(ea.get("value"), errors="coerce")

    def _clean_label(val: object) -> str:
        if val is None or (isinstance(val, float) and np.isnan(val)):
            return ""
        s = str(val).replace("\xa0", " ").strip()
        # Scrape artefacts: "Jude … Bellingham -"
        if s.endswith(" -"):
            s = s[:-2].strip()
        # Drop trailing non-latin script blocks glued onto Latin names.
        s = re.split(r"[\u0600-\u06FF\u4e00-\u9fff]", s, maxsplit=1)[0].strip()
        return s

    ea["match_name"] = ea["full_name"].map(_clean_label)
    empty = ea["match_name"] == ""
    if "name" in ea.columns:
        ea.loc[empty, "match_name"] = ea.loc[empty, "name"].map(_clean_label)
    ea["name_norm"] = ea["match_name"].map(normalize_text)
    ea["short_norm"] = (
        ea["name"].map(_clean_label).map(normalize_text) if "name" in ea.columns else ""
    )
    ea["club_norm"] = (
        ea["club_name"].map(_clean_label).map(normalize_text)
        if "club_name" in ea.columns
        else ""
    )
    ea = ea[ea["name_norm"].astype(bool)]
    return ea.reset_index(drop=True)


def _fold_token(tok: str) -> str:
    """Collapse Scandinavian aa/å variants so haaland ≈ haland."""
    t = tok
    while "aa" in t:
        t = t.replace("aa", "a")
    return t


def _name_tokens(name_norm: str) -> list[str]:
    return [t for t in str(name_norm).split() if len(t) >= 2]


def _club_key(club_norm: object) -> str:
    if club_norm is None or (isinstance(club_norm, float) and np.isnan(club_norm)):
        return ""
    s = str(club_norm)
    for suffix in (" fc", " cf", " afc", " sc", " fk", " sk", " ac", " as"):
        if s.endswith(suffix):
            s = s[: -len(suffix)].strip()
    return s


def _match_ea_to_players(
    players: pd.DataFrame, ea: pd.DataFrame
) -> pd.DataFrame:
    """Map EA FC rows onto Transfermarkt player_id.

    Matching order:
      1. Exact unique normalized full name
      2. Exact name + club when the name is ambiguous
      3. Token-subset with club / last-name disambiguation and aa/å folding
         e.g. \"erling haaland\" ⊂ \"erling braut haland\"
    """
    if ea.empty or players.empty:
        return pd.DataFrame()

    plist = players[["player_id", "name"]].copy()
    if "current_club_name" in players.columns:
        plist["current_club_name"] = players["current_club_name"]
    else:
        plist["current_club_name"] = None
    plist["name_norm"] = plist["name"].map(normalize_text)
    plist["club_norm"] = plist["current_club_name"].map(normalize_text)
    plist["club_key"] = plist["club_norm"].map(_club_key)

    name_counts = plist.groupby("name_norm")["player_id"].nunique()
    unique_names = set(name_counts[name_counts == 1].index)

    # 1) Exact unique full-name match
    ea_unique = ea[ea["name_norm"].isin(unique_names)].copy()
    m1 = ea_unique.merge(
        plist[["player_id", "name_norm"]].drop_duplicates("name_norm"),
        on="name_norm",
        how="inner",
    )
    m1["match_method"] = "name_unique"
    claimed = set(m1["player_id"].tolist())

    # 2) Ambiguous / remaining: name + club
    remaining_ea = ea[~ea["name_norm"].isin(set(m1["name_norm"]))].copy()
    m2 = remaining_ea.merge(
        plist,
        on=["name_norm", "club_norm"],
        how="inner",
        suffixes=("", "_tm"),
    )
    m2 = m2[~m2["player_id"].isin(claimed)]
    m2["match_method"] = "name_club"
    claimed.update(m2["player_id"].tolist())

    # 3) Token subset for unique TM names not yet claimed
    unmatched_tm = plist[
        plist["name_norm"].isin(unique_names) & ~plist["player_id"].isin(claimed)
    ].copy()
    ea_pool = ea.copy()
    ea_pool["tokens"] = ea_pool["name_norm"].map(_name_tokens)
    ea_pool["folded"] = ea_pool["tokens"].map(
        lambda toks: {_fold_token(t) for t in toks}
    )
    ea_pool["club_key"] = ea_pool["club_norm"].map(_club_key)

    token_to_idxs: dict[str, list[int]] = {}
    for idx, folded in ea_pool["folded"].items():
        if not isinstance(folded, set):
            continue
        for tok in folded:
            if len(tok) < 3:
                continue
            token_to_idxs.setdefault(tok, []).append(idx)

    subset_rows: list[dict] = []
    used_ea_names = set(m1["name_norm"].tolist()) | set(m2["name_norm"].tolist())

    for row in unmatched_tm.itertuples(index=False):
        tm_tokens = _name_tokens(row.name_norm)
        if len(tm_tokens) < 2:
            continue
        folded_tm = [_fold_token(t) for t in tm_tokens]
        seed = min(
            folded_tm,
            key=lambda t: len(token_to_idxs.get(t, [])) if t in token_to_idxs else 10**9,
        )
        candidates = token_to_idxs.get(seed, [])
        hits: list[int] = []
        for eidx in candidates:
            if ea_pool.at[eidx, "name_norm"] in used_ea_names:
                continue
            ea_folded = ea_pool.at[eidx, "folded"]
            if not isinstance(ea_folded, set):
                continue
            if all(t in ea_folded for t in folded_tm):
                hits.append(eidx)
        if not hits:
            continue
        if len(hits) > 1:
            club_hits = [
                e
                for e in hits
                if row.club_key
                and ea_pool.at[e, "club_key"]
                and (
                    row.club_key == ea_pool.at[e, "club_key"]
                    or row.club_key.startswith(str(ea_pool.at[e, "club_key"]))
                    or str(ea_pool.at[e, "club_key"]).startswith(row.club_key)
                )
            ]
            if len(club_hits) == 1:
                hits = club_hits
            else:
                last = folded_tm[-1]
                last_hits = [
                    e
                    for e in hits
                    if _name_tokens(ea_pool.at[e, "name_norm"])
                    and _fold_token(_name_tokens(ea_pool.at[e, "name_norm"])[-1])
                    == last
                ]
                if len(last_hits) == 1:
                    hits = last_hits
                else:
                    continue
        eidx = hits[0]
        erow = ea_pool.loc[eidx]
        payload = {
            k: erow[k]
            for k in erow.index
            if k not in {"tokens", "folded", "club_key"}
        }
        payload["player_id"] = int(row.player_id)
        payload["match_method"] = "token_subset"
        subset_rows.append(payload)
        used_ea_names.add(erow["name_norm"])
        claimed.add(int(row.player_id))

    m3 = pd.DataFrame(subset_rows) if subset_rows else pd.DataFrame()

    parts = [p for p in (m1, m2, m3) if not p.empty]
    if not parts:
        return pd.DataFrame()
    matched = pd.concat(parts, ignore_index=True, sort=False)
    matched = matched.drop_duplicates(subset=["player_id"], keep="first")
    return matched


def build_player_minutes() -> pd.DataFrame:
    """Season-level minutes and playing-time share from appearances (+ lineups).

    ``minutes_share`` = player minutes / (club games × 90), i.e. share of
    *available* pitch time at that club — not share of the whole squad's
    summed minutes (which wrongly capped regulars around ~9%).
    """
    apps = _read_csv(
        "appearances",
        usecols=[
            "player_id",
            "player_club_id",
            "game_id",
            "date",
            "minutes_played",
        ],
    )
    apps["date"] = pd.to_datetime(apps["date"], errors="coerce")
    apps = apps.dropna(subset=["date", "player_id"])
    apps = apps[apps["date"] >= STATS_SINCE]
    apps = apps[apps["date"] <= MAX_VALID_DATE]
    apps["minutes_played"] = pd.to_numeric(
        apps["minutes_played"], errors="coerce"
    ).fillna(0)
    apps["season"] = apps["date"].map(
        lambda d: d.year if d.month >= 7 else d.year - 1
    )

    player_season = (
        apps.groupby(["player_id", "season", "player_club_id"], dropna=False)
        .agg(
            minutes=("minutes_played", "sum"),
            matches=("date", "count"),
            first_date=("date", "min"),
            last_date=("date", "max"),
        )
        .reset_index()
    )

    # Distinct club matches that season → available minutes ≈ games × 90.
    club_games = (
        apps.groupby(["season", "player_club_id"])["game_id"]
        .nunique()
        .rename("club_games")
        .reset_index()
    )
    player_season = player_season.merge(
        club_games, on=["season", "player_club_id"], how="left"
    )
    player_season["club_minutes"] = player_season["club_games"].fillna(0) * 90.0
    player_season["minutes_share"] = np.where(
        player_season["club_minutes"] > 0,
        player_season["minutes"] / player_season["club_minutes"],
        np.nan,
    )
    # Cap floating noise slightly over 100% (cup ET / data quirks).
    player_season["minutes_share"] = player_season["minutes_share"].clip(upper=1.05)

    # Starts from lineups when available.
    lineups_path = RAW_DIR / "game_lineups.csv.gz"
    if lineups_path.exists():
        lineups = _read_csv(
            "game_lineups",
            usecols=["player_id", "date", "club_id", "type"],
        )
        lineups["date"] = pd.to_datetime(lineups["date"], errors="coerce")
        lineups = lineups.dropna(subset=["date", "player_id"])
        lineups = lineups[lineups["date"] >= STATS_SINCE]
        lineups["season"] = lineups["date"].map(
            lambda d: d.year if d.month >= 7 else d.year - 1
        )
        starts = (
            lineups[lineups["type"].astype(str).str.lower() == "starting_lineup"]
            .groupby(["player_id", "season"])
            .size()
            .rename("starts")
            .reset_index()
        )
        benches = (
            lineups[lineups["type"].astype(str).str.lower() != "starting_lineup"]
            .groupby(["player_id", "season"])
            .size()
            .rename("bench_appearances")
            .reset_index()
        )
        player_season = player_season.merge(
            starts, on=["player_id", "season"], how="left"
        )
        player_season = player_season.merge(
            benches, on=["player_id", "season"], how="left"
        )
    else:
        player_season["starts"] = np.nan
        player_season["bench_appearances"] = np.nan

    player_season["starts"] = player_season["starts"].fillna(0).astype(int)
    player_season["bench_appearances"] = (
        player_season["bench_appearances"].fillna(0).astype(int)
    )
    player_season["source"] = "transfermarkt_appearances_lineups"
    player_season["as_of_date"] = pd.Timestamp.today().normalize()
    player_season = player_season.drop(columns=["club_games"], errors="ignore")

    return player_season.sort_values(
        ["player_id", "season"], ascending=[True, False]
    ).reset_index(drop=True)


def build_player_contracts_ext() -> pd.DataFrame:
    """Agent + contract fields; release clause filled later from external if present."""
    players = _read_csv(
        "players",
        usecols=[
            "player_id",
            "name",
            "agent_name",
            "contract_expiration_date",
            "market_value_in_eur",
        ],
    )
    players["contract_expiration_date"] = pd.to_datetime(
        players["contract_expiration_date"], errors="coerce"
    )
    players["market_value_in_eur"] = pd.to_numeric(
        players["market_value_in_eur"], errors="coerce"
    )

    transfers = _read_csv(
        "transfers",
        usecols=["player_id", "transfer_date", "transfer_fee", "market_value_in_eur"],
    )
    transfers["transfer_date"] = pd.to_datetime(transfers["transfer_date"], errors="coerce")
    transfers["transfer_fee"] = pd.to_numeric(transfers["transfer_fee"], errors="coerce")
    transfers = transfers.dropna(subset=["player_id", "transfer_date"])
    transfers = transfers[transfers["transfer_fee"].fillna(0) > 0]
    latest_fee = (
        transfers.sort_values("transfer_date")
        .groupby("player_id")
        .tail(1)[["player_id", "transfer_fee"]]
        .rename(columns={"transfer_fee": "last_transfer_fee_eur"})
    )

    out = players.merge(latest_fee, on="player_id", how="left")
    out["estimated_agent_fee_eur"] = out["last_transfer_fee_eur"] * AGENT_FEE_RATE
    out["agent_fee_is_estimate"] = out["estimated_agent_fee_eur"].notna()
    out["release_clause_eur"] = np.nan
    out["release_clause_source"] = None
    out["source"] = "transfermarkt_players"
    out["as_of_date"] = pd.Timestamp.today().normalize()

    # Manual CSV overrides (player_id already mapped).
    ext_clauses = EXTERNAL_DIR / "release_clauses.csv"
    if ext_clauses.exists():
        clauses = pd.read_csv(ext_clauses)
        if {"player_id", "release_clause_eur"}.issubset(clauses.columns):
            clauses = clauses.dropna(subset=["release_clause_eur"])
            if not clauses.empty:
                out = out.drop(
                    columns=["release_clause_eur", "release_clause_source"],
                    errors="ignore",
                )
                out = out.merge(
                    clauses[
                        ["player_id", "release_clause_eur", "release_clause_source"]
                    ],
                    on="player_id",
                    how="left",
                )

    # EA FC / SoFIFA release clauses (fill gaps only).
    ea = _load_ea_fc_players()
    if not ea.empty:
        # Need club names for disambiguation — reload slim players with club.
        slim = _read_csv(
            "players",
            usecols=["player_id", "name", "current_club_name"],
        )
        matched = _match_ea_to_players(slim, ea)
        if not matched.empty and "release_clause" in matched.columns:
            fill = matched[["player_id", "release_clause"]].dropna()
            fill = fill.rename(columns={"release_clause": "release_clause_eur"})
            fill["release_clause_source"] = "ea_fc25_sofifa"
            fill = fill.drop_duplicates("player_id")
            out = out.merge(fill, on="player_id", how="left", suffixes=("", "_ea"))
            if "release_clause_eur_ea" in out.columns:
                out["release_clause_eur"] = out["release_clause_eur"].fillna(
                    out["release_clause_eur_ea"]
                )
                out["release_clause_source"] = out["release_clause_source"].fillna(
                    out["release_clause_source_ea"]
                )
                out = out.drop(
                    columns=["release_clause_eur_ea", "release_clause_source_ea"],
                    errors="ignore",
                )

    return out[
        [
            "player_id",
            "name",
            "agent_name",
            "contract_expiration_date",
            "release_clause_eur",
            "release_clause_source",
            "last_transfer_fee_eur",
            "estimated_agent_fee_eur",
            "agent_fee_is_estimate",
            "source",
            "as_of_date",
        ]
    ]


def build_club_finances() -> pd.DataFrame:
    clubs = _read_csv("clubs")
    keep = [
        "club_id",
        "name",
        "domestic_competition_id",
        "total_market_value",
        "squad_size",
        "average_age",
        "foreigners_number",
        "foreigners_percentage",
        "national_team_players",
        "stadium_name",
        "stadium_seats",
        "net_transfer_record",
        "last_season",
    ]
    out = clubs[keep].copy()
    out = out.rename(
        columns={
            "name": "club_name",
            "domestic_competition_id": "league_id",
            "total_market_value": "squad_market_value_eur",
        }
    )
    out["squad_market_value_eur"] = pd.to_numeric(
        out["squad_market_value_eur"], errors="coerce"
    )
    out["net_transfer_record_eur"] = out["net_transfer_record"].map(_parse_money)
    out["stadium_seats"] = pd.to_numeric(out["stadium_seats"], errors="coerce")
    out["annual_revenue_eur"] = np.nan  # filled from external club finances if present
    out["wage_bill_eur"] = np.nan
    out["source"] = "transfermarkt_clubs"
    out["as_of_date"] = pd.Timestamp.today().normalize()

    ext = EXTERNAL_DIR / "club_finances.csv"
    if ext.exists():
        extra = pd.read_csv(ext)
        if "club_id" in extra.columns:
            out = out.merge(extra, on="club_id", how="left", suffixes=("", "_ext"))
            for col in ("annual_revenue_eur", "wage_bill_eur"):
                ext_col = f"{col}_ext"
                if ext_col in out.columns:
                    out[col] = out[col].fillna(out[ext_col])
                    out = out.drop(columns=[ext_col])

    return out


def build_player_injuries() -> pd.DataFrame:
    """Injury history — requires external TM scrape file if present."""
    path = EXTERNAL_DIR / "player_injuries.csv"
    cols = [
        "player_id",
        "injury_type",
        "from_date",
        "to_date",
        "days_out",
        "games_missed",
        "source",
        "as_of_date",
    ]
    if not path.exists():
        return pd.DataFrame(columns=cols)
    df = pd.read_csv(path)
    for c in cols:
        if c not in df.columns:
            df[c] = np.nan
    df["from_date"] = pd.to_datetime(df["from_date"], errors="coerce")
    df["to_date"] = pd.to_datetime(df["to_date"], errors="coerce")
    df["days_out"] = pd.to_numeric(df["days_out"], errors="coerce")
    if df["days_out"].isna().any() and df["from_date"].notna().any():
        missing = df["days_out"].isna() & df["from_date"].notna() & df["to_date"].notna()
        df.loc[missing, "days_out"] = (
            df.loc[missing, "to_date"] - df.loc[missing, "from_date"]
        ).dt.days
    df["source"] = df["source"].fillna("external_injuries")
    df["as_of_date"] = pd.Timestamp.today().normalize()
    return df[cols]


def build_player_wages(players: pd.DataFrame) -> pd.DataFrame:
    """Join Capology CSV and/or EA FC wages onto Transfermarkt player_id."""
    cols = [
        "player_id",
        "season",
        "annual_gross_eur",
        "weekly_gross_eur",
        "club_name_source",
        "league_name_source",
        "match_method",
        "source",
        "as_of_date",
    ]
    frames: list[pd.DataFrame] = []

    path = EXTERNAL_DIR / "player_wages.csv"
    if path.exists():
        wages = pd.read_csv(path)
        if "player_name" in wages.columns and len(wages) > 0:
            wages["name_norm"] = wages["player_name"].map(normalize_text)
            wages["club_norm"] = wages.get(
                "club_name", pd.Series([""] * len(wages))
            ).map(normalize_text)
            plist = players[["player_id", "name", "current_club_name"]].copy()
            plist["name_norm"] = plist["name"].map(normalize_text)
            plist["club_norm"] = plist["current_club_name"].map(normalize_text)

            exact = wages.merge(plist, on=["name_norm", "club_norm"], how="inner")
            exact["match_method"] = "name_club"
            remaining = wages.merge(
                exact[["name_norm", "club_norm"]].drop_duplicates().assign(_hit=1),
                on=["name_norm", "club_norm"],
                how="left",
            )
            remaining = remaining[remaining["_hit"].isna()].drop(
                columns=["_hit"], errors="ignore"
            )
            name_counts = plist.groupby("name_norm")["player_id"].nunique()
            unique_names = set(name_counts[name_counts == 1].index)
            rem = remaining[remaining["name_norm"].isin(unique_names)]
            soft = rem.merge(
                plist[["player_id", "name_norm"]].drop_duplicates("name_norm"),
                on="name_norm",
                how="inner",
            )
            soft["match_method"] = "name_unique"
            out = pd.concat([exact, soft], ignore_index=True)
            if not out.empty:
                out["annual_gross_eur"] = pd.to_numeric(
                    out.get("annual_gross_eur"), errors="coerce"
                )
                out["weekly_gross_eur"] = pd.to_numeric(
                    out.get("weekly_gross_eur"), errors="coerce"
                )
                out["weekly_gross_eur"] = out["weekly_gross_eur"].fillna(
                    out["annual_gross_eur"] / 52.0
                )
                out["annual_gross_eur"] = out["annual_gross_eur"].fillna(
                    out["weekly_gross_eur"] * 52.0
                )
                out["season"] = pd.to_numeric(out.get("season"), errors="coerce")
                out["club_name_source"] = out.get("club_name")
                out["league_name_source"] = out.get("league_name")
                out["source"] = out.get(
                    "source", pd.Series(["capology"] * len(out))
                ).fillna("capology")
                out["as_of_date"] = pd.Timestamp.today().normalize()
                frames.append(out[cols])

    # EA FC weekly wages (FIFA in-game; useful proxy when Capology is empty).
    ea = _load_ea_fc_players()
    if not ea.empty:
        matched = _match_ea_to_players(players, ea)
        if not matched.empty and "wage" in matched.columns:
            ea_w = matched.dropna(subset=["wage"]).copy()
            ea_w["weekly_gross_eur"] = ea_w["wage"]
            ea_w["annual_gross_eur"] = ea_w["wage"] * 52.0
            ea_w["season"] = 2024
            ea_w["club_name_source"] = ea_w.get("club_name")
            ea_w["league_name_source"] = None
            ea_w["source"] = "ea_fc25_sofifa"
            ea_w["as_of_date"] = pd.Timestamp.today().normalize()
            # Prefer Capology if already present for same player.
            if frames:
                taken = set(frames[0]["player_id"].tolist())
                ea_w = ea_w[~ea_w["player_id"].isin(taken)]
            frames.append(ea_w[cols])

    if not frames:
        return pd.DataFrame(columns=cols)
    out = pd.concat(frames, ignore_index=True)
    out = out.drop_duplicates(subset=["player_id", "season"], keep="first")
    return out[cols]


def build_player_xg(players: pd.DataFrame) -> pd.DataFrame:
    cols = [
        "player_id",
        "season",
        "xg",
        "xa",
        "npxg",
        "shots",
        "xg_per90",
        "xa_per90",
        "minutes",
        "match_method",
        "source",
        "as_of_date",
    ]
    path = EXTERNAL_DIR / "player_xg.csv"
    if not path.exists():
        return pd.DataFrame(columns=cols)

    xg = pd.read_csv(path)
    if "player_name" not in xg.columns or xg.empty:
        return pd.DataFrame(columns=cols)

    def _xg_norm(val: object) -> str:
        return normalize_text(str(val or "").replace("-", " "))

    xg["name_norm"] = xg["player_name"].map(_xg_norm)
    if "club_name" in xg.columns:
        xg["club_norm"] = xg["club_name"].map(_xg_norm)
    else:
        xg["club_norm"] = ""

    plist = players[["player_id", "name"]].copy()
    if "current_club_name" in players.columns:
        plist["current_club_name"] = players["current_club_name"]
    else:
        plist["current_club_name"] = None
    plist["name_norm"] = plist["name"].map(_xg_norm)
    plist["club_norm"] = plist["current_club_name"].map(_xg_norm)

    name_counts = plist.groupby("name_norm")["player_id"].nunique()
    unique = set(name_counts[name_counts == 1].index)

    # Unique-name matches
    soft = xg[xg["name_norm"].isin(unique)].merge(
        plist[["player_id", "name_norm"]].drop_duplicates("name_norm"),
        on="name_norm",
        how="inner",
    )
    soft["match_method"] = "name_unique"

    # Ambiguous names: require club
    amb = xg[~xg["name_norm"].isin(unique)].merge(
        plist,
        on=["name_norm", "club_norm"],
        how="inner",
        suffixes=("", "_tm"),
    )
    amb["match_method"] = "name_club"

    claimed = set(soft["player_id"].tolist()) | set(amb["player_id"].tolist())
    used_xg_names = set(soft["name_norm"].tolist()) | set(amb["name_norm"].tolist())

    # Prefix / containment for unique TM names (Mbappé ↔ Mbappe Lottin).
    unmatched = plist[
        plist["name_norm"].isin(unique) & ~plist["player_id"].isin(claimed)
    ]
    xg_left = xg[~xg["name_norm"].isin(used_xg_names)].copy()
    # Index understat names by first token for speed.
    first_tok_index: dict[str, list[int]] = {}
    for idx, name in xg_left["name_norm"].items():
        toks = str(name).split()
        if toks:
            first_tok_index.setdefault(toks[0], []).append(idx)

    subset_rows = []
    for row in unmatched.itertuples(index=False):
        tm = str(row.name_norm)
        tm_toks = tm.split()
        if len(tm_toks) < 2:
            continue
        candidates = first_tok_index.get(tm_toks[0], [])
        hit_names: set[str] = set()
        for eidx in candidates:
            ename = str(xg_left.at[eidx, "name_norm"])
            if ename == tm or ename.startswith(tm + " ") or tm.startswith(ename + " "):
                hit_names.add(ename)
        if len(hit_names) != 1:
            continue
        ename = next(iter(hit_names))
        for _, erow in xg_left[xg_left["name_norm"] == ename].iterrows():
            subset_rows.append(
                {
                    **erow.to_dict(),
                    "player_id": int(row.player_id),
                    "match_method": "name_prefix",
                }
            )
        claimed.add(int(row.player_id))

    parts = [
        p
        for p in (
            soft,
            amb,
            pd.DataFrame(subset_rows) if subset_rows else pd.DataFrame(),
        )
        if not p.empty
    ]
    if not parts:
        return pd.DataFrame(columns=cols)
    out = pd.concat(parts, ignore_index=True, sort=False)

    for c in ["xg", "xa", "npxg", "shots", "xg_per90", "xa_per90", "minutes", "season"]:
        if c in out.columns:
            out[c] = pd.to_numeric(out[c], errors="coerce")
        else:
            out[c] = np.nan
    missing_rate = out["xg_per90"].isna() & out["minutes"].notna() & (out["minutes"] > 0)
    out.loc[missing_rate, "xg_per90"] = (
        out.loc[missing_rate, "xg"] * 90.0 / out.loc[missing_rate, "minutes"]
    )
    out.loc[missing_rate, "xa_per90"] = (
        out.loc[missing_rate, "xa"] * 90.0 / out.loc[missing_rate, "minutes"]
    )
    out["source"] = out.get("source", pd.Series(["understat"] * len(out))).fillna(
        "understat"
    )
    out["as_of_date"] = pd.Timestamp.today().normalize()
    out = out.sort_values("minutes", ascending=False)
    out = out.drop_duplicates(subset=["player_id", "season"], keep="first")
    return out[cols]


def build_rumors() -> pd.DataFrame:
    """Ingest BBC football RSS headlines; soft-link players by name mention."""
    cols = [
        "rumor_id",
        "title",
        "url",
        "published_at",
        "summary",
        "player_id",
        "player_name",
        "heat",
        "source",
        "as_of_date",
    ]
    try:
        req = Request(
            BBC_FOOTBALL_RSS,
            headers={"User-Agent": "Mozilla/5.0 TransferValueSimulator/1.0"},
        )
        with urlopen(req, timeout=30) as resp:
            xml_bytes = resp.read()
    except (URLError, TimeoutError, OSError) as exc:
        print(f"  rumors: RSS unavailable ({exc}); writing empty table")
        return pd.DataFrame(columns=cols)

    root = ET.fromstring(xml_bytes)
    items = []
    for item in root.findall(".//item"):
        title = (item.findtext("title") or "").strip()
        link = (item.findtext("link") or "").strip()
        pub = item.findtext("pubDate")
        desc = (item.findtext("description") or "").strip()
        desc = re.sub(r"<[^>]+>", "", desc)
        items.append(
            {
                "title": title,
                "url": link,
                "published_at": pd.to_datetime(pub, errors="coerce", utc=True),
                "summary": desc[:500],
            }
        )
    if not items:
        return pd.DataFrame(columns=cols)

    rum = pd.DataFrame(items)
    rum["rumor_id"] = rum["url"].fillna(rum["title"]).map(
        lambda u: abs(hash(str(u))) % (10**12)
    )
    rum["heat"] = 1.0
    rum["source"] = "bbc_football_rss"
    rum["as_of_date"] = pd.Timestamp.today().normalize()
    rum["player_id"] = pd.NA
    rum["player_name"] = None

    # Soft link: if a current high-value player's full name appears in the title.
    players = _read_csv(
        "players", usecols=["player_id", "name", "market_value_in_eur", "last_season"]
    )
    players = players[players["last_season"].fillna(0) >= 2023]
    players = players.sort_values("market_value_in_eur", ascending=False).head(800)
    players["name_norm"] = players["name"].map(normalize_text)
    title_norm = rum["title"].map(normalize_text)

    linked_pid = []
    linked_name = []
    for t in title_norm:
        hit_id = None
        hit_name = None
        for row in players.itertuples(index=False):
            if row.name_norm and row.name_norm in t:
                hit_id = int(row.player_id)
                hit_name = row.name
                break
        linked_pid.append(hit_id)
        linked_name.append(hit_name)
    rum["player_id"] = linked_pid
    rum["player_name"] = linked_name
    return rum[cols]


def _latest_per_player(df: pd.DataFrame, season_col: str = "season") -> pd.DataFrame:
    if df.empty or season_col not in df.columns:
        return df
    return (
        df.sort_values(season_col, ascending=False)
        .groupby("player_id", as_index=False)
        .head(1)
        .reset_index(drop=True)
    )


def _latest_minutes_per_player(df: pd.DataFrame) -> pd.DataFrame:
    """Latest season per player, preferring the club stint with the most minutes.

    Avoids showing a 2-app cup/NT cameo when the same season has a full club season.
    """
    if df.empty or "season" not in df.columns:
        return df
    sort_cols = ["season", "minutes"] if "minutes" in df.columns else ["season"]
    ascending = [False, False] if "minutes" in df.columns else [False]
    return (
        df.sort_values(sort_cols, ascending=ascending)
        .groupby("player_id", as_index=False)
        .head(1)
        .reset_index(drop=True)
    )


def main() -> None:
    PREP_DIR.mkdir(parents=True, exist_ok=True)
    EXTERNAL_DIR.mkdir(parents=True, exist_ok=True)

    print("Building player minutes / share...")
    minutes = build_player_minutes()
    minutes_latest = _latest_minutes_per_player(minutes)

    print("Building contracts / agents...")
    contracts = build_player_contracts_ext()

    print("Building club finances...")
    club_finances = build_club_finances()

    print("Building injuries (external if present)...")
    injuries = build_player_injuries()

    players_slim = _read_csv(
        "players", usecols=["player_id", "name", "current_club_name"]
    )
    print("Building wages (external Capology CSV if present)...")
    wages = build_player_wages(players_slim)
    wages_latest = _latest_per_player(wages)

    print("Building xG (external Understat CSV if present)...")
    xg = build_player_xg(players_slim)
    xg_latest = _latest_per_player(xg)

    print("Building rumors from BBC RSS...")
    rumors = build_rumors()

    print("Writing enrichment parquet artefacts...")
    minutes.to_parquet(PREP_DIR / "player_minutes.parquet", index=False)
    minutes_latest.to_parquet(PREP_DIR / "player_minutes_latest.parquet", index=False)
    contracts.to_parquet(PREP_DIR / "player_contracts_ext.parquet", index=False)
    club_finances.to_parquet(PREP_DIR / "club_finances.parquet", index=False)
    injuries.to_parquet(PREP_DIR / "player_injuries.parquet", index=False)
    wages.to_parquet(PREP_DIR / "player_wages.parquet", index=False)
    wages_latest.to_parquet(PREP_DIR / "player_wages_latest.parquet", index=False)
    xg.to_parquet(PREP_DIR / "player_xg.parquet", index=False)
    xg_latest.to_parquet(PREP_DIR / "player_xg_latest.parquet", index=False)
    rumors.to_parquet(PREP_DIR / "rumors.parquet", index=False)

    meta_path = PREP_DIR / "meta.json"
    meta = {}
    if meta_path.exists():
        with open(meta_path, encoding="utf-8") as fh:
            meta = json.load(fh)
    counts = meta.setdefault("counts", {})
    counts.update(
        {
            "player_minutes": int(len(minutes)),
            "player_minutes_latest": int(len(minutes_latest)),
            "player_contracts_ext": int(len(contracts)),
            "club_finances": int(len(club_finances)),
            "player_injuries": int(len(injuries)),
            "player_wages": int(len(wages)),
            "player_wages_latest": int(len(wages_latest)),
            "player_xg": int(len(xg)),
            "player_xg_latest": int(len(xg_latest)),
            "rumors": int(len(rumors)),
        }
    )
    meta["enrichment"] = {
        "agent_fee_rate_estimate": AGENT_FEE_RATE,
        "external_dir": str(EXTERNAL_DIR),
        "notes": {
            "wages": "Populate data/raw/external/player_wages.csv via download_external_enrichment.py",
            "xg": "Populate data/raw/external/player_xg.csv via download_external_enrichment.py",
            "injuries": "Populate data/raw/external/player_injuries.csv (TM scrape)",
            "release_clauses": "Optional data/raw/external/release_clauses.csv",
        },
    }
    with open(meta_path, "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2, default=str)

    print("Done. Enrichment counts:")
    print(json.dumps(counts, indent=2))


if __name__ == "__main__":
    main()
