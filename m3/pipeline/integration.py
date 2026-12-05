"""Integration layer: one user message -> one or more assistant messages.

    message
      -> (pending clarification? try to resolve it with this reply)
      -> classify intent + extract entities                (Member 1)
      -> decide intent: classifier / cached (follow-up) / out-of-scope / rephrase
      -> merge entities with the session cache
      -> ambiguous entity? missing entity? -> clarifying question (pending)
      -> commit cache
      -> podium intent? -> route to prediction view (pre-filled)
      -> run Cypher template                                (Member 2)
      -> empty rows? -> "no data" (no LLM call)
      -> LLM answer for each of the two chosen models       (Member 3)
         failure -> "API connection error" + direct reading of the rows
      -> log every turn

No Streamlit import here: everything is testable with pytest.
"""
from __future__ import annotations

import logging
import re
import time
import traceback
from typing import Optional

import config
from . import adapters as A
from .contracts import Extraction, to_dict, SLOT_GROUPS, TIME_SLOTS
from .intents import (OUT_OF_SCOPE, PODIUM_PREDICTION, SLOT_KIND, SLOT_QUESTIONS,
                      missing_slots, params_for)
from .logger import TurnLogger
from .session import SessionState, PendingClarification, looks_like_followup

log = logging.getLogger(__name__)


# ============================================================================
# Public entry point
# ============================================================================
def handle_message(state: SessionState, message: str, models: list[str],
                   logger: TurnLogger) -> list[dict]:
    """Process one user message. Appends the user message and the replies to
    state.messages and returns the new assistant messages."""
    with state.lock:
        return _handle_locked(state, message, models, logger)


def _handle_locked(state, message, models, logger):
    message = (message or "").strip()
    turn = state.next_turn()
    state.messages.append({"role": "user", "content": message, "turn": turn})
    if not message:
        out = [_text("rephrase", config.REPHRASE_TEXT)]
    else:
        try:
            out = _process(state, message, turn, models, logger)
        except Exception as exc:  # never crash the UI on a pipeline bug
            log.exception("pipeline failure")
            logger.log(session_id=state.session_id, turn=turn, event="pipeline_error",
                       user_message=message, error=repr(exc), traceback=traceback.format_exc())
            out = [_text("error", "Something went wrong while processing that message. "
                                  "Please try again or rephrase.")]
    for m in out:
        m.setdefault("role", "assistant")
        m["turn"] = turn
    state.messages.extend(out)
    return out


# ============================================================================
# Steps
# ============================================================================
def _process(state: SessionState, message: str, turn: int, models: list[str],
             logger: TurnLogger) -> list[dict]:
    ext: Extraction = A.extract_entities(message)
    try:                                  # "Rosberg ... 1982" -> only Keke raced then: no need to ask
        ext = A.narrow_by_season(ext)
    except Exception:                     # graph down: ask back as before
        log.exception("narrow_by_season failed")

    # ---- 1. Is this the answer to a clarifying question? ----------------------
    if state.pending is not None:
        pending, state.pending = state.pending, None
        resolved = _resolve_pending(pending, message, ext)
        if resolved is not None:
            entities, provenance, remaining = resolved
            return _route(state, turn, models, logger,
                          user_message=message,
                          question=f"{pending.original_message} (clarified: {message})",
                          intent=pending.intent, intent_info={"source": "clarification"},
                          entities=entities, provenance=provenance, ambiguous=remaining)
        # Not an answer to our question -> treat it as a brand-new message.

    # ---- 2. Decide the intent -------------------------------------------------
    res = A.classify_intent(message)
    confident = res.label is not None and not res.unsure
    is_followup = looks_like_followup(message, {**ext.entities, **ext.ambiguous})
    cached_intent = state.cache.intent
    short = len(re.findall(r"\w+", message)) <= 5
    info = {"label": res.label, "score": round(res.score, 3), "unsure": res.unsure,
            "method": res.method, "followup": is_followup}

    if confident and res.label != OUT_OF_SCOPE:
        intent, info["source"] = res.label, "classifier"
    elif is_followup and cached_intent and (not confident or short):
        # follow-up that does not name a new intent keeps the cached intent
        intent, info["source"] = cached_intent, "cache (follow-up)"
    elif confident and res.label == OUT_OF_SCOPE:
        # refusal, NO trace, cache untouched
        logger.log(session_id=state.session_id, turn=turn, event="refusal",
                   user_message=message, intent=OUT_OF_SCOPE, entities=ext.entities,
                   answer=config.OUT_OF_SCOPE_TEXT, intent_info=info)
        return [_text("refusal", config.OUT_OF_SCOPE_TEXT)]
    else:
        logger.log(session_id=state.session_id, turn=turn, event="rephrase",
                   user_message=message, entities=ext.entities,
                   answer=config.REPHRASE_TEXT, intent_info=info)
        return [_text("clarification", config.REPHRASE_TEXT)]

    # ---- 3. Merge with the cache ------------------------------------------------
    entities, provenance = state.cache.merge(ext.entities)
    if not is_followup:
        # Brief 1.b: only a FOLLOW-UP reuses the cache. A new question uses only
        # what it names, otherwise an old slot narrows it silently (e.g. a cached
        # "Silverstone" sent along with "How many podiums did Leclerc get in 2022?").
        # The cache itself keeps every slot for later follow-ups.
        entities = {k: v for k, v in entities.items() if provenance.get(k) == "message"}
        provenance = {k: "message" for k in entities}
    for slot in ext.ambiguous:            # don't silently reuse a cached value
        entities.pop(slot, None)
        provenance.pop(slot, None)
    for k in ("grid_position",):          # prediction-only, not cached
        if k in ext.entities:
            entities[k] = ext.entities[k]
            provenance[k] = "message"

    return _route(state, turn, models, logger, user_message=message, question=message,
                  intent=intent, intent_info=info, entities=entities,
                  provenance=provenance, ambiguous=dict(ext.ambiguous))


