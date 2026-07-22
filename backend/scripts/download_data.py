"""Download the raw Transfermarkt CSVs used by the ETL.

The data originates from the Kaggle dataset `davidcariboo/player-scores`
(github.com/dcaribou/transfermarkt-datasets), which publishes the same prepared
tables to a public mirror. We pull from the mirror so the pipeline is fully
reproducible without Kaggle credentials.

Run from the backend/ directory:  python scripts/download_data.py
Then build the prepared artefacts:  python scripts/build_transitions.py
"""
from __future__ import annotations

import gzip
import shutil
import urllib.request
from pathlib import Path

BASE_URL = "https://pub-e682421888d945d684bcae8890b0ec20.r2.dev/data/"
RAW_DIR = Path("data/raw")
FILES = [
    "competitions",
    "clubs",
    "players",
    "player_valuations",
    "transfers",
    "appearances",
    "game_lineups",  # starts / bench for minutes-share enrichment
]


def download(name: str) -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    url = f"{BASE_URL}{name}.csv.gz"
    dest = RAW_DIR / f"{name}.csv.gz"
    print(f"  downloading {name} ...")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req) as resp, open(dest, "wb") as out:
        shutil.copyfileobj(resp, out)
    # Validate the gzip is readable so a truncated download fails loudly here.
    with gzip.open(dest, "rt", encoding="utf-8") as fh:
        fh.readline()


def main() -> None:
    print(f"Downloading {len(FILES)} tables to {RAW_DIR}/ ...")
    for name in FILES:
        download(name)
    print("Done. Next: python scripts/build_transitions.py")


if __name__ == "__main__":
    main()
