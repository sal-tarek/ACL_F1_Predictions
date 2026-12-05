"""Member 2, step 6: the season settles ambiguous names (retrieval/narrow.py)."""
import pytest

from pipeline import adapters as A
from pipeline.contracts import Extraction
from pipeline.integration import handle_message
from pipeline.logger import TurnLogger
from pipeline.session import SessionState
from retrieval import db
from retrieval.narrow import narrow_by_season

needs_graph = pytest.mark.skipif(not db.available(), reason="Neo4j not reachable")
ROSBERG = ["Nico Rosberg", "Keke Rosberg"]


@needs_graph
@pytest.mark.parametrize("ents,amb,want_ents,want_amb", [
    ({"season": 1982}, {"driver": ROSBERG}, {"driver": "Keke Rosberg"}, {}),
    ({"season": 2001}, {"driver": ["Ralf Schumacher", "Michael Schumacher", "Mick Schumacher"]},
     {}, {"driver": ["Ralf Schumacher", "Michael Schumacher"]}),          # narrowed, still two
    ({"season": 2008}, {"race": ["Brazilian Grand Prix", "São Paulo Grand Prix"]}, {"race": "Brazilian Grand Prix"}, {}),
    ({"season": 2022}, {"race": ["Brazilian Grand Prix", "São Paulo Grand Prix"]}, {"race": "São Paulo Grand Prix"}, {}),
    ({"year_from": 2014, "year_to": 2016}, {"driver": ["Lewis Hamilton", "Duncan Hamilton"], "driver2": ROSBERG},
     {"driver": "Lewis Hamilton", "driver2": "Nico Rosberg"}, {}),
    ({"season": 2020}, {"race": ["Brazilian Grand Prix", "São Paulo Grand Prix"]},
     {}, {"race": ["Brazilian Grand Prix", "São Paulo Grand Prix"]}),     # neither held in 2020: ask as before
    ({}, {"driver": ROSBERG}, {}, {"driver": ROSBERG}),                     # no year: unchanged
])
def test_the_season_settles_or_narrows(ents, amb, want_ents, want_amb):
    out = narrow_by_season(Extraction(entities=ents, ambiguous=amb))
    assert out.entities == {**ents, **want_ents} and out.ambiguous == want_amb


def test_graph_down_still_asks_back(monkeypatch, tmp_path):
    """narrow_by_season raising must not break the turn: the question back is asked as before."""
    def boom(ext):
        raise ConnectionError("down")
    monkeypatch.setattr(A, "narrow_by_season", boom)
    monkeypatch.setattr(A, "extract_entities",
                        lambda m: Extraction(entities={"season": 1982}, ambiguous={"driver": ROSBERG}))
    monkeypatch.setattr(A, "classify_intent", lambda m: __import__("pipeline.contracts", fromlist=["x"])
                        .IntentResult(label="driver_performance", score=3, unsure=False, method="rule"))
    out = handle_message(SessionState(), "How many points did Rosberg score in 1982?", ["stub/a"],
                         TurnLogger(tmp_path / "log.jsonl"))
    assert out[-1]["type"] == "clarification" and out[-1]["options"] == ROSBERG
