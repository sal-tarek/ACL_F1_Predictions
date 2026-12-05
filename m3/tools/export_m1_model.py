"""ONE-OFF export of the Milestone 1 podium model (C-GB) for the app.  Never run by the app.

The Milestone 1 notebook trains its models in memory and never writes them to a file.
This script runs the notebook's code cells unchanged (plots switched off, no figure
is written), then saves what the app needs to predict WITHOUT training:

  models/c_gb/model.joblib          the fitted HistGradientBoostingClassifier (option C)
  models/c_gb/preprocess.joblib     scaler + fill values + capping limits (MS1 9.2-9.5)
  models/c_gb/meta.json             features, threshold, settings, scores, library versions
  models/c_gb/feature_table.csv.gz  pre-race features of every driver in every race 1950-2024,
                                    computed by the notebook itself (MS1 leakage rules),
                                    raw and as the model used them, plus the MS1 probability
  models/c_gb/lime_background.csv.gz  the training rows LIME was built on in MS1 (11.5)
  models/c_gb/global_shap.json      MS1's global SHAP findings for option C (section 11)

Run from the repo root's m3 folder, with ../data holding the Kaggle CSVs:
    ../.venv/Scripts/python tools/export_m1_model.py
Extra packages for this script only: seaborn, ipython (the notebook imports them).
"""
from __future__ import annotations

import json
import os
import platform
import sys
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.figure  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

M3 = Path(__file__).resolve().parents[1]
REPO = M3.parent
NOTEBOOK = REPO / "acl_milestone1.ipynb"
OUT = M3 / "models" / "c_gb"
OPTION = "C"


def run_notebook() -> dict:
    """Execute every code cell of the MS1 notebook in one namespace, without plots or files."""
    import IPython.display

    nb = json.loads(NOTEBOOK.read_text(encoding="utf-8"))
    noop = lambda *a, **k: None  # noqa: E731
    plt.show = noop
    plt.savefig = noop
    matplotlib.figure.Figure.savefig = noop          # the notebook saves report figures: not here
    IPython.display.display = noop
    IPython.display.Markdown = lambda *a, **k: None
    ns = {"__name__": "__main__", "display": noop}
    os.chdir(REPO)                                    # the notebook reads 'data/'
    code = [c for c in nb["cells"] if c["cell_type"] == "code"]
    t0 = time.time()
    for k, cell in enumerate(code, 1):
        exec(compile("".join(cell["source"]), f"<cell {k}>", "exec"), ns)
        plt.close("all")
        if k % 50 == 0:
            print(f"  ran {k}/{len(code)} code cells ({time.time() - t0:.0f} s)", flush=True)
    print(f"notebook done: {len(code)} code cells in {time.time() - t0:.0f} s")
    return ns


