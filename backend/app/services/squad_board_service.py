"""Assembles a club squad investment view: roster + club-level stats."""
from __future__ import annotations

import pandas as pd

from app.core.utils import clean_float, compute_age, contract_years_remaining
from app.data.loader import DataStore
from app.repositories.club_repository import ClubRepository
from app.repositories.player_repository import PlayerRepository
from app.schemas.squad_board import (
    ClubInvestmentStats,
    SquadInvestmentBoard,
    SquadInvestmentPlayer,
    SquadPositionBreakdown,
)

METHOD_NOTES = [
    "Squad value is the sum of Transfermarkt market values for current squad members.",
    "Wage bill is partial — only players with known annual wages are included.",
    "Minutes share and xG come from the latest enrichment season when available.",
]


class SquadBoardService:
    def __init__(
        self,
        store: DataStore,
        clubs: ClubRepository,
        players: PlayerRepository,
    ) -> None:
        self._store = store
        self._clubs = clubs
        self._players = players

    def board(self, club_id: int, limit: int = 60) -> SquadInvestmentBoard | None:
        club = self._clubs.get(club_id)
        if club is None:
            return None

        squad = self._players.for_club(club_id, limit=limit)
        season = None
        if not squad.empty and "last_season" in squad.columns:
            season_num = pd.to_numeric(squad["last_season"], errors="coerce").max()
            if pd.notna(season_num):
                season = int(season_num)

        enriched = self._enrich_squad(squad)
        players = [self._to_player(r) for _, r in enriched.iterrows()]

        values = [
            clean_float(r.get("market_value_in_eur"))
            for _, r in enriched.iterrows()
            if clean_float(r.get("market_value_in_eur")) is not None
        ]
        ages = [
            compute_age(r.get("date_of_birth"))
            for _, r in enriched.iterrows()
            if compute_age(r.get("date_of_birth")) is not None
        ]
        wages = [
            clean_float(r.get("annual_gross_eur"))
            for _, r in enriched.iterrows()
            if clean_float(r.get("annual_gross_eur")) is not None
        ]

        total_value = sum(values) if values else None
        avg_value = (total_value / len(values)) if values else None
        avg_age = (sum(ages) / len(ages)) if ages else None
        wage_bill = sum(wages) if wages else None

        positions = self._position_breakdown(enriched)
        finances = self._club_finances(club_id)

        stats = ClubInvestmentStats(
            club_id=club_id,
            club_name=str(club["club_name"]),
            league_name=_opt_str(club.get("league_name")),
            league_tier=_opt_int(club.get("tier")),
            season=season,
            squad_size=len(players),
            total_market_value_eur=total_value,
            average_player_value_eur=avg_value,
            average_age=round(avg_age, 1) if avg_age is not None else None,
            net_transfer_record_eur=clean_float(
                finances.get("net_transfer_record_eur") if finances is not None else None
            ),
            net_transfer_record=_opt_str(
                finances.get("net_transfer_record") if finances is not None else None
            ),
            stadium_name=_opt_str(
                finances.get("stadium_name") if finances is not None else None
            ),
            stadium_seats=_opt_int(
                finances.get("stadium_seats") if finances is not None else None
            ),
            foreigners_percentage=clean_float(
                finances.get("foreigners_percentage") if finances is not None else None
            ),
            estimated_wage_bill_eur=wage_bill,
            wage_coverage=len(wages),
            positions=positions,
        )
        return SquadInvestmentBoard(
            club=stats, players=players, method_notes=METHOD_NOTES
        )

    def _club_finances(self, club_id: int) -> pd.Series | None:
        fin = self._store.club_finances
        if fin.empty or "club_id" not in fin.columns:
            return None
        row = fin[fin["club_id"] == club_id]
        if row.empty:
            return None
        return row.iloc[0]

    def _enrich_squad(self, squad: pd.DataFrame) -> pd.DataFrame:
        if squad.empty:
            return squad
        out = squad.copy()
        ids = out["player_id"]

        minutes = self._store.player_minutes_latest
        if not minutes.empty and "player_id" in minutes.columns:
            out = out.merge(
                minutes[["player_id", "minutes_share"]],
                on="player_id",
                how="left",
            )
        else:
            out["minutes_share"] = pd.NA

        wages = self._store.player_wages_latest
        if not wages.empty and "player_id" in wages.columns:
            out = out.merge(
                wages[["player_id", "annual_gross_eur"]],
                on="player_id",
                how="left",
            )
        else:
            out["annual_gross_eur"] = pd.NA

        xg = self._store.player_xg_latest
        if not xg.empty and "player_id" in xg.columns:
            keep = [c for c in ["player_id", "xg_per90", "xa_per90"] if c in xg.columns]
            out = out.merge(xg[keep], on="player_id", how="left")
        else:
            out["xg_per90"] = pd.NA
            out["xa_per90"] = pd.NA

        stats = self._store.player_stats
        if not stats.empty and "player_id" in stats.columns:
            keep = [
                c
                for c in [
                    "player_id",
                    "goals_per90",
                    "assists_per90",
                    "goal_contributions_per90_pct",
                ]
                if c in stats.columns
            ]
            out = out.merge(stats[keep], on="player_id", how="left")
        else:
            out["goals_per90"] = pd.NA
            out["assists_per90"] = pd.NA
            out["goal_contributions_per90_pct"] = pd.NA

        # Keep original value ranking.
        out = out.sort_values(
            "market_value_in_eur", ascending=False, na_position="last"
        )
        return out

    def _position_breakdown(self, squad: pd.DataFrame) -> list[SquadPositionBreakdown]:
        if squad.empty:
            return []
        df = squad.copy()
        df["position"] = df["position"].fillna("Unknown")
        df["market_value_in_eur"] = pd.to_numeric(
            df["market_value_in_eur"], errors="coerce"
        )
        rows = []
        for pos, g in df.groupby("position", dropna=False):
            total = g["market_value_in_eur"].sum(min_count=1)
            rows.append(
                SquadPositionBreakdown(
                    position=str(pos),
                    count=int(len(g)),
                    total_value_eur=float(total) if pd.notna(total) else None,
                )
            )
        return sorted(rows, key=lambda r: r.total_value_eur or 0, reverse=True)

    def _to_player(self, r: pd.Series) -> SquadInvestmentPlayer:
        value = clean_float(r.get("market_value_in_eur"))
        peak = clean_float(r.get("highest_market_value_in_eur"))
        discount = None
        if value is not None and peak is not None and peak > 0:
            discount = max(0.0, (1.0 - value / peak) * 100.0)

        return SquadInvestmentPlayer(
            player_id=int(r["player_id"]),
            name=str(r["name"]),
            position=_opt_str(r.get("position")),
            sub_position=_opt_str(r.get("sub_position")),
            age=compute_age(r.get("date_of_birth")),
            image_url=_opt_str(r.get("image_url")),
            market_value_eur=value,
            highest_market_value_eur=peak,
            discount_to_peak_pct=discount,
            contract_years_remaining=contract_years_remaining(
                r.get("contract_expiration_date")
            ),
            annual_wage_eur=clean_float(r.get("annual_gross_eur")),
            minutes_share=clean_float(r.get("minutes_share")),
            xg_per90=clean_float(r.get("xg_per90")),
            xa_per90=clean_float(r.get("xa_per90")),
            goals_per90=clean_float(r.get("goals_per90")),
            assists_per90=clean_float(r.get("assists_per90")),
            goal_contributions_per90_pct=clean_float(
                r.get("goal_contributions_per90_pct")
            ),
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
