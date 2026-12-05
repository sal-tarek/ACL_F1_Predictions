"""Smoke tests of the Streamlit UI using streamlit.testing (headless)."""
import os

from streamlit.testing.v1 import AppTest

APP = os.path.join(os.path.dirname(__file__), "..", "app.py")


def test_chat_flow_renders(tmp_path, monkeypatch):
    monkeypatch.setenv("F1_LOG_PATH", str(tmp_path / "t.jsonl"))
    at = AppTest.from_file(APP, default_timeout=30).run()
    assert not at.exception
    at.chat_input[0].set_value("How many points did Hamilton score in 2019?").run()
    assert not at.exception
    at.chat_input[0].set_value("And in 2020?").run()
    assert not at.exception
    s = at.session_state["session"]
    assert s.cache.entities["season"] == 2020
    at.chat_input[0].set_value("How many wins did Hamilton have at Silverstone before 2020?").run()
    assert not at.exception            # graph trace rendering path


def test_route_to_prediction_and_validate(tmp_path, monkeypatch):
    monkeypatch.setenv("F1_LOG_PATH", str(tmp_path / "t.jsonl"))
    at = AppTest.from_file(APP, default_timeout=30).run()
    at.chat_input[0].set_value("Predict Norris at the 2024 Miami Grand Prix from P3").run()
    assert not at.exception
    assert at.session_state["view"].endswith("Podium prediction")
    assert at.session_state["pred_values"]["grid_clean"] == 3            # chat "from P3" beats the data value
    predict = [b for b in at.button if "Predict" in b.label][0]
    predict.click().run()
    assert not at.exception
    out = at.session_state["pred_output"]
    assert "result" in out and out["result"].actual_finish == 1

    # out-of-range value -> refused, no probability
    grid = [n for n in at.number_input if "grid" in n.label.lower()][0]
    grid.set_value(40).run()
    [b for b in at.button if "Predict" in b.label][0].click().run()
    assert at.session_state["pred_output"].get("errors")
    assert not at.exception