def _route(state, turn, models, logger, *, user_message, question, intent, intent_info,
           entities, provenance, ambiguous) -> list[dict]:
    sid = state.session_id

    # ---- 4. Ambiguous entity -> ask -------------------------------------------
    if ambiguous:
        slot, options = next(iter(ambiguous.items()))
        rest = {k: v for k, v in ambiguous.items() if k != slot}
        state.pending = PendingClarification(
            kind="ambiguous", original_message=question, intent=intent,
            entities=entities, provenance=provenance, slot=slot,
            options=list(options), remaining_ambiguous=rest)
        q = (f"That name matches more than one {SLOT_KIND.get(slot, slot)}. "
             f"Which one do you mean: {_or_list(options)}?")
        logger.log(session_id=sid, turn=turn, event="clarification", user_message=user_message,
                   intent=intent, entities=entities, answer=q, clarify_kind="ambiguous",
                   slot=slot, options=options)
        return [_text("clarification", q, options=list(options))]

    # ---- 5. Missing entity -> ask ---------------------------------------------
    missing = missing_slots(intent, entities)
    if missing:
        slot = missing[0]
        q = SLOT_QUESTIONS.get(slot.split("|")[0], f"Which {slot} do you mean?")
        state.pending = PendingClarification(
            kind="missing", original_message=question, intent=intent,
            entities=entities, provenance=provenance, slot=slot)
        logger.log(session_id=sid, turn=turn, event="clarification", user_message=user_message,
                   intent=intent, entities=entities, answer=q, clarify_kind="missing", slot=slot)
        return [_text("clarification", q)]

    # ---- 6. Everything known: commit to the cache -------------------------------
    state.cache.commit(entities, intent, turn)
    # "used": the slots this intent's template actually receives. The answer
    # shows only these; the full cache stays in the sidebar and the trace.
    trace_base = {"intent": intent, "intent_info": intent_info,
                  "entities": entities, "provenance": provenance,
                  "used": params_for(intent, entities)}

    # ---- 7. Podium prediction -> prediction view ------------------------------
    if intent == PODIUM_PREDICTION:
        prefill = {k: entities.get(k) for k in
                   ("driver", "constructor", "race", "season", "grid_position")
                   if entities.get(k) is not None}
        text = (f"Opening the prediction view for **{entities.get('driver')}**"
                + (f" at the **{entities.get('season', '')} {entities['race']}**".replace("  ", " ")
                   if entities.get("race") else "")
                + ". Check the pre-filled values, then press **Predict**.")
        logger.log(session_id=sid, turn=turn, event="route_prediction",
                   user_message=user_message, intent=intent, entities=entities,
                   answer=text, prefill=prefill)
        return [{"type": "route_prediction", "content": text, "prefill": prefill,
                 "trace": trace_base}]

    # ---- 8. Retrieval ----------------------------------------------------------
    params = params_for(intent, entities)
    try:
        retrieval = A.run_template(intent, params)
    except Exception as exc:
        log.exception("retrieval failure")
        msg = "I couldn't query the knowledge graph right now. Please try again."
        logger.log(session_id=sid, turn=turn, event="retrieval_error", user_message=user_message,
                   intent=intent, entities=entities, params=params, answer=msg, error=repr(exc))
        return [_text("error", msg)]

    trace = {**trace_base, "template": retrieval.template, "cypher": retrieval.cypher,
             "params": retrieval.params, "rows": retrieval.rows,
             "graph": to_dict(retrieval.graph), "value": _scalar(retrieval.rows)}
    common = dict(session_id=sid, turn=turn, user_message=user_message, intent=intent,
                  entities=entities, template=retrieval.template, cypher=retrieval.cypher,
                  params=retrieval.params, results=retrieval.rows, provenance=provenance)

    # ---- 9. Empty result -> say so, never let the LLM fill the gap ------------
    if not retrieval.rows:
        logger.log(event="no_data", answer=config.NO_DATA_TEXT, **common)
        return [{"type": "no_data", "content": config.NO_DATA_TEXT, "trace": trace}]

    # ---- 10. LLM answers (two models side by side) -----------------------------
    fallback = direct_reading(retrieval.rows)
    answers = []
    for model in models:
        t0 = time.perf_counter()
        try:
            r = A.generate_answer(model, question, intent, entities, retrieval)
            answers.append({"model": model, "text": r.text, "error": False})
            logger.log(event="answer", prompt=r.prompt, answer=r.text, model=model,
                       latency_s=round(r.latency_s or time.perf_counter() - t0, 3),
                       input_tokens=r.input_tokens, output_tokens=r.output_tokens, **common)
        except Exception as exc:
            answers.append({"model": model, "text": fallback, "error": True})
            logger.log(event="llm_error", answer=fallback, model=model,
                       latency_s=round(time.perf_counter() - t0, 3),
                       error=repr(exc), **common)
    return [{"type": "answer", "answers": answers, "fallback": fallback, "trace": trace}]


