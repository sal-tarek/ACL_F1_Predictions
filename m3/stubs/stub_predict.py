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

_WEIGHTS = {
    "grid_position": -0.35,
    "driver_points_before": 0.006,
    "constructor_points_before": 0.003,
    "driver_podiums_last5": 0.45,
    "driver_avg_finish_last5": -0.15,
}
_BASELINE = {"grid_position": 10, "driver_points_before": 80, "constructor_points_before": 150,
             "driver_podiums_last5": 1, "driver_avg_finish_last5": 9}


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
