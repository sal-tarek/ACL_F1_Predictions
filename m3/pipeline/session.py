"""Session state: entity cache, intent cache, pending clarification, history.

Pure Python (no Streamlit import) so it can be unit-tested. The Streamlit app
keeps ONE SessionState object in st.session_state["session"].
"""
from __future__ import annotations

import re
import threading
import uuid
from dataclasses import dataclass, field
from typing import Optional

from .contracts import SLOTS, SLOT_GROUPS, PREDICTION_ONLY_SLOTS


# --------------------------------------------------------------------------
# Entity cache
# --------------------------------------------------------------------------
@dataclass
class EntityCache:
    entities: dict = field(default_factory=dict)       # slot -> value
    updated_turn: dict = field(default_factory=dict)   # slot -> turn it was last set
    intent: Optional[str] = None
    intent_turn: Optional[int] = None

    def merge(self, new: dict) -> tuple[dict, dict]:
        """Combine cached entities with the slots this message named.

        Rules (Section 1.b):
          * a slot named in the message replaces only that slot;
          * every other slot is reused from the cache;
          * naming any slot of a group replaces the whole group:
            time (season OR year range) and place (race OR circuit).

        Returns (merged_entities, provenance) where provenance[slot] is
        "message" or "cache". Does NOT modify the cache.
        """
        new = {k: v for k, v in new.items() if v is not None and k in SLOTS}
        merged = dict(self.entities)
        for group in SLOT_GROUPS:
            if any(k in group for k in new):
                for k in group:
                    merged.pop(k, None)
        merged.update(new)
        provenance = {k: ("message" if k in new else "cache") for k in merged}
        return merged, provenance

    def commit(self, entities: dict, intent: Optional[str], turn: int) -> None:
        """Store the entities and intent of a successfully routed turn."""
        cacheable = {k: v for k, v in entities.items()
                     if k in SLOTS and k not in PREDICTION_ONLY_SLOTS and v is not None}
        for k, v in cacheable.items():
            if self.entities.get(k) != v:
                self.updated_turn[k] = turn
        # drop group slots (time, place) that the merge removed
        for group in SLOT_GROUPS:
            if any(k in cacheable for k in group):
                for k in group:
                    if k in self.entities and k not in cacheable:
                        self.entities.pop(k)
                        self.updated_turn.pop(k, None)
        self.entities.update(cacheable)
        if intent is not None:
            self.intent = intent
            self.intent_turn = turn

    def clear(self) -> None:
        self.entities.clear()
        self.updated_turn.clear()
        self.intent = None
        self.intent_turn = None


# --------------------------------------------------------------------------
# Pending clarification
# --------------------------------------------------------------------------
@dataclass
class PendingClarification:
    kind: str                       # "ambiguous" | "missing"
    original_message: str
    intent: str
    entities: dict                  # merged entities collected so far
    provenance: dict
    slot: str                       # slot (or "time") we are asking about
    options: list = field(default_factory=list)       # candidates for "ambiguous"
    remaining_ambiguous: dict = field(default_factory=dict)  # further ambiguities to ask about


# --------------------------------------------------------------------------
# Follow-up detection
# --------------------------------------------------------------------------
_FOLLOWUP_START = re.compile(
    r"^\s*(and|what about|how about|what of|same for|ok,? and|now|also)\b", re.I)
_PRONOUN = re.compile(r"\b(he|him|his|she|her|they|them|their|that team|same team|same driver)\b", re.I)


def looks_like_followup(message: str, new_entities: dict) -> bool:
    """A message is a follow-up if it continues the previous question.

    True when it starts like a continuation ("And in 2020?", "What about Norris?"),
    refers back with a pronoun ("he", "they"), or is a very short message made
    of entities only ("2021?", "Norris?").
    """
    has_entities = bool(new_entities)
    if _PRONOUN.search(message):
        return True
    if _FOLLOWUP_START.search(message) and has_entities:
        return True
    words = re.findall(r"[A-Za-z0-9]+", message)
    return has_entities and len(words) <= 3


# --------------------------------------------------------------------------
# Whole session
# --------------------------------------------------------------------------
@dataclass
class SessionState:
    session_id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    cache: EntityCache = field(default_factory=EntityCache)
    pending: Optional[PendingClarification] = None
    messages: list = field(default_factory=list)   # chat history (dicts)
    turn: int = 0
    # Streamlit can start a new script run (a second message) while the
    # previous one is still processing. The lock makes turns run one at a
    # time, so replies stay in order and a reply to a clarifying question
    # always sees the pending question.
    lock: threading.RLock = field(default_factory=threading.RLock, repr=False, compare=False)

    def next_turn(self) -> int:
        self.turn += 1
        return self.turn

    def reset(self) -> None:
        self.cache.clear()
        self.pending = None
        self.messages.clear()
        self.turn = 0
