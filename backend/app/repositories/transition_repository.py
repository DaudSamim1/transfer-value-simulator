"""Data access for the prepared transitions (the comparable-move pool)."""
from __future__ import annotations

import pandas as pd

from app.data.loader import DataStore


class TransitionRepository:
    def __init__(self, store: DataStore) -> None:
        self._transitions = store.transitions

    def all(self) -> pd.DataFrame:
        return self._transitions
