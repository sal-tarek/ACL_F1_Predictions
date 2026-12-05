"""Member 2: the saved Milestone 1 podium model (option C, gradient boosting).

Loads the model and its full preprocessing from models/c_gb (written once by
tools/export_m1_model.py). Nothing here ever fits or trains.

predict(features, context):
  1. the 9 form values (original units), plus the two data flags of option C:
     taken from the race when it is in the data, else 1 (a modern race has
     qualifying times and lap times);
  2. MS1 preprocessing: cap (9.3), then the saved standard scaler (9.5);
     no fill step is needed, because the form refuses a missing value;
  3. podium probability, class at the MS1 threshold (best validation F1);
  4. live SHAP for this one row: TreeExplainer, as in MS1 section 11;
  5. the actual finish when the race is in the data.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from pipeline.contracts import PredictionResult

from .facts import pre_race_facts

DIR = Path(__file__).resolve().parent.parent / "models" / "c_gb"
FLAGS = ["has_quali_data", "has_pace_data"]


@lru_cache(maxsize=1)
def meta() -> dict:
    return json.loads((DIR / "meta.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _model():
    import joblib
    return joblib.load(DIR / "model.joblib")


@lru_cache(maxsize=1)
def _prep() -> dict:
    import joblib
    return joblib.load(DIR / "preprocess.joblib")


@lru_cache(maxsize=1)
def _explainer():
    import shap
    return shap.TreeExplainer(_model())


@lru_cache(maxsize=1)
def table() -> pd.DataFrame:
    """Pre-race features of every driver in every race 1950-2024, as MS1 computed them."""
    return pd.read_csv(DIR / "feature_table.csv.gz")


@lru_cache(maxsize=1)
def global_shap() -> dict:
    return json.loads((DIR / "global_shap.json").read_text(encoding="utf-8"))


def available() -> bool:
    return (DIR / "model.joblib").exists() and (DIR / "meta.json").exists()


def model_features() -> list[str]:
    return list(meta()["features"])                  # 11, the model's column order


def form_features() -> list[str]:
    return [f for f in model_features() if f not in FLAGS]   # the 9 the user sees


def known_row(driver: str | None, race: str | None, season) -> pd.Series | None:
    """The MS1 row of this driver in this race, or None if the race or driver is not in the data."""
    if not (driver and race and season):
        return None
    t = table()
    hit = t[(t.driver == driver) & (t.race == race) & (t.year == int(season))]
    return hit.iloc[0] if len(hit) else None


def race_flags(race: str | None, season) -> dict | None:
    """has_quali_data / has_pace_data of a race in the data (same for all its drivers)."""
    if not (race and season):
        return None
    t = table()
    hit = t[(t.race == race) & (t.year == int(season))]
    return {f: int(hit.iloc[0][f]) for f in FLAGS} if len(hit) else None


def known_race_features(driver: str | None, race: str | None, season) -> dict | None:
    """Form defaults for a race in the data: the 9 values exactly as the MS1 model used them."""
    row = known_row(driver, race, season)
    if row is None:
        return None
    out = {f: float(row[f]) for f in form_features()}
    for f in ("grid_clean", "grid_minus_quali", "career_starts", "champ_pos"):
        out[f] = int(round(out[f]))                    # whole numbers in the data
    out["constructor"] = row["constructor"]
    return out


def _model_input(features: dict, context: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """(values in original units after capping, scaled model input), one row each."""
    flags = race_flags(context.get("race"), context.get("season")) or {f: 1 for f in FLAGS}
    row = {f: float(features[f]) for f in form_features()} | {f: float(v) for f, v in flags.items()}
    units = pd.DataFrame([row])[model_features()]
    p = _prep()
    units["quali_gap_pct"] = units["quali_gap_pct"].clip(upper=p["quali_cap"])     # MS1 9.3
    for f, (lo, hi) in p["caps"].items():
        units[f] = units[f].clip(lo, hi)
    X = pd.DataFrame(p["scaler"].transform(units), columns=model_features())       # MS1 9.5
    return units, X


def score(features: dict, context: dict) -> float:
    """Podium probability only (used by the tests)."""
    return float(_model().predict_proba(_model_input(features, context)[1])[0, 1])


def race_rank(context: dict, prob: float) -> dict | None:
    """Where this probability ranks among the drivers of the same race (races in the data only).

    The model scores one driver at a time, so it can call more or fewer than 3 drivers
    "podium". The rank adds the race view: the other drivers keep their MS1 probabilities,
    this driver uses the probability just computed (so an edited form value counts)."""
    row = known_row(context.get("driver"), context.get("race"), context.get("season"))
    if row is None:
        return None
    t = table()
    field = t[t.raceId == row.raceId][["driver", "ms1_probability"]].copy()
    field.loc[field.driver == row.driver, "ms1_probability"] = prob
    field = field.sort_values("ms1_probability", ascending=False, kind="stable").reset_index(drop=True)
    rank = int(field.index[field.driver == row.driver][0]) + 1
    return {"rank": rank, "field": len(field),
            "top3": [f"{d} ({p:.0%})" for d, p in field.head(3).itertuples(index=False)],
            "above_threshold": int((field.ms1_probability >= float(meta()["threshold"])).sum())}


def predict(features: dict, context: dict) -> PredictionResult:
    _, X = _model_input(features, context)
    prob = float(_model().predict_proba(X)[0, 1])
    threshold = float(meta()["threshold"])
    sv = _explainer()(X)
    contributions = {f: round(float(v), 4) for f, v in zip(model_features(), sv.values[0])}
    row = known_row(context.get("driver"), context.get("race"), context.get("season"))
    return PredictionResult(
        probability=prob,
        predicted_class="Podium" if prob >= threshold else "Not podium",
        threshold=threshold,
        contributions=contributions,
        actual_finish=int(row["finish"]) if row is not None else None,
        graph_facts=pre_race_facts(context),           # graph facts from races BEFORE this one only
        race_rank=race_rank(context, prob),
    )


def shap_base_value() -> float:
    """The model's starting score (log-odds) that the SHAP contributions add to."""
    return float(np.ravel(_explainer().expected_value)[0])
