"""STUB for Member 2 (saved Milestone 1 model + live SHAP). FAKE numbers.

The real version must: load the saved model AND its preprocessing from file
(no refitting), use the Milestone 1 threshold, compute SHAP/LIME live for this
row, and fetch pre-race graph facts strictly before the race date.
"""
from __future__ import annotations

import math

from pipeline.contracts import PredictionResult

THRESHOLD = 0.40   # placeholder; use the threshold selected in Milestone 1

# Tiny lookup so the "actual finish" field can be shown.
_ACTUAL = {("Lando Norris", "Miami Grand Prix", 2024): 1}

_WEIGHTS = {            # fake weights on the real feature names (see pipeline/features.py)
    "grid_clean": -0.35,
    "grid_minus_quali": -0.05,
    "quali_gap_pct": -0.4,
    "form_podium_rate": 2.0,
    "career_starts": 0.002,
    "champ_pos": -0.15,
    "team_form": 1.5,
    "team_mech_rel": -1.0,
    "pace_form": -20.0,
}
_BASELINE = {"grid_clean": 10, "grid_minus_quali": 0, "quali_gap_pct": 1.5, "form_podium_rate": 0.1,
             "career_starts": 80, "champ_pos": 10, "team_form": 0.1, "team_mech_rel": 0.0,
             "pace_form": 1.01}


def known_race_features(driver, race, season):
    """The stub knows no race: the form keeps its defaults."""
    return None


def predict(features: dict, context: dict) -> PredictionResult:
    contrib = {k: _WEIGHTS[k] * (features[k] - _BASELINE[k]) for k in _WEIGHTS}
    logit = -1.2 + sum(contrib.values())
    prob = 1 / (1 + math.exp(-logit))
    key = (context.get("driver"), context.get("race"),
           int(context["season"]) if context.get("season") else None)
    facts = []
    if context.get("driver"):
        facts.append(f"{context['driver']} had 3 previous podiums at this circuit (before race date).")
    return PredictionResult(
        probability=prob,
        predicted_class="Podium" if prob >= THRESHOLD else "Not podium",
        threshold=THRESHOLD,
        contributions={k: round(v, 3) for k, v in contrib.items()},
        actual_finish=_ACTUAL.get(key),
        graph_facts=facts,
    )
