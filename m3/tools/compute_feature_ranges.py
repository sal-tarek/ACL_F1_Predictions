"""Justify the valid range of each manual input from the Milestone 1 data.

Usage:
    python tools/compute_feature_ranges.py path/to/m1_training_features.csv [col1 col2 ...]

Prints min, 1st/99th percentile, median and max for each feature, so you can
copy defensible min/max/default values into pipeline/features.py (FEATURE_SPEC)
and quote them in the report.
"""
import sys

import pandas as pd


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    df = pd.read_csv(sys.argv[1])
    cols = sys.argv[2:] or df.select_dtypes("number").columns.tolist()
    rows = []
    for c in cols:
        s = df[c].dropna()
        rows.append({"feature": c, "n": len(s), "missing": int(df[c].isna().sum()),
                     "min": s.min(), "p01": s.quantile(.01), "median": s.median(),
                     "p99": s.quantile(.99), "max": s.max(),
                     "integer": bool((s % 1 == 0).all())})
    print(pd.DataFrame(rows).to_string(index=False))


if __name__ == "__main__":
    main()
