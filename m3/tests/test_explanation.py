"""Member 2, step 4: pre-race graph facts (no leakage) and the explanation prompt.

Graph tests need Neo4j and the saved model; they are skipped when either is missing.
"""
import json
import random
from pathlib import Path

import pytest

from predictor import model as M
from predictor import facts as F
from predictor.explanation import PLAIN, SYSTEM, build_explanation_prompt, top_pushes
from retrieval import db

M3 = Path(__file__).resolve().parents[1]
needs_model = pytest.mark.skipif(not M.available(), reason="models/c_gb not exported")
needs_graph = pytest.mark.skipif(not (M.available() and db.available()), reason="Neo4j or model missing")


@pytest.fixture
def graph_on(monkeypatch):
    monkeypatch.setenv("F1_RETRIEVAL", "graph")        # conftest switches the graph off for other tests


def _ctx(driver, race, season):
    known = M.known_race_features(driver, race, season)
    return {"driver": driver, "race": race, "season": season, "constructor": known["constructor"]}, \
        {f: known[f] for f in M.form_features()}


# ---- facts: only races BEFORE the scored one ---------------------------------------------
def _sample_rows(n=25, seed=3):
    t = M.table()
    rows = t.sample(n, random_state=seed)
    picks = [(r.driver, r.race, int(r.year)) for r in rows.itertuples()]
    return picks + [("Lando Norris", "Miami Grand Prix", 2024), ("Ayrton Senna", "Monaco Grand Prix", 1988)]


@needs_graph
@pytest.mark.parametrize("driver,race,season", _sample_rows())
def test_facts_use_only_races_before_the_scored_one(driver, race, season):
    d = F.pre_race_facts_detail({"driver": driver, "race": race, "season": season})
    assert d["race_in_graph"]
    race_date = str(M.known_row(driver, race, season)["date"])[:10]
    assert d["cutoff"] == race_date
    for fact in d["facts"]:
        assert fact["latest"] is None or fact["latest"] < d["cutoff"], fact


@needs_graph
def test_known_facts_norris_miami_2024():
    d = F.pre_race_facts_detail({"driver": "Lando Norris", "race": "Miami Grand Prix", "season": 2024,
                                 "constructor": "McLaren"})
    text = " ".join(f["text"] for f in d["facts"])
    assert "108 Grand Prix starts, 0 wins and 15 podiums" in text     # his first win was this race
    assert "Chinese Grand Prix 2024: P2" in text and "Miami Grand Prix 2024" not in text


@needs_graph
def test_debut_has_no_career_facts():
    d = F.pre_race_facts_detail({"driver": "Oscar Piastri", "race": "Bahrain Grand Prix", "season": 2023})
    assert "first Grand Prix start" in d["facts"][0]["text"]


@needs_graph
def test_future_race_uses_everything_in_the_graph():
    d = F.pre_race_facts_detail({"driver": "Max Verstappen", "race": "Abu Dhabi Grand Prix", "season": 2025,
                                 "constructor": "Red Bull"})
    assert not d["race_in_graph"] and d["cutoff"] == "2100-01-01"
    assert any("Yas Marina" in f["text"] for f in d["facts"])


@needs_graph
def test_predict_carries_the_facts(graph_on):
    ctx, feats = _ctx("Lando Norris", "Miami Grand Prix", 2024)
    assert len(M.predict(feats, ctx).graph_facts) == 4


def test_graph_down_or_off_gives_no_facts(monkeypatch):
    ctx = {"driver": "Lando Norris", "race": "Miami Grand Prix", "season": 2024}
    monkeypatch.setenv("F1_RETRIEVAL", "stub")
    assert F.pre_race_facts(ctx) == []
    monkeypatch.setenv("F1_RETRIEVAL", "graph")
    monkeypatch.setattr(db, "run", lambda *a, **k: (_ for _ in ()).throw(ConnectionError("down")))
    assert F.pre_race_facts(ctx) == []
    assert F.pre_race_facts({"driver": "Lando Norris"}) == []         # no race: nothing to anchor on


# ---- the prompt ---------------------------------------------------------------------------
@needs_model
@pytest.mark.parametrize("driver,race,season", [("Lando Norris", "Miami Grand Prix", 2024),
                                                ("Guanyu Zhou", "Bahrain Grand Prix", 2022)])
def test_prompt_lists_the_strongest_pushes_and_the_rules(driver, race, season):
    ctx, feats = _ctx(driver, race, season)
    r = M.predict(feats, ctx)
    p = build_explanation_prompt(ctx, feats, r.probability, r.predicted_class, r.contributions, ["A fact."])
    u = p["user"]
    up, down = u.split("Up:\n")[1].split("Down:\n")
    pushes = top_pushes(r.contributions)
    assert pushes["up"] or pushes["down"]
    for x in pushes["up"]:
        assert x["plain"] in up and x["size"] in up
    for x in pushes["down"]:
        assert x["plain"] in down.split("\n\n")[0]
    strongest = max(r.contributions, key=lambda f: abs(r.contributions[f]))
    assert PLAIN[strongest] in u
    assert f"{r.probability:.1%}" in u and "36.2%" in u and r.predicted_class in u
    assert "- A fact." in u and "not model inputs" in u
    assert "P1 +1.95" in u and "starting grid slot (1.00)" in u       # MS1 global findings
    for rule in ("Never present a factor as a cause", "Use only the numbers and facts given"):
        assert rule in p["system"]
    assert "grid_clean" not in u and "form_podium_rate" not in u       # plain names only


@needs_model
def test_prompt_marks_stand_in_values():
    ctx, feats = _ctx("Ayrton Senna", "Monaco Grand Prix", 1988)      # no qualifying times in 1988
    r = M.predict(feats, ctx)
    u = build_explanation_prompt(ctx, feats, r.probability, r.predicted_class, r.contributions, [])["user"]
    line = [x for x in u.splitlines() if x.startswith("- " + PLAIN["quali_gap_pct"])][0]
    assert "not in the data" in line
    assert "- none available" in u
    feats["quali_gap_pct"] = 0.5                                        # the user typed a value: real now
    u = build_explanation_prompt(ctx, feats, r.probability, r.predicted_class, r.contributions, [])["user"]
    assert "not in the data" not in [x for x in u.splitlines() if x.startswith("- " + PLAIN["quali_gap_pct"])][0]


@needs_model
def test_stub_llm_logs_the_real_prompt():
    from stubs.stub_llm import explain_prediction
    ctx, feats = _ctx("Lando Norris", "Miami Grand Prix", 2024)
    r = M.predict(feats, ctx)
    out = explain_prediction("stub/model", ctx, feats, r.probability, r.predicted_class, r.contributions, [])
    assert out.prompt.startswith("[system]") and SYSTEM in out.prompt


def test_cases_file_for_member3():
    cases = json.loads((M3 / "eval" / "explanation_cases.json").read_text(encoding="utf-8"))["cases"]
    assert len(cases) >= 5 and {c["predicted_class"] for c in cases} == {"Podium", "Not podium"}
    for c in cases:
        must = c["faithful_explanation_must"]
        assert must["name_up"] or must["name_down"]
        assert set(c["prompt"]) == {"system", "user"} and c["prompt"]["system"] == SYSTEM
        for name in must["name_up"] + must["name_down"]:
            assert name in c["prompt"]["user"]
