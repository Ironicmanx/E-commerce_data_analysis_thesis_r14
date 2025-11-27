"""Filter a CSV to only rows where the Country uses the euro and write a new CSV.

Usage:
    python tools/filter_to_euro.py data/Europe\ Sales\ Records.csv

If no input path provided, defaults to `data/Europe Sales Records.csv`.
The output file will be written to the same directory with suffix `.eur.csv`.
"""
from pathlib import Path
import sys
import pandas as pd

DEFAULT = Path("data/Europe Sales Records.csv")

EURO_COUNTRIES = {
    "Austria", "Belgium", "Cyprus", "Estonia", "Finland", "France", "Germany",
    "Greece", "Ireland", "Italy", "Latvia", "Lithuania", "Luxembourg", "Malta",
    "Netherlands", "Portugal", "Slovakia", "Slovenia", "Spain",
    "Andorra", "Monaco", "San Marino", "Vatican City"
}


def main():
    p = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT
    if not p.exists():
        print("Input file not found:", p)
        return
    df = pd.read_csv(p, low_memory=False)
    # try to find a Country column (case-insensitive)
    country_col = None
    for c in df.columns:
        if c.strip().lower() == "country":
            country_col = c
            break
    if country_col is None:
        # try common alternatives
        for alt in ("Country", "COUNTRY"):
            if alt in df.columns:
                country_col = alt
                break
    if country_col is None:
        print("No Country column detected; aborting.")
        return
    before = len(df)
    keep = df[df[country_col].astype(str).isin(EURO_COUNTRIES)].copy()
    after = len(keep)
    out = p.with_name(p.stem + ".eur.csv")
    keep.to_csv(out, index=False)
    removed = before - after
    print(f"Wrote {out} — kept {after} rows, removed {removed} rows.")
    print("Unique countries kept:", sorted(keep[country_col].astype(str).unique().tolist()))


if __name__ == '__main__':
    main()
