"""Quick schema inspection for the raw Transfermarkt CSVs.

Prints the header and one sample row per table so we can design the ETL and
Pydantic models against the real columns. Run:  python scripts/inspect_schema.py
"""
from __future__ import annotations

import csv
import gzip
import glob
import os


def main() -> None:
    for path in sorted(glob.glob("data/raw/*.csv.gz")):
        name = os.path.basename(path)
        with gzip.open(path, "rt", encoding="utf-8", newline="") as fh:
            reader = csv.reader(fh)
            header = next(reader, [])
            sample = next(reader, [])
        print(f"=== {name} ({len(header)} cols) ===")
        for col, val in zip(header, sample):
            preview = (val[:60] + "...") if len(val) > 60 else val
            print(f"  {col:35s} = {preview}")
        print()


if __name__ == "__main__":
    main()
