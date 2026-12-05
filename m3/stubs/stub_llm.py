"""STUB for Member 3 (LLM layer). No network calls.

Models listed in config.FAILING_STUB_MODELS raise, so you can see the
"API connection error" path in the UI and tests.
"""
from __future__ import annotations

import json
import random
import time

from pipeline.contracts import LLMResult, RetrievalResult

FAILING_STUB_MODELS = {"stub/always-fails"}


def _tokens(s: str) -> int:
    return max(1, len(s) // 4)


def generate_answer(model: str, question: str, intent: str, entities: dict,
                    retrieval: RetrievalResult) -> LLMResult:
    prompt = (
        "PERSONA: You are a Formula 1 statistician...\n"
        f"CONTEXT:\nQuestion: {question}\nIntent: {intent}\nEntities: {json.dumps(entities)}\n"
        f"Results: {json.dumps(retrieval.rows, default=str)}\n"
        "TASK: Answer using only the context..."
    )
    t0 = time.perf_counter()
    if model in FAILING_STUB_MODELS:
        raise ConnectionError("stub model configured to fail")
    time.sleep(random.uniform(0.05, 0.15))
    rows = retrieval.rows
    first = rows[0]
    text = f"[{model} stub] According to the knowledge graph, " + ", ".join(
        f"{k.replace('_', ' ')} is {v}" for k, v in first.items()) + "."
    if len(rows) > 1:
        text += f" ({len(rows)} rows retrieved.)"
    return LLMResult(model=model, text=text, prompt=prompt,
                     input_tokens=_tokens(prompt), output_tokens=_tokens(text),
                     latency_s=time.perf_counter() - t0)


def explain_prediction(model: str, context: dict, features: dict, probability: float,
                       predicted_class: str, contributions: dict, graph_facts: list) -> LLMResult:
    try:        # Member 2's real prompt (predictor/explanation.py): Member 3 sends exactly this
        from predictor.explanation import build_explanation_prompt, prompt_text
        prompt = prompt_text(build_explanation_prompt(context, features, probability, predicted_class,
                                                      contributions, graph_facts))
    except Exception:  # stub prediction names or no saved model: keep the old placeholder
        prompt = (f"Explain podium prediction. features={features} prob={probability:.2f} "
                  f"contributions={contributions} facts={graph_facts}")
    t0 = time.perf_counter()
    if model in FAILING_STUB_MODELS:
        raise ConnectionError("stub model configured to fail")
    ups = [k for k, v in sorted(contributions.items(), key=lambda kv: -kv[1]) if v > 0][:2]
    downs = [k for k, v in sorted(contributions.items(), key=lambda kv: kv[1]) if v < 0][:2]
    text = (f"[{model} stub] The model gives {context.get('driver', 'this driver')} a "
            f"{probability:.0%} chance of a podium ({predicted_class}). "
            f"The model leaned most on {', '.join(ups) or 'nothing'} to push the estimate up, "
            f"while {', '.join(downs) or 'nothing'} pulled it down. These are what the model "
            f"relies on, not causes of the result.")
    return LLMResult(model=model, text=text, prompt=prompt, input_tokens=_tokens(prompt),
                     output_tokens=_tokens(text), latency_s=time.perf_counter() - t0)
