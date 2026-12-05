"""End-to-end tests of session state + integration (run: pytest -q).

They use the stubs, so they test YOUR part (cache, follow-ups, clarification,
routing, fallbacks, logging) independently of the teammates' modules.
"""
import pytest

from pipeline.integration import handle_message, direct_reading
from pipeline.logger import TurnLogger, REQUIRED_FIELDS
from pipeline.session import SessionState, EntityCache, looks_like_followup
from pipeline.features import validate_features, default_values

MODELS = ["stub/llama-3.1-8b", "stub/llama-3.3-70b"]


@pytest.fixture
def env(tmp_path):
    return SessionState(), TurnLogger(tmp_path / "turns.jsonl")


def ask(env, msg, models=MODELS):
    state, logger = env
    return handle_message(state, msg, models, logger)[-1]


# ---------------------------------------------------------------- cache rules
def test_spec_followup_sequence(env):
    state, _ = env
    r = ask(env, "How many points did Hamilton score in 2019?")
    assert r["type"] == "answer"
    assert state.cache.entities == {"driver": "Lewis Hamilton", "season": 2019}

    r = ask(env, "And in 2020?")                       # keeps driver, replaces season
    assert r["type"] == "answer"
    assert r["trace"]["intent"] == "driver_performance"
    assert r["trace"]["intent_info"]["source"] == "cache (follow-up)"
    assert r["trace"]["entities"] == {"driver": "Lewis Hamilton", "season": 2020}
    assert r["trace"]["provenance"] == {"driver": "cache", "season": "message"}

    r = ask(env, "What about Norris?")                 # keeps season, replaces driver
    assert r["trace"]["entities"] == {"driver": "Lando Norris", "season": 2020}

    r = ask(env, "What is the capital of France?")     # out of domain: refusal, no trace
    assert r["type"] == "refusal" and "trace" not in r
    assert state.cache.entities == {"driver": "Lando Norris", "season": 2020}  # NOT cleared
    assert state.cache.intent == "driver_performance"

    r = ask(env, "2021?")                              # reuses cached driver
    assert r["trace"]["entities"] == {"driver": "Lando Norris", "season": 2021}

    r = ask(env, "How many points did he score in 2019?")
    assert r["trace"]["entities"] == {"driver": "Lando Norris", "season": 2019}


def test_new_question_does_not_reuse_cached_slots(env):
    """Brief 1.b: only a follow-up reuses the cache; a new question uses what it names."""
    state, _ = env
    ask(env, "How many wins did Lewis Hamilton have at Silverstone before 2020?")
    assert state.cache.entities.get("circuit")
    r = ask(env, "How many podiums did Charles Leclerc get in 2022?")
    assert r["trace"]["params"]["driver"] == "Charles Leclerc"
    assert "circuit" not in r["trace"]["params"]           # no stale Silverstone
    assert state.cache.entities.get("circuit")          # still kept for a later follow-up
    r = ask(env, "And at Silverstone?")                  # a follow-up DOES reuse the cache
    assert r["trace"]["params"]["driver"] == "Charles Leclerc"


def test_range_replaced_by_single_season(env):
    r = ask(env, "How reliable was Williams between 2014 and 2021?")
    assert r["trace"]["params"] == {"constructor": "Williams", "year_from": 2014, "year_to": 2021}
    r = ask(env, "And in 2020?")
    assert r["trace"]["entities"] == {"constructor": "Williams", "season": 2020}


def test_merge_does_not_mutate_cache():
    c = EntityCache(entities={"driver": "Lewis Hamilton", "season": 2019})
    merged, prov = c.merge({"season": 2020})
    assert c.entities["season"] == 2019 and merged["season"] == 2020
    assert prov == {"driver": "cache", "season": "message"}


def test_followup_detection():
    assert looks_like_followup("And in 2020?", {"season": 2020})
    assert looks_like_followup("What about Norris?", {"driver": "Lando Norris"})
    assert looks_like_followup("2021?", {"season": 2021})
    assert looks_like_followup("How many points did he score?", {})
    assert not looks_like_followup("What is the capital of France?", {})


