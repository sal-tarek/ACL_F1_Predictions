"""Member 1's REAL code (mentions_f1, replace_names, classify_rules) through
the bridge, on tiny fixture CSVs (the real ../data is git-ignored)."""
from pathlib import Path

import pytest

import names
from pipeline import member1_bridge as m1
from pipeline import adapters
from pipeline.integration import handle_message
from pipeline.logger import TurnLogger
from pipeline.session import SessionState

FIXTURES = Path(__file__).parent / "fixtures" / "data"


@pytest.fixture(autouse=True)
def fixture_data(monkeypatch):
    monkeypatch.setattr(names, "DATA", FIXTURES)
    m1._names.cache_clear()
    yield
    m1._names.cache_clear()


@pytest.mark.parametrize("q, intent", [
    ("What's the weather in Cairo today?", "out_of_scope"),
    ("Who won the 2019 German Grand Prix?", "race_circuit_facts"),
    ("How reliable was Williams between 2014 and 2021?", "constructor_performance"),
    ("Who finished ahead more often, Norris or Ricciardo at McLaren?", "head_to_head"),
    ("What was the fastest pit stop at the 2023 Qatar Grand Prix?", "pit_stops"),
    ("Predict Norris at the 2024 Miami Grand Prix.", "podium_prediction"),
])
def test_salma_classifier(q, intent):
    assert m1.classify_intent(q).label == intent


def test_unsure_becomes_rephrase_not_out_of_scope():
    r = m1.classify_intent("Tell me about Norris")
    assert r.label is None and r.unsure


def test_extract_race_and_year():
    e = m1.extract_entities("Who won the 2019 German Grand Prix?")
    assert e.entities == {"race": "German Grand Prix", "season": 2019}


def test_extract_two_drivers_team_in_order():
    e = m1.extract_entities("Who finished ahead more often, Norris or Ricciardo at McLaren?")
    assert e.entities == {"driver": "Lando Norris", "driver2": "Daniel Ricciardo",
                          "constructor": "McLaren"}


def test_extract_range_and_ambiguous_surname():
    e = m1.extract_entities("How many wins did Hamilton have at Silverstone before 2020?")
    assert e.entities == {"circuit": "Silverstone Circuit", "year_from": 1950, "year_to": 2019}
    assert set(e.ambiguous["driver"]) == {"Lewis Hamilton", "Duncan Hamilton"}


def test_extract_full_name_is_not_ambiguous():
    e = m1.extract_entities("How many podiums did Lewis Hamilton get in 2019?")
    assert e.entities == {"driver": "Lewis Hamilton", "season": 2019} and not e.ambiguous


@pytest.mark.parametrize("q, grid", [
    ("Predict Norris at the 2024 Miami Grand Prix from P3", 3),
    ("Can Leclerc finish on the podium at the 2024 Monaco Grand Prix starting 5th?", 5),
    ("Will Leclerc get a podium at the 2024 Monaco Grand Prix if he starts on pole?", 1),
])
def test_extract_grid(q, grid):
    assert m1.extract_entities(q).entities["grid_position"] == grid


def test_full_flow_with_member1(tmp_path, monkeypatch):
    monkeypatch.setattr(adapters, "classify_intent", m1.classify_intent)
    monkeypatch.setattr(adapters, "extract_entities", m1.extract_entities)
    state, logger = SessionState(), TurnLogger(tmp_path / "t.jsonl")
    models = ["stub/llama-3.1-8b", "stub/llama-3.3-70b"]

    r = handle_message(state, "How many wins did Hamilton have at Silverstone before 2020?", models, logger)[-1]
    assert r["type"] == "clarification" and "Lewis Hamilton" in r["options"]
    r = handle_message(state, "Lewis", models, logger)[-1]
    assert r["type"] == "answer"
    assert r["trace"]["entities"]["driver"] == "Lewis Hamilton"
    assert r["trace"]["graph"]["nodes"]                       # graph-shaped result

    r = handle_message(state, "What's the weather in Cairo today?", models, logger)[-1]
    assert r["type"] == "refusal"
    assert state.cache.entities["driver"] == "Lewis Hamilton"  # not cleared

    r = handle_message(state, "Who won the German Grand Prix?", models, logger)[-1]
    assert r["type"] == "clarification" and r["content"] == "Which year?"
    r = handle_message(state, "2019", models, logger)[-1]
    assert r["type"] == "answer"
    assert r["trace"]["params"] == {"race": "German Grand Prix", "season": 2019}
    # improvement #22: the answer shows only what the query used, not the cached driver
    assert r["trace"]["used"] == {"race": "German Grand Prix", "season": 2019}
    assert r["trace"]["entities"]["driver"] == "Lewis Hamilton"   # still in the cache
