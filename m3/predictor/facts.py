"""Member 2: pre-race facts from the knowledge graph for the prediction explanation.

Brief rule: graph facts in the explanation come ONLY from races dated strictly
before the scored race (no leakage). Every query below filters r.date < $cutoff,
where $cutoff is the scored race's date. A race that is not in the graph (a future
race) has no date: every race in the graph is then before it (cutoff 2100-01-01),
and its circuit is the circuit of the latest race with the same name.

Same Milestone 2 schema and conventions as the retrieval templates: parameters only,
a start = every entry except NOT_STARTED, finished = Finished or "+N Laps".
"""
from __future__ import annotations

import os

FACTS_CYPHER = """
OPTIONAL MATCH (sr:Race {name: $race, year: $season})-[:AT_CIRCUIT]->(sc:Circuit)
CALL () {
  OPTIONAL MATCH (x:Race {name: $race})-[:AT_CIRCUIT]->(xc:Circuit)
  WITH xc ORDER BY x.date DESC LIMIT 1
  RETURN xc
}
WITH coalesce(sr.date, date('2100-01-01')) AS cutoff, coalesce(sc, xc) AS c, sr IS NOT NULL AS race_in_graph
MATCH (d:Driver) WHERE d.forename + ' ' + d.surname = $driver
CALL (d, c, cutoff) {
  OPTIONAL MATCH (d)<-[:BY_DRIVER]-(res:Result)-[:FOR_RACE]->(r:Race)-[:AT_CIRCUIT]->(c),
                 (res)-[:HAS_STATUS]->(s:Status)
  WHERE r.date < cutoff AND NOT s.status IN $not_started
  RETURN count(DISTINCT r) AS circuit_starts,
         count(DISTINCT CASE WHEN res.position = 1 THEN r END) AS circuit_wins,
         count(DISTINCT CASE WHEN res.position <= 3 THEN r END) AS circuit_podiums,
         min(res.position) AS circuit_best, max(r.date) AS circuit_latest
}
CALL (d, cutoff) {
  OPTIONAL MATCH (d)<-[:BY_DRIVER]-(res:Result)-[:FOR_RACE]->(r:Race), (res)-[:HAS_STATUS]->(s:Status)
  WHERE r.date < cutoff AND NOT s.status IN $not_started
  WITH r, res, s ORDER BY r.date DESC, res.positionOrder LIMIT 5
  RETURN collect(r.name + ' ' + toString(r.year) + ': '
                 + CASE WHEN res.position IS NULL THEN 'no classified finish (' + s.status + ')'
                        ELSE 'P' + toString(res.position) END) AS last5,
         max(r.date) AS last5_latest
}
CALL (d, cutoff) {
  OPTIONAL MATCH (d)<-[:BY_DRIVER]-(res:Result)-[:FOR_RACE]->(r:Race), (res)-[:HAS_STATUS]->(s:Status)
  WHERE r.date < cutoff AND NOT s.status IN $not_started
  RETURN count(DISTINCT r) AS career_starts,
         count(DISTINCT CASE WHEN res.position = 1 THEN r END) AS career_wins,
         count(DISTINCT CASE WHEN res.position <= 3 THEN r END) AS career_podiums,
         max(r.date) AS career_latest
}
CALL (d, cutoff) {
  OPTIONAL MATCH (d)<-[:BY_DRIVER]-(res:Result)-[:FOR_RACE]->(r:Race), (res)-[:FOR_CONSTRUCTOR]->(t:Constructor)
  WHERE r.date < cutoff
  WITH t ORDER BY r.date DESC LIMIT 1
  RETURN t.constructor_name AS recent_team
}
WITH cutoff, c, race_in_graph, circuit_starts, circuit_wins, circuit_podiums, circuit_best,
     circuit_latest, last5, last5_latest, career_starts, career_wins, career_podiums,
     career_latest, coalesce($constructor, recent_team) AS team
CALL (team, cutoff) {
  OPTIONAL MATCH (t:Constructor {constructor_name: team})<-[:FOR_CONSTRUCTOR]-(:Result)-[:FOR_RACE]->(r:Race)
  WHERE r.date < cutoff
  WITH DISTINCT t, r ORDER BY r.date DESC LIMIT 20
  OPTIONAL MATCH (t)<-[:FOR_CONSTRUCTOR]-(res:Result)-[:FOR_RACE]->(r), (res)-[:HAS_STATUS]->(s:Status)
  RETURN count(DISTINCT r) AS team_races, count(res) AS team_entries,
         sum(CASE WHEN s.status = 'Finished' OR s.status STARTS WITH '+' THEN 1 ELSE 0 END) AS team_finished,
         count(CASE WHEN res.position <= 3 THEN 1 END) AS team_podiums,
         max(r.date) AS team_latest
}
RETURN toString(cutoff) AS cutoff, race_in_graph, c.circuit_name AS circuit,
       circuit_starts, circuit_wins, circuit_podiums, circuit_best, toString(circuit_latest) AS circuit_latest,
       last5, toString(last5_latest) AS last5_latest,
       career_starts, career_wins, career_podiums, toString(career_latest) AS career_latest,
       team, team_races, team_entries, team_finished, team_podiums, toString(team_latest) AS team_latest
LIMIT 1
"""


