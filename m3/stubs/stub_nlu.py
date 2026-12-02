"""STUB for Member 1 (intent classification + entity extraction).

Just enough keyword rules and a tiny name dictionary to exercise the
integration layer. Member 1 replaces this with the real classifiers and
extractor (wired in pipeline/adapters.py).
"""
from __future__ import annotations

import re

from pipeline.contracts import IntentResult, Extraction
from pipeline.intents import OUT_OF_SCOPE, PODIUM_PREDICTION

# ---------------------------------------------------------------- entities
DRIVERS = {
    "Lewis Hamilton": ["lewis hamilton", "hamilton"],
    "Lando Norris": ["lando norris", "norris"],
    "Charles Leclerc": ["charles leclerc", "leclerc"],
    "Daniel Ricciardo": ["daniel ricciardo", "ricciardo"],
    "Max Verstappen": ["max verstappen", "verstappen"],
    "Carlos Sainz": ["carlos sainz", "sainz"],
    "George Russell": ["george russell", "russell"],
    "Fernando Alonso": ["fernando alonso", "alonso"],
    "Sebastian Vettel": ["sebastian vettel", "vettel"],
    "Michael Schumacher": ["michael schumacher"],
    "Ralf Schumacher": ["ralf schumacher"],
    "Mick Schumacher": ["mick schumacher"],
}
AMBIGUOUS_SURNAMES = {
    "schumacher": ["Michael Schumacher", "Ralf Schumacher", "Mick Schumacher"],
}
CONSTRUCTORS = {
    "Red Bull": ["red bull racing", "red bull", "redbull"],
    "Mercedes": ["mercedes amg", "mercedes", "merc"],
    "Ferrari": ["ferrari"],
    "McLaren": ["mclaren"],
    "Williams": ["williams"],
    "Aston Martin": ["aston martin"],
    "Alpine": ["alpine"],
}
CIRCUITS = {
    "Silverstone Circuit": ["silverstone"],
    "Autodromo Nazionale di Monza": ["monza"],
    "Hockenheimring": ["hockenheim"],
    "Circuit de Monaco": ["monaco", "monte carlo"],
    "Miami International Autodrome": ["miami"],
    "Losail International Circuit": ["losail", "lusail"],
    "Circuit de Spa-Francorchamps": ["spa"],
}
_GP = re.compile(r"\b(?:the\s+)?(?:(\d{4})\s+)?([a-z]+(?:\s+[a-z]+)?)\s+(?:grand prix|gp)\b", re.I)
_RANGE = re.compile(r"\b(?:between|from)\s+(\d{4})\s+(?:and|to|-)\s+(\d{4})\b|\b(\d{4})\s*[-–]\s*(\d{4})\b", re.I)
_BEFORE = re.compile(r"\bbefore\s+(\d{4})\b", re.I)
_SINCE = re.compile(r"\b(?:since|after)\s+(\d{4})\b", re.I)
_YEAR = re.compile(r"\b(19[5-9]\d|20[0-4]\d)\b")
_GRID = re.compile(r"\b(?:from\s+|starting\s+(?:from\s+|in\s+)?)?(?:p|grid\s+|position\s+)(\d{1,2})\b", re.I)


def _find(text: str, table: dict) -> list:
    found = []
    for canon, aliases in table.items():
        for a in aliases:
            m = re.search(rf"\b{re.escape(a)}\b", text)
            if m:
                found.append((m.start(), canon, a))
                break
    found.sort()
    return found


def extract_entities(message: str) -> Extraction:
    text = message.lower()
    ents, amb = {}, {}

    # Races "2019 German Grand Prix" (removed from text before circuit matching)
    m = _GP.search(text)
    if m:
        name = m.group(2).strip()
        name = re.sub(r"^(the|at|in)\s+", "", name)
        ents["race"] = f"{name.title()} Grand Prix"
        if m.group(1):
            ents["season"] = int(m.group(1))
        text = text[:m.start()] + " " + text[m.end():]

    # Drivers (full names first, then unambiguous surnames)
    drivers = _find(text, DRIVERS)
    names = []
    for _, canon, alias in drivers:
        if canon not in names:
            names.append(canon)
    for surname, cands in AMBIGUOUS_SURNAMES.items():
        if cands and re.search(rf"\b{surname}\b", text) and not any(c in names for c in cands):
            amb["driver" if not names else "driver2"] = cands
    if names:
        ents["driver"] = names[0]
    if len(names) > 1:
        ents["driver2"] = names[1]

    cons = _find(text, CONSTRUCTORS)
    if cons:
        ents["constructor"] = cons[0][1]
    circ = _find(text, CIRCUITS)
    if circ:
        ents["circuit"] = circ[0][1]

    # Time
    if "season" not in ents:
        r = _RANGE.search(text)
        if r:
            a, b = [int(x) for x in r.groups() if x]
            ents["year_from"], ents["year_to"] = min(a, b), max(a, b)
        elif (b := _BEFORE.search(text)):
            ents["year_from"], ents["year_to"] = 1950, int(b.group(1)) - 1
        elif (s := _SINCE.search(text)):
            ents["year_from"], ents["year_to"] = int(s.group(1)), 2100
        else:
            y = _YEAR.search(text)
            if y:
                ents["season"] = int(y.group(1))

    g = _GRID.search(text)
    if g:
        ents["grid_position"] = int(g.group(1))
    elif re.search(r"\b(from|on) pole\b", text):
        ents["grid_position"] = 1

    return Extraction(entities=ents, ambiguous=amb)


# ---------------------------------------------------------------- intents
RULES = [
    (PODIUM_PREDICTION, r"\b(predict|prediction|chance|chances|probability|odds)\b|will .* podium"),
    ("head_to_head", r"ahead more often|head[- ]to[- ]head|\bvs\.?\b|versus|teammate|beat .* more|out-?qualif"),
    ("retirements", r"retire|\bdnfs?\b|did not finish|failures?"),
    ("pit_stops", r"pit[- ]?stops?|\bpit\b"),
    ("qualifying_grid", r"\bpoles?\b|gain(ed)? .*places|from the grid|\bq3\b|qualif"),
    ("driver_profile", r"nationality|born|birth|car number|driver code"),
    ("race_circuit_facts", r"who won the|winner|on the podium at|held at|which country|which city"),
    ("season_history", r"most points in the|how many (drivers|races) .*season|title|champion"),
    ("constructor_performance", r"reliab|finish rate"),
    ("driver_performance", r"\b(points|wins|won|podiums?|victories|average finish|career)\b"),
]
F1_WORDS = re.compile(r"formula|\bf1\b|grand prix|driver|race|team|season|lap|pole|podium|circuit", re.I)


def classify_intent(message: str) -> IntentResult:
    text = message.lower()
    for label, pattern in RULES:
        if re.search(pattern, text):
            if label == "driver_performance":
                ext = extract_entities(message)
                if "constructor" in ext.entities and "driver" not in ext.entities and not ext.ambiguous:
                    label = "constructor_performance"
            return IntentResult(label=label, score=0.9, unsure=False, method="rule-stub")
    ext = extract_entities(message)
    if not ext.entities and not ext.ambiguous and not F1_WORDS.search(text):
        # no F1 vocabulary and no entities at all -> out of scope
        return IntentResult(label=OUT_OF_SCOPE, score=0.8, unsure=False, method="rule-stub")
    # F1-ish but no rule matched: abstain (never mark out of scope by guessing)
    return IntentResult(label=None, score=0.3, unsure=True, method="rule-stub")
