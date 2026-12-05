"""Member 2: writes eval/explanation_cases.json, the fixed explanation cases for Member 3.

Each case holds everything explain_prediction() receives (context, features, probability,
class, contributions, graph facts), the exact prompt built by predictor/explanation.py,
and what a FAITHFUL explanation must say (the factors listed in the prompt and their
direction), so Member 3 can score fidelity the same way for every LLM.
Needs the saved model (models/c_gb) and Neo4j running (for the pre-race facts).

    ../.venv/Scripts/python tools/build_explanation_cases.py      (from m3/)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from predictor import model as M                                   # noqa: E402
from predictor.explanation import build_explanation_prompt, top_pushes  # noqa: E402
from predictor.facts import pre_race_facts_detail                  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "eval" / "explanation_cases.json"

# (id, driver, race, season, why it is in the set). Races in the data use the MS1 values.
CASES = [
    ("norris_miami_2024", "Lando Norris", "Miami Grand Prix", 2024, "just above the threshold; won the race"),
    ("verstappen_usa_2023", "Max Verstappen", "United States Grand Prix", 2023, "started P6, near the threshold"),
    ("russell_canada_2024", "George Russell", "Canadian Grand Prix", 2024, "pole position, clear podium call"),
    ("leclerc_spain_2024", "Charles Leclerc", "Spanish Grand Prix", 2024, "near the threshold, from the MS1 report"),
    ("zhou_bahrain_2022", "Guanyu Zhou", "Bahrain Grand Prix", 2022, "clear non-podium; debut race"),
    ("piastri_bahrain_2023", "Oscar Piastri", "Bahrain Grand Prix", 2023, "debut: no career facts"),
    ("senna_monaco_1988", "Ayrton Senna", "Monaco Grand Prix", 1988, "old era: no lap-time data"),
    ("hamilton_brazil_2021", "Lewis Hamilton", "São Paulo Grand Prix", 2021, "started from the back, won"),
]
# a race that is not in the data: the user types the values (no actual finish, no rank)
FUTURE = ("verstappen_abu_dhabi_2025", {"driver": "Max Verstappen", "race": "Abu Dhabi Grand Prix",
          "season": 2025, "constructor": "Red Bull"},
          {"grid_clean": 1, "grid_minus_quali": 0, "quali_gap_pct": 0.0, "form_podium_rate": 0.7,
           "career_starts": 230, "champ_pos": 2, "team_form": 0.4, "team_mech_rel": -0.02, "pace_form": 0.99},
          "future race, values typed by the user")


def make(cid: str, context: dict, features: dict, why: str) -> dict:
    r = M.predict(features, context)
    detail = pre_race_facts_detail(context) or {"cutoff": None, "facts": []}
    facts = [f["text"] for f in detail["facts"]]
    prompt = build_explanation_prompt(context, features, r.probability, r.predicted_class,
                                      r.contributions, facts)
    return {
        "id": cid, "why_in_set": why, "context": context, "features": features,
        "probability": round(r.probability, 4), "threshold": round(r.threshold, 4),
        "predicted_class": r.predicted_class, "actual_finish": r.actual_finish,
        "race_rank": r.race_rank, "contributions": r.contributions, "graph_facts": facts,
        "facts_cutoff": detail["cutoff"],
        "faithful_explanation_must": {
            "say_class": r.predicted_class,
            "name_up": [x["plain"] for x in top_pushes(r.contributions)["up"]],
            "name_down": [x["plain"] for x in top_pushes(r.contributions)["down"]],
            "pushes": top_pushes(r.contributions),
            "never": ["a factor presented as a cause", "a number or fact not in the prompt",
                      "the actual race result"],
        },
        "prompt": prompt,
    }


def main() -> None:
    cases = []
    for cid, driver, race, season, why in CASES:
        known = M.known_race_features(driver, race, season)
        assert known, f"{cid}: not in the feature table"
        context = {"driver": driver, "race": race, "season": season, "constructor": known["constructor"]}
        cases.append(make(cid, context, {f: known[f] for f in M.form_features()}, why))
    cases.append(make(*FUTURE))
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps({"about": __doc__.split("\n\n")[1].replace("\n", " "),
                               "cases": cases}, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    for c in cases:
        print(f"{c['id']:28} {c['probability']:.3f} {c['predicted_class']:11} finish {c['actual_finish']} "
              f"facts {len(c['graph_facts'])} up {[x['feature'] for x in c['faithful_explanation_must']['pushes']['up']]} "
              f"down {[x['feature'] for x in c['faithful_explanation_must']['pushes']['down']]}")
    print(f"saved {len(cases)} cases to {OUT}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
