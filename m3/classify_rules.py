"""Rule-based intent classifier: keywords with weights.

Each intent has a list of (keyword, weight). A keyword is a word or a short
phrase (written as a regular expression, matched as whole words).
Weights: 3 = strong, almost only this intent; 2 = medium; 1 = weak, shared.

A message gets a score per intent = the sum of the weights of its keywords
found in the message. The highest score wins. No score, or a tie for first
place -> "unsure" (ask the user to rephrase).

Version 1: keywords and weights only. Later steps (one at a time, each checked
on the trial questions): phrase patterns, word forms/synonyms, clues from the
replaced names, and checking specific intents before general ones.
"""

import re

from nltk.stem import WordNetLemmatizer

from names import plain

UNSURE = "unsure"

# Lemmatization: reduce words to their base form before matching
# ("retiring" -> "retire", "won" -> "win"). Applied to both the message and
# the plain keywords, so they still match each other. Switch off to compare.
LEMMATIZE = True
_wnl = WordNetLemmatizer()


def lemma(word):
    """Base form of one word: try it as a verb first, then as a noun."""
    as_verb = _wnl.lemmatize(word, "v")
    return as_verb if as_verb != word else _wnl.lemmatize(word, "n")


def lemma_text(text):
    """Lemmatize every word, leaving placeholders like [driver] as they are."""
    return re.sub(r"\[\w+\]|[a-z]+(?:'[a-z]+)?",
                  lambda m: m.group(0) if m.group(0).startswith("[") else lemma(m.group(0)),
                  text)

# Specific keywords: belong to one intent.
RULES = {
    "driver_performance": [
        ("career", 2), ("average finish", 2), ("usually finish", 2),
    ],
    "constructor_performance": [
        ("reliable", 3), ("reliability", 3), ("history", 1),
        ("how good", 1), ("over the years", 1),
    ],
    "head_to_head": [
        ("compare", 3), ("vs", 3), ("versus", 3), ("stack up", 3), ("out-?qualif\\w*", 3),
        ("whom", 2), ("ahead", 2), ("beat", 2), ("which of", 2), ("teammates", 2),
        ("more often", 2), ("faster", 1), ("or", 1),
    ],
    "race_circuit_facts": [
        ("winner", 2), ("held at", 2), ("first race", 3), ("circuit", 2),
        ("city", 2), ("how many times has f1", 2),
    ],
    "qualifying_grid": [
        ("poles?", 3), ("pole positions?", 3), ("qualif(y|ied|ying)", 3), ("q3", 3),
        ("gained", 2), ("made up", 2), ("places", 1), ("positions", 1), ("lap time", 2),
    ],
    "pit_stops": [
        ("pits?", 3), ("stops?", 3), ("one-stop", 3), ("strategy", 2),
    ],
    "season_history": [
        ("champion", 3), ("standings", 3), ("rounds", 3),
        ("how many races", 2), ("how many drivers", 2), ("how many teams", 3),
        ("different winners", 3), ("most points", 2), ("most races", 2),
        ("took part", 2), ("which team", 1),
        ("title", 3), ("world champion", 3), ("held in", 2),
    ],
    "retirements": [
        ("retire(d|ment|ments)?", 3), ("retiring", 3), ("dnfs?", 3), ("crashed", 3),
        ("failures?", 3), ("(?:not|didn't|fail to|from) finish\\w*", 3), ("break down", 3),
        ("gearbox", 3), ("problems", 2), ("reason", 2),
    ],
    "out_of_scope": [
        ("weather", 3), ("recipe", 3), ("president", 3), ("salary", 3), ("earn", 3),
        ("cost", 3), ("tyres?", 3), ("tires?", 3), ("fans", 3), ("food", 3),
        ("champions league", 3), ("football", 3), ("attended", 2), ("favourite", 2),
        ("explain", 1),
    ],
    "podium_prediction": [
        ("predict", 3), ("prediction", 3), ("chances?", 3), ("likely", 3),
        ("probability", 3), ("do you think", 3), ("will", 2), ("would", 2), ("can", 1),
        ("will\\b.*\\b(?:podium|top (?:3|three)|win)", 3),
    ],
    "driver_profile": [
        ("nationality", 3), ("born", 3), ("how old", 3), ("age", 3), ("come from", 3),
        ("from\\W*$", 3), ("code", 3), ("three-letter", 3), ("driven for", 3),
        ("number", 2), ("been with", 2), ("teams has", 2),
        ("birth(?:day)?", 3), ("nation", 3), ("represent", 3),
    ],
}

