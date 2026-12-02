"""Manual feature input: specification + validation (Section 4.a, mode 2).

PLACEHOLDER FEATURES: replace FEATURE_SPEC with the exact pre-race features your
Milestone 1 model expects (same names, same order as its preprocessing).
Justify each min/max from the data: run
    python tools/compute_feature_ranges.py path/to/m1_features.csv
and copy the observed ranges into `range_note`.

Validation is done here (server side) and NOT only by widget limits, because
values can also arrive pre-filled from a chat message (e.g. "starting P30").
A missing or out-of-range value -> clear message, and no probability is returned.
"""
from __future__ import annotations

import math

FEATURE_SPEC = [
    {
        "name": "grid_position",
        "label": "Starting grid position",
        "unit": "position",
        "type": "int",
        "min": 1, "max": 24, "default": 10,
        "help": "Where the driver starts the race. 1 = pole position.",
        "range_note": "TODO: max observed grid slot in M1 data (pit-lane starts encoded as ?)",
    },
    {
        "name": "driver_points_before",
        "label": "Driver championship points before this race",
        "unit": "points",
        "type": "float",
        "min": 0, "max": 600, "default": 0,
        "help": "Points the driver had in the season BEFORE this race (no leakage).",
        "range_note": "TODO: max cumulative driver points in M1 data",
    },
    {
        "name": "constructor_points_before",
        "label": "Team championship points before this race",
        "unit": "points",
        "type": "float",
        "min": 0, "max": 900, "default": 0,
        "help": "The team's points in the season BEFORE this race.",
        "range_note": "TODO: max cumulative constructor points in M1 data",
    },
    {
        "name": "driver_podiums_last5",
        "label": "Driver podiums in the last 5 races",
        "unit": "podiums",
        "type": "int",
        "min": 0, "max": 5, "default": 0,
        "help": "How many of the driver's previous 5 races ended on the podium.",
        "range_note": "Bounded by definition: 0–5",
    },
    {
        "name": "driver_avg_finish_last5",
        "label": "Driver average finish, last 5 races",
        "unit": "position",
        "type": "float",
        "min": 1, "max": 24, "default": 10,
        "help": "Mean finishing position over the previous 5 races.",
        "range_note": "TODO: observed range in M1 data",
    },
]

FEATURE_BY_NAME = {f["name"]: f for f in FEATURE_SPEC}

# Context fields: not model inputs, but needed to compute features from CSVs,
# fetch graph facts (before the race date) and look up the actual finish.
CONTEXT_FIELDS = ["driver", "constructor", "race", "season"]


def default_values() -> dict:
    return {f["name"]: f["default"] for f in FEATURE_SPEC}


def range_text(spec: dict) -> str:
    return f"{spec['min']}–{spec['max']} {spec['unit']}"


def validate_features(raw: dict) -> tuple[dict, list[str]]:
    """Return (clean_values, errors). If errors is non-empty, do NOT predict."""
    clean, errors = {}, []
    for spec in FEATURE_SPEC:
        name, label = spec["name"], spec["label"]
        value = raw.get(name)
        if value is None or (isinstance(value, str) and not value.strip()):
            errors.append(f"**{label}** is missing. Enter a value between {range_text(spec)}.")
            continue
        try:
            num = float(value)
        except (TypeError, ValueError):
            errors.append(f"**{label}** must be a number (got “{value}”).")
            continue
        if math.isnan(num) or math.isinf(num):
            errors.append(f"**{label}** must be a real number.")
            continue
        if spec["type"] == "int" and not float(num).is_integer():
            errors.append(f"**{label}** must be a whole number (got {num:g}).")
            continue
        if not spec["min"] <= num <= spec["max"]:
            errors.append(
                f"**{label}** = {num:g} is outside the valid range "
                f"{range_text(spec)}. {spec['help']}")
            continue
        clean[name] = int(num) if spec["type"] == "int" else num
    return clean, errors


def validate_context(context: dict) -> list[str]:
    errors = []
    if not (context.get("driver") or "").strip():
        errors.append("**Driver** is missing.")
    season = context.get("season")
    if season not in (None, ""):
        try:
            s = int(season)
            if not 1950 <= s <= 2100:
                errors.append("**Season** must be a year between 1950 and 2100.")
        except (TypeError, ValueError):
            errors.append("**Season** must be a year, e.g. 2024.")
    return errors
