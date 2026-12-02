"""Bridge to Member 1's code (names.py, preprocess.py, classify_rules.py,
classify_embed.py in m3/), converted to the integration contracts.

classify_intent(): Salma's deployed pipeline, exactly as in run_trial.py:
    1. preprocess.mentions_f1() -> no F1 name and no F1 word = out of scope
       (the brief's "not by similarity alone" check)
    2. preprocess.replace_names()   -> "How did [driver] do in [year]?"
    3. classify_rules() (default)  or  classify_embed()  -> intent or "unsure"
    Choose with the env var F1_CLASSIFIER = "rules" (default) | "embed".

extract_entities(): INTERIM. Member 1's entity extraction (Part B) is not
written yet. This turns replace_names()'s "found" list into the Extraction
contract so the app works end to end now. When Salma's extractor is ready,
point pipeline/adapters.py at it (same return type) and delete this function.
"""
from __future__ import annotations

import functools
import os
import re

from pipeline.contracts import Extraction, IntentResult
from pipeline.intents import OUT_OF_SCOPE

CLASSIFIER = os.environ.get("F1_CLASSIFIER", "rules")   # "rules" | "embed"
KIND_TO_SLOT = {"DRIVER": "driver", "TEAM": "constructor", "CIRCUIT": "circuit", "RACE": "race"}


# ---------------------------------------------------------------- loading
def data_available() -> bool:
    """True when the CSVs Member 1's name lists are built from are present."""
    try:
        import names
        return (names.DATA / "drivers.csv").exists()
    except Exception:
        return False


@functools.lru_cache(maxsize=1)
def _names():
    from names import load_names
    return load_names()


@functools.lru_cache(maxsize=1)
def _embed_clf():
    from classify_embed import build
    from examples import load_examples
    from preprocess import replace_names
    names = _names()
    replaced = {i: [replace_names(q, names)[0] for q in qs] for i, qs in load_examples().items()}
    return build(replaced)


def warm_up() -> None:
    """Load name lists (and the embedding model) once at app start."""
    _names()
    if CLASSIFIER == "embed":
        _embed_clf()


# ---------------------------------------------------------------- intent
def classify_intent(message: str) -> IntentResult:
    from preprocess import mentions_f1, replace_names
    names = _names()
    if not mentions_f1(message, names):
        return IntentResult(label=OUT_OF_SCOPE, score=1.0, unsure=False, method="f1-check")
    replaced, _ = replace_names(message, names)

    if CLASSIFIER == "embed":
        from classify_embed import UNSURE, classify_embed
        label, ranked = classify_embed(replaced, _embed_clf())
        score = float(ranked[0][1])
        # mentions_f1 passed, so an out_of_scope guess here would come from
        # similarity alone, which the brief forbids -> ask to rephrase instead.
        if label in (UNSURE, OUT_OF_SCOPE):
            return IntentResult(label=None, score=score, unsure=True, method="embed+replace")
        return IntentResult(label=label, score=score, unsure=False, method="embed+replace")

    from classify_rules import UNSURE, classify_rules, scores_rules
    label = classify_rules(replaced)
    top_score = float(scores_rules(replaced)[0][1])
    if label == UNSURE:
        return IntentResult(label=None, score=top_score, unsure=True, method="rules+replace")
    return IntentResult(label=label, score=top_score, unsure=False, method="rules+replace")


# ---------------------------------------------------------------- entities (interim)
_RANGE = re.compile(r"\b(?:between|from)\s+(\d{4})\s+(?:and|to|-)\s+(\d{4})\b|\b(\d{4})\s*[-–]\s*(\d{4})\b")
_BEFORE = re.compile(r"\b(?:before|until|up to)\s+(\d{4})\b")
_SINCE = re.compile(r"\b(?:since|after|from)\s+(\d{4})\b")
_GRID = [
    (re.compile(r"\b(?:on|from) (?:the )?pole\b"), lambda m: 1),
    (re.compile(r"\bp(\d{1,2})\b"), lambda m: int(m.group(1))),
    (re.compile(r"\b(?:start(?:s|ed|ing)?|qualif\w*|from)\s+(?:in\s+|from\s+)?(\d{1,2})(?:st|nd|rd|th)\b"),
     lambda m: int(m.group(1))),
    (re.compile(r"\bgrid (?:position |slot )?(\d{1,2})\b"), lambda m: int(m.group(1))),
]


def _position(text: str, key: str) -> int:
    m = re.search(r"\b" + re.escape(key) + r"\b", text)
    return m.start() if m else len(text)


def extract_entities(message: str) -> Extraction:
    from names import plain
    from preprocess import replace_names
    text = plain(message)
    _, found = replace_names(message, _names())

    ents, amb = {}, {}

    # ---- years: range / before / since / single season
    years = [int(y) for k, y, _ in found if k == "YEAR"]
    if (r := _RANGE.search(text)):
        a, b = [int(x) for x in r.groups() if x]
        ents["year_from"], ents["year_to"] = min(a, b), max(a, b)
    elif (b := _BEFORE.search(text)):
        ents["year_from"], ents["year_to"] = 1950, int(b.group(1)) - 1
    elif (s := _SINCE.search(text)):
        ents["year_from"], ents["year_to"] = int(s.group(1)), 2100
    elif len(set(years)) == 1:
        ents["season"] = years[0]
    elif len(set(years)) > 1:
        ents["year_from"], ents["year_to"] = min(years), max(years)

    # ---- names, in the order they appear in the message
    items = sorted((f for f in found if f[0] != "YEAR"), key=lambda f: _position(text, f[1]))
    driver_slots = ["driver", "driver2"]
    for kind, key, values in items:
        values = list(dict.fromkeys(values))
        if kind == "DRIVER":
            if len(values) == 1 and values[0] in (ents.get("driver"), ents.get("driver2")):
                continue  # same driver named twice ("Lewis Hamilton ... Hamilton")
            if not driver_slots:
                continue
            slot = driver_slots.pop(0)
        else:
            slot = KIND_TO_SLOT[kind]
            if slot in ents or slot in amb:
                continue
        if len(values) == 1:
            ents[slot] = values[0]
        else:
            amb[slot] = values  # e.g. "schumacher" -> Michael, Ralf, Mick: ask back

    # ---- pre-race values for the prediction form
    for rx, value in _GRID:
        if (m := rx.search(text)):
            ents["grid_position"] = value(m)
            break

    return Extraction(entities=ents, ambiguous=amb)
