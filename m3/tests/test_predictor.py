"""Member 2: the saved Milestone 1 model (C-GB) behaves exactly as in Milestone 1.

Needs models/c_gb (tools/export_m1_model.py); skipped when the files are missing.
"""
import numpy as np
import pandas as pd
import pytest

from predictor import model as M
from pipeline.features import FEATURE_SPEC, validate_features

pytestmark = pytest.mark.skipif(not M.available(), reason="needs models/c_gb (run tools/export_m1_model.py)")


def _features(row) -> dict:
    return {f: float(getattr(row, f)) for f in M.form_features()}


def _context(row) -> dict:
    return {"driver": row.driver, "race": row.race, "season": int(row.year), "constructor": row.constructor}


def test_files_and_settings_are_the_ms1_ones():
    meta = M.meta()
    assert meta["features"][:9] == ["grid_clean", "grid_minus_quali", "quali_gap_pct", "form_podium_rate",
                                    "career_starts", "champ_pos", "team_form", "team_mech_rel", "pace_form"]
    assert meta["features"][9:] == ["has_quali_data", "has_pace_data"]
    assert round(meta["threshold"], 3) == 0.362                  # MS1 report: 0.362 for option C
    assert round(meta["test_pr_auc"], 3) == 0.704                # MS1 10.9: C-GB test PR-AUC
    assert meta["settings"] == {"max_depth": 2, "learning_rate": 0.03, "max_iter": 100}


def test_reloaded_model_reproduces_ms1_test_predictions():
    t = M.table()
    test = t[t.split == "test"]
    assert len(test) == 1359                                     # MS1: 1,359 test rows (2022-2024)
    got = [M.score(_features(r), _context(r)) for r in test.itertuples()]
    assert np.allclose(got, test.ms1_probability, atol=1e-9)


def test_every_era_reproduces_ms1_probabilities():
    t = M.table()
    sample = t.groupby(t.year // 10).head(30)                    # 30 rows from each decade 1950-2020
    got = [M.score(_features(r), _context(r)) for r in sample.itertuples()]
    assert np.allclose(got, sample.ms1_probability, atol=1e-9)


def test_shap_values_add_up_to_the_model_score():
    r = M.known_row("Max Verstappen", "United States Grand Prix", 2023)
    res = M.predict(_features(r), _context(r))
    p = res.probability
    log_odds = np.log(p / (1 - p))
    # contributions are rounded to 4 decimals: 11 of them can be off by 11 x 0.00005 at most
    assert sum(res.contributions.values()) + M.shap_base_value() == pytest.approx(log_odds, abs=6e-4)
    assert set(res.contributions) == set(M.model_features())


def test_known_race_defaults_and_actual_finish():
    vals = M.known_race_features("Lando Norris", "Miami Grand Prix", 2024)
    assert vals["grid_clean"] == 5 and vals["constructor"] == "McLaren"
    res = M.predict({k: vals[k] for k in M.form_features()},
                    {"driver": "Lando Norris", "race": "Miami Grand Prix", "season": 2024})
    assert res.actual_finish == 1                                # Norris won Miami 2024
    assert res.predicted_class in ("Podium", "Not podium") and isinstance(res.graph_facts, list)


def test_unknown_race_has_no_actual_finish_and_modern_flags():
    vals = M.known_race_features("Lando Norris", "Miami Grand Prix", 2024)
    ctx = {"driver": "Lando Norris", "race": "Miami Grand Prix", "season": 2025}
    res = M.predict({k: vals[k] for k in M.form_features()}, ctx)
    assert res.actual_finish is None
    units, _ = M._model_input({k: vals[k] for k in M.form_features()}, ctx)
    assert units.has_quali_data[0] == 1 and units.has_pace_data[0] == 1


def test_old_race_uses_its_data_flags():
    assert M.race_flags("Monaco Grand Prix", 1960) == {"has_quali_data": 0, "has_pace_data": 0}
    assert M.race_flags("Monaco Grand Prix", 2023) == {"has_quali_data": 1, "has_pace_data": 1}


def test_form_ranges_cover_every_known_value():
    t = M.table()
    for spec in FEATURE_SPEC:
        col = t[spec["name"]]
        assert spec["min"] <= col.min() and col.max() <= spec["max"], spec["name"]


def test_every_known_row_passes_form_validation():
    t = M.table().sample(500, random_state=0)
    for r in t.itertuples():
        vals = M.known_race_features(r.driver, r.race, r.year)
        _, errs = validate_features(vals)
        assert not errs, (r.driver, r.race, r.year, errs)


def test_out_of_range_is_refused():
    vals = M.known_race_features("Lando Norris", "Miami Grand Prix", 2024)
    _, errs = validate_features({**vals, "grid_clean": 40, "form_podium_rate": 1.5})
    assert len(errs) == 2


def test_rank_in_the_race_miami_2024():
    vals = M.known_race_features("Lando Norris", "Miami Grand Prix", 2024)
    feats = {k: vals[k] for k in M.form_features()}
    rr = M.predict(feats, {"driver": "Lando Norris", "race": "Miami Grand Prix", "season": 2024}).race_rank
    assert (rr["rank"], rr["field"], rr["above_threshold"]) == (5, 20, 5)
    assert [x.split(" (")[0] for x in rr["top3"]] == ["Max Verstappen", "Charles Leclerc", "Carlos Sainz"]
    # an edited value counts: from pole, Norris moves up the race ranking
    rr = M.predict({**feats, "grid_clean": 1},
                   {"driver": "Lando Norris", "race": "Miami Grand Prix", "season": 2024}).race_rank
    assert rr["rank"] < 5
    # a race that is not in the data has no ranking
    assert M.predict(feats, {"driver": "Lando Norris", "race": "Miami Grand Prix", "season": 2025}).race_rank is None
