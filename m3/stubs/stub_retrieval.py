"""STUB for Member 2 (Cypher templates + execution). FAKE DATA.

Returns realistic-looking parameterised Cypher and made-up rows for the 11
intents in INTENTS.md, so the UI, trace and logging work now. Relationship
names here are guesses: Daniel's real templates must use the Milestone 2
schema unchanged. Replace via pipeline/adapters.py.
"""
from __future__ import annotations

from pipeline.contracts import GraphData, RetrievalResult

TEMPLATES = {
    "driver_performance": """
MATCH (d:Driver {name: $driver})<-[:BY_DRIVER]-(res:Result)-[:IN_RACE]->(r:Race)
WHERE r.year >= $year_from AND r.year <= $year_to
RETURN d.name AS driver, sum(res.points) AS points,
       sum(CASE WHEN res.position = 1 THEN 1 ELSE 0 END) AS wins,
       sum(CASE WHEN res.position <= 3 THEN 1 ELSE 0 END) AS podiums, count(res) AS races""",
    "driver_performance@circuit": """
MATCH (d:Driver {name: $driver})<-[:BY_DRIVER]-(res:Result)-[:IN_RACE]->(r:Race)-[:HELD_AT]->(c:Circuit {name: $circuit})
WHERE r.year >= $year_from AND r.year <= $year_to AND res.position = 1
RETURN d, res, r, c
LIMIT 25""",
    "constructor_performance": """
MATCH (t:Constructor {name: $constructor})<-[:FOR_CONSTRUCTOR]-(res:Result)-[:IN_RACE]->(r:Race)
WHERE r.year >= $year_from AND r.year <= $year_to
RETURN t.name AS constructor, count(res) AS starts, sum(res.points) AS points,
       round(100.0 * sum(CASE WHEN res.position IS NOT NULL THEN 1 ELSE 0 END) / count(res), 1) AS finish_rate_pct""",
    "head_to_head": """
MATCH (a:Driver {name: $driver})<-[:BY_DRIVER]-(ra:Result)-[:IN_RACE]->(r:Race)<-[:IN_RACE]-(rb:Result)-[:BY_DRIVER]->(b:Driver {name: $driver2})
RETURN a.name AS driver, b.name AS driver2, count(r) AS shared_races,
       sum(CASE WHEN ra.position < rb.position THEN 1 ELSE 0 END) AS driver_ahead,
       sum(CASE WHEN rb.position < ra.position THEN 1 ELSE 0 END) AS driver2_ahead""",
    "race_circuit_facts": """
MATCH (r:Race {name: $race, year: $season})<-[:IN_RACE]-(res:Result)-[:BY_DRIVER]->(d:Driver)
WHERE res.position <= 3
RETURN res.position AS position, d.name AS driver
ORDER BY position LIMIT 3""",
    "qualifying_grid": """
MATCH (r:Race {name: $race, year: $season})<-[:IN_RACE]-(res:Result)-[:BY_DRIVER]->(d:Driver)
WHERE res.grid > 0 AND res.position IS NOT NULL
RETURN d.name AS driver, res.grid AS grid, res.position AS finish, res.grid - res.position AS places_gained
ORDER BY places_gained DESC LIMIT 5""",
    "pit_stops": """
MATCH (r:Race {name: $race, year: $season})<-[:IN_RACE]-(p:PitStop)-[:BY_DRIVER]->(d:Driver)
RETURN d.name AS driver, p.lap AS lap, p.duration_s AS duration_s
ORDER BY duration_s ASC LIMIT 3""",
    "season_history": """
MATCH (r:Race {year: $season})<-[:IN_RACE]-(res:Result)-[:BY_DRIVER]->(d:Driver)
RETURN d.name AS driver, sum(res.points) AS points
ORDER BY points DESC LIMIT 1""",
    "retirements": """
MATCH (res:Result)-[:HAS_STATUS]->(s:Status), (res)-[:IN_RACE]->(r:Race)
WHERE r.year >= $year_from AND r.year <= $year_to AND res.position IS NULL
RETURN s.status AS reason, count(*) AS retirements
ORDER BY retirements DESC LIMIT 5""",
    "driver_profile": """
MATCH (d:Driver {name: $driver})
RETURN d.name AS driver, d.nationality AS nationality, d.dob AS date_of_birth
LIMIT 1""",
}


def _with_range(p: dict) -> dict:
    if "season" in p:
        p["year_from"] = p["year_to"] = p.pop("season")
    p.setdefault("year_from", 1950)
    p.setdefault("year_to", 2024)
    return p


def _driver_at_circuit(p):
    nodes = [{"id": "d1", "label": "Driver", "props": {"name": p["driver"]}},
             {"id": "c1", "label": "Circuit", "props": {"name": p["circuit"]}}]
    edges, rows = [], []
    for i, y in enumerate([2014, 2015, 2016, 2017]):
        rid, resid = f"r{i}", f"res{i}"
        nodes += [{"id": rid, "label": "Race", "props": {"name": "British Grand Prix", "year": y}},
                  {"id": resid, "label": "Result", "props": {"position": 1}}]
        edges += [{"source": resid, "target": "d1", "type": "BY_DRIVER"},
                  {"source": resid, "target": rid, "type": "IN_RACE"},
                  {"source": rid, "target": "c1", "type": "HELD_AT"}]
        rows.append({"race": "British Grand Prix", "year": y, "position": 1})
    return rows, GraphData(nodes=nodes, edges=edges)


def run_template(intent: str, params: dict) -> RetrievalResult:
    p, graph, template = dict(params), None, intent
    season = p.get("season")
    if intent == "driver_performance":
        if p.get("circuit"):
            template = "driver_performance@circuit"
            p = _with_range(p)
            rows, graph = _driver_at_circuit(p)
        else:
            p = _with_range(p)
            rows = [] if p["year_to"] < 1950 else [
                {"driver": p["driver"], "points": 187.0, "wins": 2, "podiums": 7, "races": 21}]
    elif intent == "constructor_performance":
        p = _with_range(p)
        rows = [{"constructor": p["constructor"], "starts": 304, "points": 1240.0, "finish_rate_pct": 86.2}]
    elif intent == "head_to_head":
        rows = [{"driver": p["driver"], "driver2": p["driver2"], "shared_races": 42,
                 "driver_ahead": 27, "driver2_ahead": 15}]
    elif intent == "race_circuit_facts":
        rows = [{"position": 1, "driver": "Max Verstappen"}, {"position": 2, "driver": "Sebastian Vettel"},
                {"position": 3, "driver": "Daniil Kvyat"}]
    elif intent == "qualifying_grid":
        rows = [] if season and season < 1994 else [
            {"driver": "Lando Norris", "grid": 14, "finish": 6, "places_gained": 8}]
    elif intent == "pit_stops":
        rows = [] if season and season < 2011 else [{"driver": "Lando Norris", "lap": 18, "duration_s": 2.1}]
    elif intent == "season_history":
        rows = [{"driver": "Max Verstappen", "points": 575}]
    elif intent == "retirements":
        p = _with_range(p)
        rows = [{"reason": "Engine", "retirements": 14}, {"reason": "Collision", "retirements": 9}]
    elif intent == "driver_profile":
        rows = [{"driver": p["driver"], "nationality": "British", "date_of_birth": "1985-01-07"}]
    else:
        rows = []
    return RetrievalResult(template=template, cypher=TEMPLATES.get(template, "").strip(),
                           params=p, rows=rows, graph=graph)
