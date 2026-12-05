"""run_template(intent, params): pick the template from the slots present, run it.

params are the slots Member 1's extractor filled (canonical names, years).
Every graph intent has a real template; a slot mix no template covers returns
no rows, so the app says "no data" instead of guessing.
"""
from __future__ import annotations

from pipeline.contracts import RetrievalResult

from . import db
from .templates import TEMPLATES, NOT_STARTED, DATA_FIRST, ENGINE_FAILURES, MAX_STOP_MS

OPEN_END = 2100
ONE_RACE = {"race_results", "race_grid", "race_pitstops"}     # these read $season


def _time(params: dict) -> tuple[int, int]:
    """season -> (season, season); a range -> as given; nothing -> every season."""
    if params.get("season") is not None:
        return int(params["season"]), int(params["season"])
    yf = params.get("year_from")
    yt = params.get("year_to")
    return (int(yf) if yf is not None else DATA_FIRST,
            int(yt) if yt is not None else OPEN_END)


def _one_race(params: dict) -> bool:
    """A race name, or a circuit with one season, points at a single race."""
    one_season = params.get("season") is not None or (
        params.get("year_from") is not None and params.get("year_from") == params.get("year_to"))
    return bool(params.get("race")) or bool(params.get("circuit") and one_season)


def _choose(intent: str, params: dict) -> str | None:
    if intent == "driver_performance":
        return "driver_totals"
    if intent == "constructor_performance":
        return "constructor_totals"
    if intent == "head_to_head":
        return "h2h_compare"
    if intent == "race_circuit_facts":
        return "race_results" if _one_race(params) else "circuit_history"
    if intent == "qualifying_grid":
        if _one_race(params):
            return "race_grid"
        if params.get("driver"):
            return "driver_quali_totals"
        return "season_records"                  # "most poles at Monaco / in 2019" -> top 5 poles
    if intent == "pit_stops":
        return "race_pitstops" if _one_race(params) else "season_pitstops"
    if intent == "season_history":
        return "season_records"
    if intent == "retirements":
        return "retirements"
    if intent == "driver_profile":
        return "driver_profile"
    return None


def run_template(intent: str, params: dict) -> RetrievalResult:
    name = _choose(intent, params)
    if name is None:
        return RetrievalResult(template="none", cypher="", params=dict(params), rows=[],
                               scope=f"No graph template answers the intent '{intent}'.")
    t = TEMPLATES[name]
    year_from, year_to = _time(params)
    qp = {slot: params.get(slot) for slot in t.slots}
    qp.update(year_from=year_from, year_to=year_to, not_started=NOT_STARTED,
              engine_failures=ENGINE_FAILURES, max_stop_ms=MAX_STOP_MS)
    if name in ONE_RACE:
        qp["season"] = year_from                  # one race = one season
    # "Which drivers changed teams between 2020 and 2021?": two explicit years
    explicit_range = (params.get("season") is None and params.get("year_from") is not None
                      and params.get("year_to") is not None and year_from < year_to)
    qp["change_from"] = year_from if explicit_range else None
    qp["change_to"] = year_to if explicit_range else None
    used = t.cypher + (t.graph_cypher or "")
    qp = {k: v for k, v in qp.items() if f"${k}" in used}   # the trace shows only what the query reads
    rows = db.run(t.cypher, qp)
    graph = db.run_graph(t.graph_cypher, qp) if (t.graph_cypher and rows) else None
    return RetrievalResult(template=name, cypher=t.cypher.strip(), params=qp,
                           rows=rows, graph=graph, scope=t.scope(qp))
