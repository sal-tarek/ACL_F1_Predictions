"""Manual feature input: specification + validation (Section 4.a, mode 2).

The 9 pre-race features of the Milestone 1 model (option C, gradient boosting),
same names and meaning as the MS1 notebook (section 7.10 FEATURES). The model's two
data flags (has_quali_data, has_pace_data) are not typed: predictor/model.py takes
them from the race (1 for a race not in the data).

Every range is justified from the MS1 feature table of all 24,921 model rows
1950-2024 (models/c_gb/feature_table.csv.gz, checked with tools/compute_feature_ranges.py):
`range_note` quotes the observed values. For a race in the data, the form is
pre-filled with the exact values the MS1 model used (predictor.known_race_features).

Validation is done here (server side) and NOT only by widget limits, because
values can also arrive pre-filled from a chat message (e.g. "starting P30").
A missing or out-of-range value -> clear message, and no probability is returned.
"""
from __future__ import annotations

import math

FEATURE_SPEC = [
    {
        "name": "grid_clean",
        "label": "Starting grid slot",
        "unit": "slot",
        "type": "int",
        "min": 1, "max": 34, "default": 10,
        "help": "Where the driver starts the race. 1 = pole. A pit-lane start counts as the last slot.",
        "range_note": "Observed 1-34 in 1950-2024 (34-car grids in the 1950s; 99% of rows are 26 or less).",
    },
    {
        "name": "grid_minus_quali",
        "label": "Grid slot minus qualifying position",
        "unit": "places",
        "type": "int",
        "min": -9, "max": 23, "default": 0,
        "help": "Positive = moved back after qualifying (a penalty); negative = moved up; 0 = same.",
        "range_note": "Observed -9 to +23; 0 when there is no qualifying data (MS1 fill rule).",
    },
    {
        "name": "quali_gap_pct",
        "label": "Qualifying gap to the fastest lap",
        "unit": "%",
        "type": "float",
        "min": 0.0, "max": 7.0, "default": 1.5,
        "step": 0.1, "format": "%.2f",
        "help": "How much slower the driver's qualifying lap was than the fastest lap, in percent. 0 = fastest.",
        "range_note": "MS1 caps it at 7% (the 107% rule): larger gaps are lost laps, not slow cars.",
    },
    {
        "name": "form_podium_rate",
        "label": "Driver podium rate, last 10 starts",
        "unit": "share",
        "type": "float",
        "min": 0.0, "max": 1.0, "default": 0.0,
        "step": 0.1, "format": "%.2f",
        "help": "Share of the driver's previous 10 starts that ended on the podium (0.3 = 3 of 10).",
        "range_note": "A share: 0-1 by definition (observed 0-1).",
    },
    {
        "name": "career_starts",
        "label": "Career starts before this race",
        "unit": "starts",
        "type": "int",
        "min": 0, "max": 450, "default": 80,
        "help": "How many races the driver had started before this one. 0 = debut.",
        "range_note": "Observed 0-403 (Fernando Alonso); room left for seasons after 2024.",
    },
    {
        "name": "champ_pos",
        "label": "Championship position before the race",
        "unit": "position",
        "type": "int",
        "min": 1, "max": 103, "default": 10,
        "help": "The driver's place in the championship after the previous round (round 1: last season's final place).",
        "range_note": "Observed 1-103 (1950s seasons had 100+ classified drivers).",
    },
    {
        "name": "team_form",
        "label": "Team podium rate, last 10 races",
        "unit": "share",
        "type": "float",
        "min": 0.0, "max": 1.0, "default": 0.05,
        "step": 0.05, "format": "%.2f",
        "help": "The team's podiums per car over its previous 10 races (1.0 = both cars always on the podium).",
        "range_note": "A share: 0-1 by definition (observed 0-1).",
    },
    {
        "name": "team_mech_rel",
        "label": "Team mechanical failure rate vs the field",
        "unit": "share",
        "type": "float",
        "min": -0.272, "max": 0.418, "default": 0.0,
        "step": 0.01, "format": "%.3f",
        "help": "The team's mechanical-failure rate minus the field's, over its previous 20 races. Above 0 = less reliable.",
        "range_note": "MS1 capping limits for option C (1st/99th percentile of the 1950-2018 training rows), rounded outward.",
    },
    {
        "name": "pace_form",
        "label": "Relative lap pace, last 10 starts",
        "unit": "ratio",
        "type": "float",
        "min": 0.978, "max": 1.058, "default": 1.0,
        "step": 0.001, "format": "%.3f",
        "help": "The driver's lap time divided by the field's, over the previous 10 starts. Below 1 = faster than the field.",
        "range_note": "MS1 capping limits for option C (1st/99th percentile of the 1950-2018 training rows), rounded outward.",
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
