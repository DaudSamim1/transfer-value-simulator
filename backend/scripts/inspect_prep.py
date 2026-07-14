"""Sanity-check the prepared transitions artefact."""
from __future__ import annotations

import pandas as pd

pd.set_option("display.width", 160)
pd.set_option("display.max_columns", 30)

t = pd.read_parquet("data/prep/transitions.parquet")
print("rows:", len(t))
print("\ndelta_pct describe:\n", t["delta_pct"].describe())
print("\ndelta_pct_adjusted describe:\n", t["delta_pct_adjusted"].describe())
print("\nby position:\n", t["position"].value_counts())
print("\ntier_change distribution:\n", t["tier_change"].value_counts().sort_index())
print("\ndays_after describe:\n", t["days_after"].describe())
print("\nfraction of moves where value went DOWN:",
      round((t["delta_pct"] < 0).mean(), 3))
print("\nsample step-up moves (PL-bound etc.):")
sample = t[(t["tier_change"] > 0) & (t["value_before"] > 5_000_000)].head(8)
print(sample[["player_name", "from_league_name", "to_league_name", "age_at_transfer",
              "value_before", "value_after", "delta_pct"]].to_string(index=False))
