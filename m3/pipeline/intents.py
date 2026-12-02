"""Intent registry: which entity slots each intent needs.

Matches the 11 agreed intents in m3/INTENTS.md (keep the two in sync).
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
        "description": "How one driver did, over a season, a career, or at a circuit",
        "required": ["driver"],
        "uses": ["driver", "circuit", "season", "year_from", "year_to"],
    },
    "constructor_performance": {
        "description": "How one team did, over a season, a period or its history",
        "required": ["constructor"],
        "uses": ["constructor", "circuit", "season", "year_from", "year_to"],
    },
    "head_to_head": {
        "description": "Comparing two drivers in the races they both drove",
        "required": ["driver", "driver2"],
        "uses": ["driver", "driver2", "constructor", "season", "year_from", "year_to"],
    },
    "race_circuit_facts": {
        "description": "Facts about one race (name + year) or one circuit",
        "required": ["race|circuit"],
        "uses": ["race", "season", "circuit"],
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
        "description": "Facts about a whole season",
        "required": ["season"],
        "uses": ["season"],
    },
    "retirements": {
        "description": "Who did not finish races, and why",
        "required": ["time"],
        "uses": ["driver", "constructor", "race", "season", "year_from", "year_to"],
    },
    "driver_profile": {
        "description": "Facts about a driver as a person",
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
