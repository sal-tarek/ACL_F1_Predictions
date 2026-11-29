"""Rule-based intent classifier (to be written tomorrow from set 1).

Idea: each intent has keywords and patterns. The message is checked against
them, and the best-matching intent wins. No match -> "unsure".
"""

UNSURE = "unsure"

# intent -> list of regular expressions. Filled in tomorrow.
RULES = {
    "driver_performance": [],
    "constructor_performance": [],
    "head_to_head": [],
    "race_circuit_facts": [],
    "qualifying_grid": [],
    "pit_stops": [],
    "season_history": [],
    "retirements": [],
    "out_of_scope": [],
    "podium_prediction": [],
    "driver_profile": [],
}


def classify_rules(message):
    """Return an intent name, or UNSURE. To be written tomorrow."""
    return UNSURE
