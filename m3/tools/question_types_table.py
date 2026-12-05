"""Member 2: the report's question-types table (brief section 6: "the table of intents, the
entities each one needs, one example phrasing, and the result of the matching template").

The result column is NOT typed: it is read from the graph by the matching template when this
script runs. Each example is also sent through the deployed pipeline (Member 1's NLU, the
integration layer), and the last column says whether the app answers it with that template today.

    ../.venv/Scripts/python tools/question_types_table.py        (from m3/, Neo4j running)
Writes report/question_types.md.
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

M3 = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(M3))
os.environ.setdefault("F1_RETRIEVAL", "graph")

import config                                              # noqa: E402
from pipeline import adapters as A                         # noqa: E402
from pipeline.integration import handle_message            # noqa: E402
from pipeline.intents import INTENTS                       # noqa: E402
from pipeline.logger import TurnLogger                     # noqa: E402
from pipeline.session import SessionState                  # noqa: E402
from retrieval import run_template                         # noqa: E402

OUT = M3 / "report" / "question_types.md"

# (intent, example, params the template receives, fields of the first row to show)
# Examples marked (brief) are the brief's own questions.
EXAMPLES = [
    ("driver_performance", "How many podiums did Leclerc get in 2022? (brief)",
     {"driver": "Charles Leclerc", "season": 2022}, ["podiums", "wins", "points", "starts"]),
    ("constructor_performance", "How reliable was Williams between 2014 and 2021? (brief)",
     {"constructor": "Williams", "year_from": 2014, "year_to": 2021}, ["reliability", "finished", "entries"]),
    ("head_to_head", "Who finished ahead more often, Norris or Ricciardo at McLaren? (brief)",
     {"driver": "Lando Norris", "driver2": "Daniel Ricciardo", "constructor": "McLaren"},
     ["shared_races", "finished_ahead_in_shared_races"]),
    ("race_circuit_facts", "Who won the 2019 German Grand Prix? (brief)",
     {"race": "German Grand Prix", "season": 2019}, None),
    ("qualifying_grid", "Which driver gained the most places from the grid at Monza in 2021? (brief)",
     {"circuit": "Autodromo Nazionale di Monza", "season": 2021}, ["race", "most_places_gained"]),
    ("pit_stops", "What was the fastest pit stop at the 2023 Qatar Grand Prix? (brief)",
     {"race": "Qatar Grand Prix", "season": 2023}, ["fastest_stops", "total_stops"]),
    ("season_history", "Which drivers changed teams between 2020 and 2021? (brief)",
     {"year_from": 2020, "year_to": 2021}, ["team_changes"]),
    ("retirements", "How many engine failures did Ferrari have in 2006?",
     {"constructor": "Ferrari", "season": 2006}, ["engine_failures", "retirements", "started_entries"]),
    ("driver_profile", "When did Kimi Räikkönen make his F1 debut?",
     {"driver": "Kimi Räikkönen"}, ["first_race", "first_race_date", "age_at_first_race"]),
]
OUT_OF_SCOPE = "How much does Hamilton earn per year?"
PREDICTION = ("Predict Norris at the 2024 Miami Grand Prix. (brief)",
              {"driver": "Lando Norris", "race": "Miami Grand Prix", "season": 2024})


def _entities(intent: str) -> str:
    if intent == "podium_prediction":
        return "driver; optional race + season, team, grid position (the form fills the rest)"
    spec = INTENTS[intent]
    if len(spec["required"]) == 1 and spec["required"][0].count("|") >= 3:      # retirements
        return "any one of driver, constructor, race, season or years"
    req = [r.replace("|", " or ") for r in spec["required"]]
    opt = [u for u in spec["uses"] if not any(u in r.split("|") for r in spec["required"])]
    opt = ["season or years" if u == "season" else u for u in opt if u not in ("year_from", "year_to")]
    return ", ".join(req) + (("; optional " if req else "optional ") + ", ".join(opt) if opt else "")


def _show(v) -> str:
    if isinstance(v, list):
        return "; ".join(str(x) for x in v[:3]) + (" …" if len(v) > 3 else "") if v else "none"
    return f"{v:.3f}".rstrip("0") if isinstance(v, float) and v < 1 else str(v)


def _result(r, fields) -> str:
    if not r.rows:
        return "no rows"
    if fields is None:                                     # one race: the podium
        top = [x for x in r.rows if str(x.get("finish")) in ("1", "2", "3")]
        return "; ".join(f"P{x['finish']} {x['driver']} ({x['team']})" for x in top)
    row = r.rows[0]
    if r.template == "h2h_compare":
        return "; ".join(f"{x['driver']}: ahead in {x['finished_ahead_in_shared_races']} of "
                         f"{x['shared_races']} shared races" for x in r.rows)
    return "; ".join(f"{f}: {_show(row.get(f))}" for f in fields)


def _deployed(question: str) -> tuple[str, str | None]:
    """What the app does with the question today: (outcome, template)."""
    with tempfile.TemporaryDirectory() as d:
        out = handle_message(SessionState(), question.replace(" (brief)", ""), ["stub/table"],
                             TurnLogger(Path(d) / "log.jsonl"))[-1]
    return out["type"], (out.get("trace") or {}).get("template")


def build() -> str:
    A.warm_up()
    lines = ["| # | Intent | Entities | Example question | Template | Result of the template (read from the graph) | App today |",
             "|---|---|---|---|---|---|---|"]
    for k, (intent, q, params, fields) in enumerate(EXAMPLES, 1):
        r = run_template(intent, params)
        kind, tpl = _deployed(q)
        ok = "✓" if kind == "answer" and tpl == r.template else f"✗ ({kind if kind != 'answer' else tpl})"
        lines.append(f"| {k} | `{intent}` | {_entities(intent)} | {q} | `{r.template}` | {_result(r, fields)} | {ok} |")
    kind, _ = _deployed(OUT_OF_SCOPE)
    lines.append(f"| 10 | `out_of_scope` | none | {OUT_OF_SCOPE} | none | \"{config.OUT_OF_SCOPE_TEXT[:60]}…\" "
                 f"| {'✓' if kind == 'refusal' else '✗ (' + kind + ')'} |")
    from predictor import model as PM
    q, ctx = PREDICTION
    feats = PM.known_race_features(ctx["driver"], ctx["race"], ctx["season"])
    ctx = {**ctx, "constructor": feats["constructor"]}
    p = PM.predict({f: feats[f] for f in PM.form_features()}, ctx)
    kind, _ = _deployed(q)
    lines.append(f"| 11 | `podium_prediction` | {_entities('podium_prediction')} | {q} | saved MS1 model (C-GB) | "
                 f"probability {p.probability:.1%} vs threshold {p.threshold:.1%}: {p.predicted_class}; model's pre-race rank "
                 f"{p.race_rank['rank']} of {p.race_rank['field']}; actual finish P{p.actual_finish} "
                 f"| {'✓' if kind == 'route_prediction' else '✗ (' + kind + ')'} |")
    return "\n".join(lines)


def main() -> None:
    table = build()
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text("# Question types and examples\n\n"
                   "Generated by `tools/question_types_table.py`: the result column is what the matching "
                   "template returns from the knowledge graph; \"App today\" sends the same question through "
                   "the deployed pipeline (✗ = the question is not yet routed to that template, see the error "
                   "analysis).\n\n" + table + "\n", encoding="utf-8")
    print(table)
    print(f"\nsaved {OUT.relative_to(M3)}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
