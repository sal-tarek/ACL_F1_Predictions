"""Prediction path glue: validate -> predict -> explain -> log."""
from __future__ import annotations

import time

import config
from . import adapters as A
from .features import validate_features, validate_context
from .logger import TurnLogger
from .session import SessionState


def run_prediction(state: SessionState, logger: TurnLogger, context: dict,
                   raw_features: dict, model: str) -> dict:
    """Returns {"errors": [...]} if the input is invalid (no probability),
    otherwise {"result": PredictionResult, "explanation": {...}}."""
    with state.lock:
        turn = state.next_turn()
    features, errors = validate_features(raw_features)
    errors = validate_context(context) + errors
    if errors:
        logger.log(session_id=state.session_id, turn=turn, event="prediction_rejected",
                   user_message="[prediction form]", intent="podium_prediction",
                   entities=context, features=raw_features, errors=errors)
        return {"errors": errors}

    ctx = dict(context)
    if ctx.get("season") not in (None, ""):
        ctx["season"] = int(ctx["season"])
    result = A.predict(features, ctx)

    t0 = time.perf_counter()
    try:
        r = A.explain_prediction(model, ctx, features, result.probability,
                                 result.predicted_class, result.contributions,
                                 result.graph_facts)
        explanation = {"model": model, "text": r.text, "error": False}
        log_extra = dict(prompt=r.prompt, answer=r.text, latency_s=round(r.latency_s, 3),
                         input_tokens=r.input_tokens, output_tokens=r.output_tokens)
    except Exception as exc:
        explanation = {"model": model, "text": fallback_explanation(result), "error": True}
        log_extra = dict(answer=explanation["text"],
                         latency_s=round(time.perf_counter() - t0, 3), error=repr(exc))

    logger.log(session_id=state.session_id, turn=turn, event="prediction",
               user_message="[prediction form]", intent="podium_prediction",
               entities=ctx, features=features, model=model,
               results={"probability": result.probability, "class": result.predicted_class,
                        "threshold": result.threshold, "contributions": result.contributions,
                        "actual_finish": result.actual_finish,
                        "graph_facts": result.graph_facts,
                        "race_rank": result.race_rank},
               **log_extra)
    return {"result": result, "explanation": explanation}


def fallback_explanation(result) -> str:
    """No-LLM explanation read straight from the SHAP values."""
    items = sorted(result.contributions.items(), key=lambda kv: kv[1])
    ups = [f"{k} (+{v:.2f})" for k, v in reversed(items) if v > 0][:3]
    downs = [f"{k} ({v:.2f})" for k, v in items if v < 0][:3]
    return (f"Probability {result.probability:.0%} → {result.predicted_class} "
            f"(threshold {result.threshold:.2f}). Pushed up: {', '.join(ups) or 'none'}. "
            f"Pushed down: {', '.join(downs) or 'none'}. "
            "These show what the model relies on, not causes.")