# ============================================================================
# Clarification resolution
# ============================================================================
def _resolve_pending(p: PendingClarification, reply: str, ext: Extraction):
    """Return (entities, provenance, remaining_ambiguous) or None if the reply
    does not answer the question (then it is handled as a new message)."""
    entities, provenance = dict(p.entities), dict(p.provenance)

    if p.kind == "ambiguous":
        choice = _pick_option(reply, p.options, ext.entities.get(p.slot))
        if choice is None:
            return None
        entities[p.slot] = choice
        provenance[p.slot] = "clarification"
        return entities, provenance, dict(p.remaining_ambiguous)

    # kind == "missing"
    new = dict(ext.entities)
    if p.slot == "driver2" and "driver2" not in new and "driver" in new:
        new["driver2"] = new.pop("driver")
    wanted = (TIME_SLOTS if p.slot == "time" else tuple(p.slot.split("|")))
    if not any(k in new for k in wanted) and not ext.ambiguous:
        return None
    for group in SLOT_GROUPS:
        if any(k in new for k in group):
            for k in group:
                entities.pop(k, None)
                provenance.pop(k, None)
    for k, v in new.items():
        entities[k] = v
        provenance[k] = "clarification"
    remaining = dict(p.remaining_ambiguous)
    for slot, cands in ext.ambiguous.items():
        target = "driver2" if p.slot == "driver2" and slot == "driver" else slot
        remaining[target] = cands
    return entities, provenance, remaining


def _pick_option(reply: str, options: list, extracted: Optional[str]) -> Optional[str]:
    if extracted in options:
        return extracted
    r = reply.strip().lower().rstrip(".!?")
    if r.isdigit() and 1 <= int(r) <= len(options):
        return options[int(r) - 1]
    words = set(re.findall(r"[a-z]+", r))
    hits = [o for o in options
            if r == o.lower() or (words & set(o.lower().split()) - _common_words(options))]
    return hits[0] if len(hits) == 1 else None


def _common_words(options):
    """Words shared by all options (e.g. 'schumacher') don't disambiguate."""
    sets = [set(o.lower().split()) for o in options]
    return set.intersection(*sets) if sets else set()


# ============================================================================
# Helpers
# ============================================================================
def direct_reading(rows: list, limit: int = 10) -> str:
    """Fallback answer built only from the retrieved rows (no LLM)."""
    if not rows:
        return config.NO_DATA_TEXT
    if len(rows) == 1:
        parts = [f"{k.replace('_', ' ')}: {v}" for k, v in rows[0].items()]
        return "From the knowledge graph — " + "; ".join(parts) + "."
    lines = [f"{i}. " + ", ".join(f"{k.replace('_', ' ')}: {v}" for k, v in r.items())
             for i, r in enumerate(rows[:limit], 1)]
    more = f"\n(+{len(rows) - limit} more rows)" if len(rows) > limit else ""
    return "From the knowledge graph:\n" + "\n".join(lines) + more


def _scalar(rows):
    if len(rows) == 1 and len(rows[0]) == 1:
        return next(iter(rows[0].values()))
    return None


def _text(kind: str, content: str, **extra) -> dict:
    return {"type": kind, "content": content, **extra}


def _or_list(items):
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " or " + items[-1]
