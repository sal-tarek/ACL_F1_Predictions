"""Member 2: runs the question-answering test set (eval/qa_test_set.json).

    run_gold(expect)  -> the GOLD rows: the expected template run on the graph NOW
                         (the brief: gold facts are what the correct template returns
                         at evaluation time, never numbers typed by hand)
    run_item(item)    -> plays the item's turns through the real pipeline
                         (pipeline.integration.handle_message, the same code as the app)
                         and checks every turn stage by stage

The first stage that goes wrong names the failure, in the brief's error-analysis order:
    intent  - wrong intent, or "please rephrase" / a refusal where an answer was due
    entity  - wrong or missing slots, an ambiguity not asked about, a needless question
    query   - right intent and slots, but the wrong template or other rows than the gold
The two LLM stages of the brief (the model misread the rows, hallucination) are scored
on the answers by Member 3; run_item returns every model's answer text for that.

Command line (from m3/, Neo4j running, ../data present):
    ../.venv/Scripts/python eval/qa_runner.py                      stub LLM: checks the pipeline only
    ../.venv/Scripts/python eval/qa_runner.py --models a b         real models (once Member 3's code is in)
    ../.venv/Scripts/python eval/qa_runner.py --no-narrow          the run before the season fix (report)
Writes eval/qa_last_run.json and logs every turn to logs/qa_eval.jsonl.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

M3 = Path(__file__).resolve().parents[1]
if str(M3) not in sys.path:
    sys.path.insert(0, str(M3))

import config                                              # noqa: E402
from pipeline import adapters as A                         # noqa: E402
from pipeline.integration import handle_message            # noqa: E402
from pipeline.logger import TurnLogger                     # noqa: E402
from pipeline.session import SessionState                  # noqa: E402

SET = M3 / "eval" / "qa_test_set.json"
OUT = M3 / "eval" / "qa_last_run.json"
LOG = M3 / "logs" / "qa_eval.jsonl"
STAGES = ("intent", "entity", "query")
STUB_MODELS = ("stub/qa-check",)


def load_items(path: Path = SET) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))["items"]


def _same(a, b) -> bool:
    return json.dumps(a, sort_keys=True, default=str) == json.dumps(b, sort_keys=True, default=str)


def run_gold(expect: dict):
    """The expected template on the graph, now. None for turns that expect no query."""
    if expect.get("outcome") not in ("answer", "no_data"):
        return None
    from retrieval import run_template                     # always the graph, never the stub
    return run_template(expect["intent"], expect["params"])


def _observe(out: dict) -> dict:
    """What the pipeline did on one turn (its last assistant message)."""
    kind = out.get("type")
    if kind == "clarification" and out.get("content") == config.REPHRASE_TEXT:
        kind = "rephrase"
    tr = out.get("trace") or {}
    return {"outcome": kind,
            "intent": "out_of_scope" if kind == "refusal" else tr.get("intent"),
            "params": tr.get("used"), "template": tr.get("template"),
            "rows": tr.get("rows"), "prefill": out.get("prefill"),
            "options": out.get("options"), "text": out.get("content"),
            "answers": out.get("answers")}


def _stage(expect: dict, got: dict, gold) -> str | None:
    """The first stage that went wrong on this turn, or None if the turn is right."""
    want = expect["outcome"]
    if want == "clarification":
        if got["outcome"] != "clarification":
            return "entity"                                # the ambiguity / missing slot was not asked
        missing = set(expect.get("options_include", [])) - set(got["options"] or [])
        extra = set(expect.get("options_exclude", [])) & set(got["options"] or [])
        return "entity" if missing or extra else None
    if want == "refusal":
        return None if got["outcome"] == "refusal" else "intent"
    if got["outcome"] in ("rephrase", "refusal") or got["intent"] != expect["intent"]:
        return "intent"
    if want == "route_prediction":
        return None if got["outcome"] == "route_prediction" and _same(got["prefill"], expect["prefill"]) else "entity"
    if got["outcome"] == "clarification" or not _same(got["params"], expect["params"]):
        return "entity"
    if got["template"] != expect["template"] or not _same(got["rows"], gold.rows):
        return "query"
    return None if got["outcome"] == want else "query"


def run_item(item: dict, models=STUB_MODELS, logger: TurnLogger | None = None) -> dict:
    """Play one conversation; every turn is checked against its 'expect'."""
    logger = logger or TurnLogger(LOG)
    state = SessionState(session_id=f"qa-{item['id']}")
    turns = []
    for t in item["turns"]:
        got = _observe(handle_message(state, t["user"], list(models), logger)[-1])
        if got["outcome"] == "clarification" and state.pending is not None:
            got["intent"] = state.pending.intent           # a question back carries no trace
        gold = run_gold(t["expect"])
        stage = _stage(t["expect"], got, gold)
        turns.append({"user": t["user"], "expect": t["expect"], "ok": stage is None, "stage": stage,
                      "got": {k: v for k, v in got.items() if k != "rows"},
                      "rows": len(got["rows"] or []), "gold_rows": None if gold is None else len(gold.rows)})
    first = next((x for x in turns if not x["ok"]), None)
    return {"id": item["id"], "category": item["category"], "question_type": item["question_type"],
            "ok": first is None, "stage": first and first["stage"],
            "failed_turn": first and first["user"], "turns": turns}


def run_all(models=STUB_MODELS, items=None) -> dict:
    logger = TurnLogger(LOG)
    results = [run_item(it, models, logger) for it in (items or load_items())]
    by_cat = Counter(r["category"] for r in results)
    ok_cat = Counter(r["category"] for r in results if r["ok"])
    return {"nlu": A.NLU_SOURCE, "retrieval": A.RETRIEVAL_SOURCE, "models": list(models),
            "passed": sum(r["ok"] for r in results), "items": len(results),
            "by_category": {c: f"{ok_cat[c]}/{n}" for c, n in by_cat.items()},
            "failures_by_stage": dict(Counter(r["stage"] for r in results if not r["ok"])),
            "results": results}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--models", nargs="+", default=list(STUB_MODELS))
    ap.add_argument("--only", nargs="+", help="item ids")
    ap.add_argument("--no-narrow", action="store_true",
                    help="switch off the season narrowing of ambiguous names (the 'before' run)")
    args = ap.parse_args()
    A.warm_up()
    if args.no_narrow:
        A.narrow_by_season = lambda ext: ext  # noqa: E731
    if not A.RETRIEVAL_SOURCE.startswith("graph"):
        sys.exit("Neo4j is not reachable: the gold rows need the graph.")
    items = [i for i in load_items() if not args.only or i["id"] in args.only]
    run = run_all(args.models, items)
    for r in run["results"]:
        mark = "ok  " if r["ok"] else f"FAIL {r['stage']:6}"
        why = "" if r["ok"] else f"  at '{r['failed_turn']}'"
        print(f"{r['id']:4} {mark} {r['category']:12} {r['question_type'][:58]}{why}")
    print(f"\n{run['passed']}/{run['items']} items pass | NLU {run['nlu']} | retrieval {run['retrieval']}")
    print("by category:", run["by_category"])
    print("failures by stage:", run["failures_by_stage"])
    run["narrowing"] = not args.no_narrow
    out = OUT.with_name("qa_before_narrowing.json") if args.no_narrow else OUT
    out.write_text(json.dumps(run, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    print(f"saved {out.relative_to(M3)}; turns logged to {LOG.relative_to(M3)}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