# Shared keywords: words that are common in the examples of several intents.
# Each one has ONE weight, the same in every intent listed, so it cancels out
# and the rest of the sentence decides (run 6 idea, applied to all shared
# words in run 7 after an audit of set 1). Written once here so the weights
# cannot drift apart.
SHARED = [
    # (keyword, weight, intents)
    ("points?", 1, ["driver_performance", "constructor_performance", "season_history", "head_to_head"]),
    ("wins?|won|victory|victories", 1,
     ["driver_performance", "constructor_performance", "race_circuit_facts", "season_history", "head_to_head"]),
    ("podiums?", 1, ["driver_performance", "constructor_performance", "race_circuit_facts",
                     "podium_prediction", "head_to_head"]),
    ("top (?:3|three)", 1, ["driver_performance", "constructor_performance", "race_circuit_facts",
                            "podium_prediction"]),
    ("finish\\w*", 1, ["driver_performance", "constructor_performance", "retirements",
                       "podium_prediction", "head_to_head"]),
    ("results?", 1, ["driver_performance", "race_circuit_facts", "head_to_head"]),
    ("how did", 1, ["driver_performance", "constructor_performance", "head_to_head"]),
    ("season", 1, ["season_history", "driver_performance", "constructor_performance", "head_to_head"]),
    ("cars?", 1, ["constructor_performance", "retirements"]),
    ("raced in", 1, ["race_circuit_facts", "season_history"]),
    ("who won", 2, ["race_circuit_facts", "season_history"]),
    ("start(?:s|ed|ing)?", 2, ["qualifying_grid", "podium_prediction"]),
    ("grid", 2, ["qualifying_grid", "podium_prediction"]),
    ("where is", 2, ["race_circuit_facts", "driver_profile"]),
    ("country", 1, ["race_circuit_facts", "driver_profile"]),
]
for _kw, _w, _intents in SHARED:
    for _intent in _intents:
        RULES[_intent].append((_kw, _w))

def _compile(lemmatize):
    """Whole-word regex per keyword. A keyword never matches inside a
    placeholder from name replacing ("circuit" must not match "[circuit]").
    With lemmatize on, plain keywords (letters, digits, spaces) are lemmatized
    too; keywords written as patterns are left as they are."""
    compiled = {}
    for intent, rules in RULES.items():
        compiled[intent] = []
        for kw, w in rules:
            if lemmatize and re.fullmatch(r"[a-z0-9 \-']+", kw):
                kw = lemma_text(kw)
            compiled[intent].append((re.compile(r"(?<![\w\-\[])(?:" + kw + r")(?![\w\-\]])"), w))
    return compiled


_COMPILED = {True: _compile(True), False: _compile(False)}


def name_clues(text, keyword_scores):
    """Step 1: extra points from the placeholders left by name replacing.

    Only does something when name replacing is on (the text has [driver], [team]).
    - Two drivers -> head_to_head (always).
    - One driver / a team -> only breaks the tie between driver and team
      performance, so it applies only when one of those two already has a
      performance keyword ("points", "wins"...). Otherwise a question like
      "Which nation does [driver] represent?" would be pushed to driver
      performance instead of staying unsure (run 1a showed this).
    Returns intent -> (points, reason).
    """
    drivers = text.count("[driver]")
    teams = text.count("[team]")
    performance_words = (keyword_scores["driver_performance"] > 0
                         or keyword_scores["constructor_performance"] > 0)
    clues = {}
    if drivers >= 2:
        clues["head_to_head"] = (3, "two drivers")
    elif drivers == 1 and teams == 0 and performance_words:
        clues["driver_performance"] = (1, "one driver, no team")
    if teams >= 1 and drivers == 0 and performance_words:
        clues["constructor_performance"] = (1, "a team, no driver")

    # Step 4 clues.
    # A season question is about the whole field, so it names no driver or team:
    # cancel the season score when one is named.
    if (drivers or teams) and keyword_scores["season_history"] > 0:
        clues["season_history"] = (-keyword_scores["season_history"], "names a driver or team")
    # A named race plus a result word ("Did [driver] win the [year] [race]?") is a
    # race-result question, not a driver's overall performance.
    if "[race]" in text and drivers <= 1 and re.search(r"\b(?:win|result|podium|top 3|finish)", text):
        clues["race_circuit_facts"] = (2, "a named race and a result word")
    return clues


def scores_rules(message, lemmatize=None):
    """Score per intent, best first. Each item: (intent, score, keywords and clues found)."""
    if lemmatize is None:
        lemmatize = LEMMATIZE
    text = plain(message)
    if lemmatize:
        text = lemma_text(text)
    compiled = _COMPILED[lemmatize]

    keyword_scores, keyword_hits = {}, {}
    for intent, rules in compiled.items():
        keyword_hits[intent] = [m.group(0) for rx, w in rules for m in [rx.search(text)] if m]
        keyword_scores[intent] = sum(w for rx, w in rules if rx.search(text))

    clues = name_clues(text, keyword_scores)
    ranked = []
    for intent in compiled:
        score, hits = keyword_scores[intent], list(keyword_hits[intent])
        if intent in clues:
            points, reason = clues[intent]
            score += points
            hits.append(f"clue: {reason}")
        ranked.append((intent, score, hits))
    return sorted(ranked, key=lambda r: r[1], reverse=True)


def classify_rules(message, lemmatize=None):
    """Return an intent name, or UNSURE (no score, or a tie for first place)."""
    ranked = scores_rules(message, lemmatize)
    (top, s1, _), (_, s2, _) = ranked[0], ranked[1]
    if s1 == 0 or s1 == s2:
        return UNSURE
    return top
