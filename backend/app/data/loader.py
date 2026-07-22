"""Loads the prepared parquet artefacts into memory once and hands them out.

This is the single place that touches the filesystem. Repositories depend on the
``DataStore`` rather than reading files directly, and endpoints never see a
DataFrame -- keeping data access abstracted behind the repository/service layers
as required by the brief.
"""
from __future__ import annotations

import json
import unicodedata
from functools import lru_cache
from pathlib import Path

import pandas as pd

from app.core.config import settings


def normalize_text(text: str) -> str:
    """Lowercase and strip accents so "Alvaro" matches "Alvaro"/"Alvaro"."""
    if not isinstance(text, str):
        return ""
    decomposed = unicodedata.normalize("NFKD", text)
    stripped = "".join(c for c in decomposed if not unicodedata.combining(c))
    return stripped.casefold().strip()


class DataStore:
    """In-memory holder for every prepared table."""

    def __init__(self, data_dir: Path) -> None:
        self._data_dir = data_dir
        self.players: pd.DataFrame = self._read("players")
        # Precompute a normalized, accent-free name for fast search matching.
        self.players["name_norm"] = self.players["name"].map(normalize_text)
        self.valuations: pd.DataFrame = self._read("valuations")
        self.clubs: pd.DataFrame = self._read("clubs")
        self.leagues: pd.DataFrame = self._read("leagues")
        self.transitions: pd.DataFrame = self._read("transitions")
        self.player_stats: pd.DataFrame = self._read("player_stats")
        self.player_transfers: pd.DataFrame = self._read("player_transfers")
        self.player_club_stints: pd.DataFrame = self._read("player_club_stints")
        # Enrichment tables (from build_enrichment.py). Optional so older
        # checkouts without those artefacts still boot.
        self.player_minutes_latest: pd.DataFrame = self._read_optional(
            "player_minutes_latest"
        )
        self.player_contracts_ext: pd.DataFrame = self._read_optional(
            "player_contracts_ext"
        )
        self.club_finances: pd.DataFrame = self._read_optional("club_finances")
        self.player_injuries: pd.DataFrame = self._read_optional("player_injuries")
        self.player_wages_latest: pd.DataFrame = self._read_optional(
            "player_wages_latest"
        )
        self.player_xg_latest: pd.DataFrame = self._read_optional("player_xg_latest")
        self.rumors: pd.DataFrame = self._read_optional("rumors")
        self.meta: dict = self._read_meta()

    def _read(self, name: str) -> pd.DataFrame:
        path = self._data_dir / f"{name}.parquet"
        if not path.exists():
            raise FileNotFoundError(
                f"Prepared artefact '{path}' is missing. Run "
                "`python scripts/build_transitions.py` (see README) first."
            )
        return pd.read_parquet(path)

    def _read_optional(self, name: str) -> pd.DataFrame:
        path = self._data_dir / f"{name}.parquet"
        if not path.exists():
            return pd.DataFrame()
        return pd.read_parquet(path)

    def _read_meta(self) -> dict:
        path = self._data_dir / "meta.json"
        if not path.exists():
            return {}
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)


@lru_cache(maxsize=1)
def get_data_store() -> DataStore:
    """Cached singleton so the parquet files are read only once per process."""
    return DataStore(settings.data_dir)
