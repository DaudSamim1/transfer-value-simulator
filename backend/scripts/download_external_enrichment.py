"""Download optional enrichment sources into data/raw/external/.

- EA FC / SoFIFA dump → release clauses + wages
- Understat AJAX API → player xG / xA CSVs

Then run: python scripts/build_enrichment.py
"""
from __future__ import annotations

import time
import urllib.request
from pathlib import Path

import httpx
import pandas as pd

EXTERNAL_DIR = Path("data/raw/external")
# Public EA FC 25 scrape (SoFIFA-derived) with release_clause + wage fields.
EA_FC_URL = (
    "https://raw.githubusercontent.com/datasosa/FC25_Player_Analysis/"
    "main/player_data_cleaned.csv"
)
EA_FC_DEST = EXTERNAL_DIR / "ea_fc25_players.csv"

UNDERSTAT_LEAGUES = [
    "EPL",
    "La_liga",
    "Bundesliga",
    "Serie_A",
    "Ligue_1",
]
# Understat season label = starting year (2024 = 2024/25).
UNDERSTAT_SEASONS = [2023, 2024, 2025]
XG_DEST = EXTERNAL_DIR / "player_xg.csv"


def write_templates() -> None:
    EXTERNAL_DIR.mkdir(parents=True, exist_ok=True)

    wages = EXTERNAL_DIR / "player_wages.csv"
    if not wages.exists():
        pd.DataFrame(
            columns=[
                "player_name",
                "club_name",
                "annual_gross_eur",
                "weekly_gross_eur",
                "league_name",
                "season",
                "source",
            ]
        ).to_csv(wages, index=False)
        print(f"Wrote template {wages}")

    injuries = EXTERNAL_DIR / "player_injuries.csv"
    if not injuries.exists():
        pd.DataFrame(
            columns=[
                "player_id",
                "injury_type",
                "from_date",
                "to_date",
                "days_out",
                "games_missed",
                "source",
            ]
        ).to_csv(injuries, index=False)
        print(f"Wrote template {injuries}")

    clauses = EXTERNAL_DIR / "release_clauses.csv"
    if not clauses.exists():
        pd.DataFrame(
            columns=["player_id", "release_clause_eur", "release_clause_source"]
        ).to_csv(clauses, index=False)
        print(f"Wrote template {clauses}")


def download_ea_fc_players(force: bool = False) -> Path | None:
    """Fetch SoFIFA/EA FC player dump used for release clauses and wages."""
    EXTERNAL_DIR.mkdir(parents=True, exist_ok=True)
    if EA_FC_DEST.exists() and not force and EA_FC_DEST.stat().st_size > 1_000_000:
        print(f"Using existing {EA_FC_DEST} ({EA_FC_DEST.stat().st_size / 1e6:.1f} MB)")
        return EA_FC_DEST

    print(f"Downloading EA FC players from {EA_FC_URL} ...")
    req = urllib.request.Request(EA_FC_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=180) as resp, open(EA_FC_DEST, "wb") as out:
        out.write(resp.read())
    print(f"Saved {EA_FC_DEST} ({EA_FC_DEST.stat().st_size / 1e6:.1f} MB)")
    return EA_FC_DEST


def _understat_league_players(
    client: httpx.Client, league: str, season: int
) -> list[dict]:
    """Pull player season stats via Understat's AJAX endpoint."""
    page = f"https://understat.com/league/{league}/{season}"
    api = f"https://understat.com/getLeagueData/{league}/{season}"
    client.get(page)  # cookies
    resp = client.get(api, headers={"X-Requested-With": "XMLHttpRequest"})
    resp.raise_for_status()
    data = resp.json()
    players = data.get("players") or []
    rows = []
    for p in players:
        minutes = float(p.get("time") or 0)
        xg = float(p.get("xG") or 0)
        xa = float(p.get("xA") or 0)
        npxg = float(p.get("npxG") or 0)
        shots = float(p.get("shots") or 0)
        rows.append(
            {
                "player_name": p.get("player_name"),
                "club_name": p.get("team_title"),
                "league_name": league,
                "season": season,
                "xg": xg,
                "xa": xa,
                "npxg": npxg,
                "shots": shots,
                "minutes": minutes,
                "xg_per90": (xg * 90.0 / minutes) if minutes > 0 else None,
                "xa_per90": (xa * 90.0 / minutes) if minutes > 0 else None,
                "games": p.get("games"),
                "source": "understat",
            }
        )
    return rows


def download_understat_xg(
    force: bool = False,
    leagues: list[str] | None = None,
    seasons: list[int] | None = None,
) -> Path:
    """Download Understat xG/xA for top leagues → data/raw/external/player_xg.csv."""
    EXTERNAL_DIR.mkdir(parents=True, exist_ok=True)
    leagues = leagues or UNDERSTAT_LEAGUES
    seasons = seasons or UNDERSTAT_SEASONS

    if (
        XG_DEST.exists()
        and not force
        and XG_DEST.stat().st_size > 10_000
    ):
        existing = pd.read_csv(XG_DEST)
        if len(existing) > 100 and "xg" in existing.columns:
            print(f"Using existing {XG_DEST} ({len(existing)} rows)")
            return XG_DEST

    print(
        f"Downloading Understat xG for {len(leagues)} leagues × "
        f"{len(seasons)} seasons ..."
    )
    rows: list[dict] = []
    headers = {"User-Agent": "Mozilla/5.0 TransferValueSimulator/1.0"}
    with httpx.Client(timeout=45.0, headers=headers, follow_redirects=True) as client:
        for league in leagues:
            for season in seasons:
                try:
                    batch = _understat_league_players(client, league, season)
                    print(f"  {league} {season}: {len(batch)} players")
                    rows.extend(batch)
                except Exception as exc:  # noqa: BLE001 — keep other leagues going
                    print(f"  {league} {season}: FAILED ({exc})")
                time.sleep(0.4)

    if not rows:
        # Keep an empty template so build_enrichment still runs.
        pd.DataFrame(
            columns=[
                "player_name",
                "season",
                "xg",
                "xa",
                "npxg",
                "shots",
                "minutes",
                "xg_per90",
                "xa_per90",
                "source",
            ]
        ).to_csv(XG_DEST, index=False)
        print(f"No Understat rows; wrote empty template {XG_DEST}")
        return XG_DEST

    out = pd.DataFrame(rows)
    # One row per player/season/league; if a player moved mid-season Understat
    # may list them once — keep as-is.
    out.to_csv(XG_DEST, index=False)
    print(f"Saved {XG_DEST} ({len(out)} rows)")
    return XG_DEST


def main() -> None:
    write_templates()
    download_ea_fc_players()
    download_understat_xg(force=True)
    print("Next: python scripts/build_enrichment.py")


if __name__ == "__main__":
    main()
