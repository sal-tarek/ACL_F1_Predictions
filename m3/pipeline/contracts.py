"""Shared data contracts between the four parts of the system.

Every member's module talks to the integration layer ONLY through these types.
Agree on them as a team first; after that each member can work independently.
"""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from typing import Any, Optional

# Entity slots the cache keeps. Member 1's extractor must return canonical
# values under these keys (e.g. driver="Lewis Hamilton", season=2019).
SLOTS = (
    "driver",        # primary driver
    "driver2",       # second driver (head-to-head)
    "constructor",
    "circuit",
    "race",          # Grand Prix name, e.g. "German Grand Prix" (year goes in season)
    "season",        # single year
    "year_from",     # year range start
    "year_to",       # year range end
)
# A message that names ANY time slot replaces the whole time group, so
# "And in 2020?" after "between 2014 and 2021" does not keep a stale range.
TIME_SLOTS = ("season", "year_from", "year_to")
# Same idea for the place: a race and a circuit both say WHERE, so naming one
# drops the other (otherwise "Silverstone" from an earlier question would be
# sent along with a new "German Grand Prix" question).
PLACE_SLOTS = ("race", "circuit")
# Slot groups replaced as a whole when the message names any slot in them.
SLOT_GROUPS = (TIME_SLOTS, PLACE_SLOTS)

# Slots that only matter for the prediction form and are NOT cached.
PREDICTION_ONLY_SLOTS = ("grid_position",)


@dataclass
class IntentResult:
    """Output of Member 1's deployed intent classifier."""
    label: Optional[str]          # None when the classifier abstains
    score: float = 0.0
    unsure: bool = False          # below min score / margin, or LLM said unsure
    method: str = ""              # "rule" | "embedding" | "llm"


@dataclass
class Extraction:
    """Output of Member 1's entity extractor for ONE message (no cache applied)."""
    entities: dict = field(default_factory=dict)    # slot -> canonical value
    ambiguous: dict = field(default_factory=dict)   # slot -> [candidate values]


@dataclass
class GraphData:
    """Optional subgraph returned by a template (nodes and edges)."""
    nodes: list = field(default_factory=list)  # {"id", "label", "props": {...}}
    edges: list = field(default_factory=list)  # {"source", "target", "type"}


@dataclass
class RetrievalResult:
    """Output of Member 2's template execution."""
    template: str
    cypher: str
    params: dict
    rows: list
    graph: Optional[GraphData] = None
    scope: str = ""                 # what the figures cover and exclude, for the LLM prompt
                                    # e.g. "Grand Prix results 1950-2024; sprint races not included"


@dataclass
class LLMResult:
    """Output of Member 3's grounded-answer (or explanation) call."""
    model: str
    text: str
    prompt: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    latency_s: float = 0.0


@dataclass
class PredictionResult:
    """Output of Member 2's prediction module."""
    probability: float
    predicted_class: str            # "Podium" | "Not podium"
    threshold: float
    contributions: dict             # feature -> local SHAP/LIME contribution
    actual_finish: Optional[int] = None   # None if race unknown / future
    graph_facts: list = field(default_factory=list)  # pre-race facts used in the explanation
    race_rank: Optional[dict] = None      # race in the data: {"rank", "field", "top3"} by model probability


def to_dict(obj: Any) -> Any:
    """dataclass -> plain dict (for session state and logging)."""
    if obj is None:
        return None
    if hasattr(obj, "__dataclass_fields__"):
        return asdict(obj)
    return obj