def export(ns: dict) -> None:
    import joblib
    import lime
    import numpy as np
    import pandas as pd
    import shap
    import sklearn
    from sklearn.metrics import average_precision_score

    o = OPTION
    feats = list(ns["OPTIONS"][o][1])                 # 9 features + 2 flags, the model's column order
    model, scaler = ns["opt_gb"][o], ns["opt_scaler"][o]
    threshold = float(ns["opt_gb_threshold"][o])
    used = ns["opt_capped"][o]                        # filled + capped, original units (MS1 9.2-9.3)
    raw = ns["opt_data"][o]                           # before filling: NaN = the value did not exist
    X = pd.DataFrame(scaler.transform(used[feats].astype(float)), columns=feats, index=used.index)
    prob = model.predict_proba(X)[:, 1]

    # the model of MS1 10.9 / 11: same probabilities on the 1,359 test rows
    test_idx = ns["test_rows"].index
    assert np.allclose(pd.Series(prob, index=used.index).loc[test_idx].values, ns["xai_prob"][o])
    test_pr_auc = average_precision_score(ns["y_test_final"], ns["xai_prob"][o])

    # names, dates and the actual finish for each row
    fe = ns["fe"]
    races = ns["load"]("races")[["raceId", "name", "date"]].rename(columns={"name": "race"})
    drivers = ns["load"]("drivers")
    drivers = drivers.assign(driver=drivers.forename + " " + drivers.surname)[["driverId", "driver"]]
    cons = ns["load"]("constructors")[["constructorId", "name"]].rename(columns={"name": "constructor"})
    base = ["raceId", "driverId", "constructorId", "year", "round", "split"]
    table = raw[base].copy()
    table["finish"] = fe.loc[table.index, "positionOrder"].astype(int)
    table["podium"] = raw["podium"].astype(int)
    for f in feats:
        table[f] = used[f].astype(float)              # what the model used
    for f in ns["F"]:
        table[f"raw_{f}"] = raw[f].astype(float)       # NaN = filled by the MS1 rules
    table["ms1_probability"] = prob
    table = (table.merge(races, on="raceId", how="left").merge(drivers, on="driverId", how="left")
                  .merge(cons, on="constructorId", how="left"))
    table = table[["raceId", "driverId", "constructorId", "year", "round", "date", "race", "driver",
                   "constructor", "split", "finish", "podium", *feats,
                   *[f"raw_{f}" for f in ns["F"]], "ms1_probability"]]
    assert not table.duplicated(["raceId", "driverId"]).any()

    # global SHAP findings of MS1 section 11, option C (test part)
    sv = ns["shap_values"][o]
    mean_abs = pd.Series(np.abs(sv.values).mean(axis=0), index=ns["xai_F"][o]).sort_values(ascending=False)
    by_value = {}
    for f, bins, labels in [("grid_clean", ns["grid_bins"], ns["grid_labels"]),
                            ("champ_pos", [0, 1, 2, 3, 6, 10, 100], ["1", "2", "3", "4-6", "7-10", "11+"]),
                            ("form_podium_rate", [-0.01, 0, 0.2, 0.4, 0.6, 0.8, 1],
                             ["0", "up to 0.2", "0.2-0.4", "0.4-0.6", "0.6-0.8", "0.8-1"])]:
        t = ns["shap_by_value"](f, bins, labels)
        by_value[f] = {str(k): round(float(v), 3) for k, v in t.set_index("values")[f"option {o}"].items()}
    global_shap = {
        "source": "Milestone 1 notebook section 11, option C gradient boosting, test part 2022-2024",
        "base_value": round(float(sv.base_values[0]), 4),
        "mean_abs_shap": {k: round(float(v), 4) for k, v in mean_abs.items()},
        "average_contribution_by_value": by_value,
    }

    OUT.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, OUT / "model.joblib")
    joblib.dump({"scaler": scaler, "fill": {k: float(v) for k, v in ns["opt_learned"][o].items()},
                 "caps": {k: [float(a), float(b)] for k, (a, b) in ns["opt_caps"][o].items()},
                 "quali_cap": float(ns["QUALI_CAP"])}, OUT / "preprocess.joblib")
    table.to_csv(OUT / "feature_table.csv.gz", index=False)
    lime_bg = used.loc[ns["opt_X"][o]["train"][0].index, feats].astype(float)
    lime_bg.to_csv(OUT / "lime_background.csv.gz", index=False)
    (OUT / "global_shap.json").write_text(json.dumps(global_shap, indent=2), encoding="utf-8")
    meta = {
        "model": "Milestone 1 option C, gradient boosting (HistGradientBoostingClassifier)",
        "trained_on": f"{ns['OPTIONS'][o][0]}-{ns['TRAIN'][1]} (time split; validation "
                      f"{ns['VAL'][0]}-{ns['VAL'][1]}, test {ns['TEST'][0]}-{ns['TEST'][1]})",
        "settings": ns["opt_gb_params"][o],
        "features": feats,
        "flags": list(ns["FLAGS"]),
        "threshold": threshold,
        "threshold_rule": "best F1 on the validation part (MS1 10.3)",
        "test_pr_auc": round(float(test_pr_auc), 4),
        "preprocessing": "fill (MS1 9.2) -> cap (9.3: quali_gap_pct at 7%, team_mech_rel and "
                         "pace_form at the training 1st/99th percentiles) -> standard scaling (9.5)",
        "rows": int(len(table)),
        "versions": {"python": platform.python_version(), "scikit-learn": sklearn.__version__,
                     "numpy": np.__version__, "pandas": pd.__version__, "shap": shap.__version__,
                     "lime": lime.__version__ if hasattr(lime, "__version__") else "installed",
                     "joblib": joblib.__version__},
        "exported": time.strftime("%Y-%m-%d"),
    }
    (OUT / "meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"saved to {OUT}: threshold {threshold:.4f}, test PR-AUC {test_pr_auc:.3f}, {len(table)} rows")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    export(run_notebook())