def _n(k: int, word: str) -> str:
    return f"{k} {word}" if k == 1 else f"{k} {word}s"


def _query(context: dict) -> dict | None:
    from retrieval import db
    from retrieval.templates import NOT_STARTED
    if not (context.get("driver") and context.get("race") and context.get("season")):
        return None
    rows = db.run(FACTS_CYPHER, {"driver": context["driver"], "race": context["race"],
                                 "season": int(context["season"]),
                                 "constructor": context.get("constructor") or None,
                                 "not_started": NOT_STARTED})
    return rows[0] if rows else None


def pre_race_facts_detail(context: dict) -> dict | None:
    """The facts plus, for each, the date of the latest race it read (for the leakage test)."""
    q = _query(context)
    if q is None:
        return None
    d = context["driver"]
    facts = []
    if q["career_starts"]:
        facts.append({"text": f"Before this race, {d} had {_n(q['career_starts'], 'Grand Prix start')}, "
                              f"{_n(q['career_wins'], 'win')} and {_n(q['career_podiums'], 'podium')}.",
                      "latest": q["career_latest"]})
    else:
        facts.append({"text": f"This is {d}'s first Grand Prix start in the graph.", "latest": None})
    if q["circuit"] and q["circuit_starts"]:
        best = f"best finish P{q['circuit_best']}" if q["circuit_best"] else "no classified finish"
        facts.append({"text": f"At {q['circuit']} before this race: {_n(q['circuit_starts'], 'start')}, "
                              f"{_n(q['circuit_wins'], 'win')}, {_n(q['circuit_podiums'], 'podium')}, {best}.",
                      "latest": q["circuit_latest"]})
    elif q["circuit"]:
        facts.append({"text": f"{d} had not started a race at {q['circuit']} before.", "latest": None})
    if q["last5"]:
        facts.append({"text": f"{d}'s last {len(q['last5'])} starts before this race: "
                              + "; ".join(q["last5"]) + ".", "latest": q["last5_latest"]})
    if q["team"] and q["team_entries"]:
        rate = q["team_finished"] / q["team_entries"]
        facts.append({"text": f"{q['team']} in its last {q['team_races']} races before this one: "
                              f"{q['team_finished']} of {q['team_entries']} cars finished ({rate:.0%}), "
                              f"{_n(q['team_podiums'], 'podium finish')}.".replace("finishs", "finishes"),
                      "latest": q["team_latest"]})
    return {"cutoff": q["cutoff"], "race_in_graph": q["race_in_graph"], "facts": facts}


def pre_race_facts(context: dict) -> list[str]:
    """Plain sentences for PredictionResult.graph_facts; [] when the graph is not reachable
    or switched off (F1_RETRIEVAL=stub, the same switch as the retrieval templates)."""
    if os.environ.get("F1_RETRIEVAL", "auto") == "stub":
        return []
    try:
        detail = pre_race_facts_detail(context)
    except Exception:                       # Neo4j down: the prediction still works, without facts
        return []
    return [f["text"] for f in detail["facts"]] if detail else []