# ------------------------------------------------------------- clarification
def test_ambiguous_driver_then_answer(env):
    state, _ = env
    r = ask(env, "How many wins did Schumacher have in 2004?")
    assert r["type"] == "clarification" and len(r["options"]) == 3
    assert state.pending is not None and "driver" not in state.cache.entities
    r = ask(env, "Michael")
    assert r["type"] == "answer"
    assert r["trace"]["entities"]["driver"] == "Michael Schumacher"
    assert r["trace"]["provenance"]["driver"] == "clarification"
    assert state.pending is None


def test_ambiguous_answer_by_number(env):
    ask(env, "How many wins did Schumacher have in 2004?")
    r = ask(env, "3")
    assert r["trace"]["entities"]["driver"] == "Mick Schumacher"


def test_ambiguous_does_not_reuse_cached_driver(env):
    ask(env, "How many points did Hamilton score in 2019?")
    r = ask(env, "How many wins did Schumacher have in 2004?")
    assert r["type"] == "clarification"


def test_missing_entity_then_answer(env):
    r = ask(env, "Who won the race?")
    assert r["type"] == "clarification" and "Grand Prix" in r["content"]
    r = ask(env, "The 2019 German Grand Prix")
    assert r["type"] == "answer"
    assert r["trace"]["params"] == {"race": "German Grand Prix", "season": 2019}


def test_unrelated_reply_to_clarification_is_new_question(env):
    state, _ = env
    ask(env, "Who won the race?")
    r = ask(env, "How many points did Hamilton score in 2019?")
    assert r["type"] == "answer" and state.pending is None


def test_unclear_message_asks_to_rephrase(env):
    r = ask(env, "Tell me something about the circuit")
    assert r["type"] == "clarification"


# ----------------------------------------------------- empty / failure paths
def test_empty_result_no_llm(env):
    state, logger = env
    r = ask(env, "What was the fastest pit stop at the 2005 Monaco Grand Prix?")
    assert r["type"] == "no_data"
    assert not any(rec["event"] == "answer" for rec in logger.read_all())


def test_api_failure_shows_fallback(env):
    r = ask(env, "How many points did Hamilton score in 2019?",
            models=["stub/llama-3.1-8b", "stub/always-fails"])
    ok, bad = r["answers"]
    assert not ok["error"] and bad["error"]
    assert bad["text"] == direct_reading(r["trace"]["rows"])
    assert "points: 187.0" in bad["text"]


# ------------------------------------------------------------- prediction
def test_podium_routing_prefill(env):
    r = ask(env, "Predict Norris at the 2024 Miami Grand Prix from P3")
    assert r["type"] == "route_prediction"
    assert r["prefill"] == {"driver": "Lando Norris", "race": "Miami Grand Prix",
                            "season": 2024, "grid_position": 3}


def test_feature_validation():
    ok, errs = validate_features(default_values())
    assert not errs
    bad = {**default_values(), "grid_position": 30, "driver_podiums_last5": None,
           "driver_points_before": "abc", "driver_avg_finish_last5": 2.5}
    clean, errs = validate_features(bad)
    assert len(errs) == 3
    assert any("outside the valid range" in e for e in errs)
    assert any("missing" in e for e in errs)
    _, errs = validate_features({**default_values(), "grid_position": 3.5})
    assert any("whole number" in e for e in errs)


# ----------------------------------------------------------------- logging
def test_every_turn_logged_with_required_fields(env):
    state, logger = env
    ask(env, "How many points did Hamilton score in 2019?")
    ask(env, "What is the capital of France?")
    recs = logger.read_all()
    answers = [r for r in recs if r["event"] == "answer"]
    assert len(answers) == 2                        # one per model
    for rec in answers:
        for f in REQUIRED_FIELDS:
            assert rec[f] is not None, f
    assert any(r["event"] == "refusal" for r in recs)


def test_place_group_race_replaces_cached_circuit():
    c = EntityCache(entities={"driver": "Lewis Hamilton", "circuit": "Silverstone Circuit"})
    merged, _ = c.merge({"race": "German Grand Prix", "season": 2019})
    assert "circuit" not in merged and merged["race"] == "German Grand Prix"
    c.commit(merged, "race_circuit_facts", 2)
    assert "circuit" not in c.entities and c.entities["driver"] == "Lewis Hamilton"
