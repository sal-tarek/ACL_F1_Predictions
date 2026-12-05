"""Member 2, step 5: the question-answering test set and its runner.

The gold-row tests need Neo4j; the end-to-end test also needs ../data (Member 1's NLU).
"""
import pytest

from eval import qa_runner as Q
from pipeline import adapters as A
from pipeline import member1_bridge as M1
from pipeline.intents import INTENTS, OUT_OF_SCOPE, PODIUM_PREDICTION
from retrieval import db

ITEMS = Q.load_items()
TURNS = [(it["id"], k, t) for it in ITEMS for k, t in enumerate(it["turns"])]
QUERY_TURNS = [x for x in TURNS if x[2]["expect"]["outcome"] in ("answer", "no_data")]
EXPECT_KEYS = {"outcome", "intent", "template", "params", "options_include", "options_exclude", "prefill"}
needs_graph = pytest.mark.skipif(not db.available(), reason="Neo4j not reachable")


def test_size_and_mix_follow_the_brief():
    assert len(ITEMS) >= 30 and len({i["id"] for i in ITEMS}) == len(ITEMS)
    cats = {i["category"] for i in ITEMS}
    assert {"plain", "follow_up", "ambiguous", "out_of_scope", "empty", "prediction"} <= cats
    graph_intents = set(INTENTS) - {OUT_OF_SCOPE, PODIUM_PREDICTION}
    answered = [t["expect"]["intent"] for _, _, t in QUERY_TURNS]
    assert all(answered.count(i) >= 2 for i in graph_intents)           # every type, at least twice
    assert any(len(i["turns"]) >= 3 for i in ITEMS)                      # a longer conversation


@pytest.mark.parametrize("item_id,k,turn", TURNS)
def test_no_gold_number_is_typed(item_id, k, turn):
    e = turn["expect"]
    assert set(e) <= EXPECT_KEYS, f"{item_id}: only the recipe, never the answer"
    assert e["outcome"] in Q.json.loads(Q.SET.read_text(encoding="utf-8"))["outcomes"]
    if "intent" in e:
        assert e["intent"] in INTENTS
    if "params" in e:
        assert set(e["params"]) <= set(INTENTS[e["intent"]]["uses"]), item_id


@needs_graph
@pytest.mark.parametrize("item_id,k,turn", QUERY_TURNS)
def test_every_expected_template_runs(item_id, k, turn):
    e = turn["expect"]
    gold = Q.run_gold(e)
    assert gold.template == e["template"], item_id
    assert bool(gold.rows) == (e["outcome"] == "answer"), item_id


# ---- the stage decision, on made-up observations (no graph needed) ------------------------
class _Gold:
    rows = [{"wins": 1}]


ANSWER = {"outcome": "answer", "intent": "driver_performance", "template": "driver_totals",
          "params": {"driver": "Lewis Hamilton", "season": 2020}}
GOT = {"outcome": "answer", "intent": "driver_performance", "template": "driver_totals",
       "params": {"driver": "Lewis Hamilton", "season": 2020}, "rows": [{"wins": 1}],
       "prefill": None, "options": None}


@pytest.mark.parametrize("change,stage", [
    ({}, None),
    ({"outcome": "rephrase", "intent": None}, "intent"),
    ({"outcome": "refusal", "intent": "out_of_scope"}, "intent"),
    ({"intent": "driver_profile"}, "intent"),
    ({"outcome": "clarification"}, "entity"),                       # a needless question back
    ({"params": {"driver": "Lewis Hamilton"}}, "entity"),
    ({"template": "season_records"}, "query"),
    ({"rows": [{"wins": 2}]}, "query"),
])
def test_stage_names_the_first_wrong_step(change, stage):
    assert Q._stage(ANSWER, {**GOT, **change}, _Gold) == stage


def test_stage_for_clarification_and_refusal():
    ask = {"outcome": "clarification", "options_include": ["Michael Schumacher"]}
    assert Q._stage(ask, {**GOT, "outcome": "clarification", "options": ["Michael Schumacher", "Ralf Schumacher"]}, None) is None
    assert Q._stage(ask, {**GOT, "outcome": "rephrase"}, None) == "entity"
    no = {"outcome": "refusal", "intent": "out_of_scope"}
    assert Q._stage(no, {**GOT, "outcome": "refusal"}, None) is None
    assert Q._stage(no, GOT, None) == "intent"


# ---- end to end through the real pipeline ---------------------------------------------------
@pytest.mark.skipif(not (db.available() and M1.data_available()), reason="Neo4j or ../data missing")
@pytest.mark.parametrize("item_id", ["fu5", "am1", "em1", "pp2"])
def test_items_pass_through_the_real_pipeline(item_id, monkeypatch, tmp_path):
    from retrieval import run_template
    monkeypatch.setattr(A, "classify_intent", M1.classify_intent)   # conftest runs the app on stubs
    monkeypatch.setattr(A, "extract_entities", M1.extract_entities)
    monkeypatch.setattr(A, "run_template", run_template)
    item = next(i for i in ITEMS if i["id"] == item_id)
    r = Q.run_item(item, logger=Q.TurnLogger(tmp_path / "log.jsonl"))
    assert r["ok"], r
