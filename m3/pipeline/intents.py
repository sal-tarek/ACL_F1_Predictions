"""Intent registry: which entity slots each intent needs.

Matches the 11 agreed intents and their question types in the team doc
"F1 Assistant: Final Intents and Question Types" (5 Dec) and m3/INTENTS.md.
The integration layer uses this to decide when to ask a clarifying question
("missing entity") and which cached slots to pass to the template.

Required-slot syntax:
  "driver"         -> that slot must be filled
  "time"           -> either `season`, or both `year_from` and `year_to`
  "a|b"            -> at least one of the slots a or b
NEEDS_YEAR: a slot that, when present, also needs `season`
  (INTENTS.md: "A race needs both the name and the year. A missing year is an
  ask-back case").
"""

OUT_OF_SCOPE = "out_of_scope"
PODIUM_PREDICTION = "podium_prediction"

INTENTS = {
    "driver_performance": {
        "description": "How one driver did: a season, a career, at a circuit, with a team",
        "required": ["driver"],
        "uses": ["driver", "constructor", "circuit", "season", "year_from", "year_to"],
    },
    "constructor_performance": {
        "description": "How one team did (season, period, history, at a circuit) and who drove for it",
        "required": ["constructor"],
        "uses": ["constructor", "circuit", "season", "year_from", "year_to"],
    },
    "head_to_head": {
        "description": "Two drivers compared, as teammates (shared races) or rivals (totals)",
        "required": ["driver", "driver2"],
        "uses": ["driver", "driver2", "constructor", "season", "year_from", "year_to"],
    },
    "race_circuit_facts": {
        "description": "One race's full results (name + year) or one circuit's history",
        "required": ["race|circuit"],
        "uses": ["race", "season", "circuit"],   # a driver's finish is read from the full results
    },
    "qualifying_grid": {
        "description": "Qualifying results and starting positions",
        "required": ["driver|race|circuit"],
        "uses": ["driver", "race", "circuit", "season", "year_from", "year_to"],
    },
    "pit_stops": {
        "description": "Pit stops in a race, or for one driver",
        "required": ["race|season"],
        "uses": ["driver", "race", "circuit", "season"],
    },
    "season_history": {
        "description": "A season's leaders and counts, team changes between seasons, all-time records",
        "required": [],          # no year = every season (1950-2024), stated in the answer
        "uses": ["season", "year_from", "year_to"],
    },
    "retirements": {
        "description": "Who did not finish races, and why",
        "required": ["driver|constructor|race|season|year_from"],   # any one of them
        "uses": ["driver", "constructor", "race", "season", "year_from", "year_to"],
    },
    "driver_profile": {
        "description": "A driver as a person: nationality, birth date and age, teams, debut, number",
        "required": ["driver"],
        "uses": ["driver"],
    },
    PODIUM_PREDICTION: {
        "description": "Predict whether a driver finishes on the podium",
        "required": ["driver"],
        "uses": ["driver", "constructor", "race", "season", "grid_position"],
    },
    OUT_OF_SCOPE: {
        "description": "Anything the graph cannot answer",
        "required": [],
        "uses": [],
    },
}

# A race name without a year is ambiguous (German GP was held in many years).
NEEDS_YEAR = ("race",)

# What the assistant asks when a slot is missing.
SLOT_QUESTIONS = {
    "driver": "Which driver do you mean?",
    "driver2": "Which second driver should I compare with?",
    "constructor": "Which team (constructor) do you mean?",
    "circuit": "Which circuit do you mean?",
    "race": "Which Grand Prix do you mean (e.g. “2019 German Grand Prix”)?",
    "season": "Which year?",
    "time": "Which season or year range do you mean (e.g. “2019” or “2014 to 2021”)?",
}
# Used in "That name matches more than one {kind}".
SLOT_KIND = {"driver": "driver", "driver2": "driver", "constructor": "team",
             "circuit": "circuit", "race": "Grand Prix"}


def missing_slots(intent: str, entities: dict) -> list:
    """Return the required slot specs that are not satisfied, in order."""
    spec = INTENTS.get(intent, {})
    missing = []
    for req in spec.get("required", []):
        if req == "time":
            ok = entities.get("season") is not None or (
                entities.get("year_from") is not None and entities.get("year_to") is not None)
        elif "|" in req:
            ok = any(entities.get(s) is not None for s in req.split("|"))
        else:
            ok = entities.get(req) is not None
        if not ok:
            missing.append(req)
    if intent in INTENTS:
        for slot in NEEDS_YEAR:
            if (slot in spec.get("uses", []) and entities.get(slot) is not None
                    and entities.get("season") is None and "season" not in missing):
                missing.append("season")
    return missing


def params_for(intent: str, entities: dict) -> dict:
    """Only the slots this intent's template uses (cache may hold more)."""
    uses = INTENTS.get(intent, {}).get("uses", [])
    return {k: entities[k] for k in uses if entities.get(k) is not None}
