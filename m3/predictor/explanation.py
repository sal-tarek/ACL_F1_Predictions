"""Member 2: the prompt for the podium-prediction explanation.

Split agreed in step 1: this module WRITES the prompt; Member 3's explain_prediction()
SENDS it (same inputs as its signature, nothing else needed):

    from predictor.explanation import build_explanation_prompt
    p = build_explanation_prompt(context, features, probability, predicted_class,
                                 contributions, graph_facts)
    # p["system"] -> system message, p["user"] -> user message

Brief rules carried by the prompt: say up or down and roughly how much; fan-readable;
never present a contribution as a cause; use only the values given (nothing invented);
graph facts only from races before this one (predictor/facts.py guarantees that);
include the Milestone 1 global SHAP findings.
"""
from __future__ import annotations

from pipeline.features import FEATURE_BY_NAME

from . import model as M

PLAIN = {f: spec["label"].lower() for f, spec in FEATURE_BY_NAME.items()} | {
    "has_quali_data": "whether the race has qualifying times in the data",
    "has_pace_data": "whether the race has lap times in the data",
    # MS1 counts every earlier entry (a withdrawal too); the graph facts count real starts only
    "career_starts": "career race entries before this race (withdrawals included)",
}

# |SHAP| in log-odds -> words (the same cut-offs for every prediction)
STRONG, MODERATE, SLIGHT = 0.5, 0.15, 0.03

SYSTEM = """You explain one podium prediction made by a machine-learning model to a Formula 1 fan.

Rules:
1. Use only the numbers and facts given below. Do not add anything from your own knowledge: not the race result, not the weather, not news about the driver or team. A value marked "not in the data" is a stand-in: never present it as a real measurement.
2. Start with the podium probability, the threshold and the predicted class.
3. Then say which factors pushed the probability UP and which pushed it DOWN, and roughly how much, using the size words given (strongly, moderately, slightly). Mention at most 3 factors up and 3 down.
4. Never present a factor as a cause of the result. Say "the model relied on", "pushed the estimate up", "counted against". Never write "because", "caused", "led to", "made him", "thanks to", "due to".
5. The background facts were NOT model inputs. You may use at most two of them as context, introduced as background (for example "For context, ..."), never as a reason for the probability.
6. Use the plain names given for the factors, never code names like grid_clean, and do not explain SHAP itself.
7. Write 4 to 6 short sentences in plain English, no lists, no headings."""


def _size(v: float) -> str:
    a = abs(v)
    return "strongly" if a >= STRONG else "moderately" if a >= MODERATE else "slightly" if a >= SLIGHT else "hardly"


def _value(f: str, v: float) -> str:
    spec = FEATURE_BY_NAME.get(f)
    if spec is None:                                   # the two data flags
        return "yes" if v >= 0.5 else "no"
    if spec["unit"] in ("slot", "position"):
        return f"P{int(round(v))}"
    if spec["type"] == "int":
        return f"{int(round(v))}" if f == "career_starts" else f"{int(round(v))} {spec['unit']}"
    if spec["unit"] == "share":                       # a rate 0-1, or a difference of rates
        return f"{v:+.2f} (above 0 = less reliable)" if f == "team_mech_rel" else f"{v:.2f} (out of 1)"
    if spec["unit"] == "ratio":
        return f"{v:.3f} (1 = the field's average lap time, below 1 = faster)"
    return f"{v:.2f}{spec['unit']}"


def _filled(context: dict, features: dict) -> set:
    """Features whose value did not exist for this race in the data (MS1 filled it) and that the
    user left unchanged: the prompt must not present those as real measurements."""
    row = M.known_row(context.get("driver"), context.get("race"), context.get("season"))
    if row is None:
        return set()
    return {f for f in M.form_features() if f in features and f"raw_{f}" in row.index
            and row[f"raw_{f}"] != row[f"raw_{f}"] and abs(float(features[f]) - float(row[f])) < 1e-9}


def top_pushes(contributions: dict, k: int = 3) -> dict:
    """The k strongest pushes up and down (|value| >= SLIGHT), with plain names and size words.
    The prompt lists exactly these, so a faithful explanation names exactly these."""
    order = sorted(contributions.items(), key=lambda kv: -abs(kv[1]))
    pick = lambda keep: [{"feature": f, "plain": PLAIN[f], "value": round(float(v), 4), "size": _size(v)}  # noqa: E731
                         for f, v in order if keep(v)][:k]
    return {"up": pick(lambda v: v >= SLIGHT), "down": pick(lambda v: v <= -SLIGHT)}


def global_findings() -> str:
    """The MS1 global SHAP findings for C-GB (test seasons 2022-2024), in plain words."""
    g = M.global_shap()
    ranked = [(f, v) for f, v in g["mean_abs_shap"].items() if v >= 0.01]
    top = ", ".join(f"{PLAIN[f]} ({v:.2f})" for f, v in ranked)
    grid = g["average_contribution_by_value"]["grid_clean"]
    lines = [
        "Across all drivers in the 2022-2024 test races (Milestone 1), the model's average push "
        f"size per factor was: {top}. Every other factor averaged under 0.01, so it barely matters.",
        "Starting grid slot, average push per slot group: " + ", ".join(f"{k} {v:+.2f}" for k, v in grid.items()) + ".",
    ]
    return "\n".join(lines)


def build_explanation_prompt(context: dict, features: dict, probability: float, predicted_class: str,
                             contributions: dict, graph_facts: list) -> dict:
    """{"system": ..., "user": ...} for one prediction (see the module docstring)."""
    threshold = float(M.meta()["threshold"])
    driver = context.get("driver") or "this driver"
    race = " ".join(str(x) for x in (context.get("season"), context.get("race")) if x) or "this race"
    team = f" ({context['constructor']})" if context.get("constructor") else ""

    pushes = top_pushes(contributions)
    push = lambda items: "\n".join(f"- {x['plain']}: {x['size']} ({x['value']:+.2f})" for x in items) or "- none"  # noqa: E731

    filled = _filled(context, features)
    values = "\n".join(f"- {PLAIN[f]}: {_value(f, float(features[f]))}"
                       + (" [not in the data for this race: a standard stand-in value]" if f in filled else "")
                       for f in M.form_features() if f in features)
    facts = "\n".join(f"- {x}" for x in graph_facts) or "- none available"
    user = f"""Prediction
- Driver: {driver}{team}, {race}
- Podium probability: {probability:.1%}
- Threshold (chosen in Milestone 1 on the 2019-2021 seasons): {threshold:.1%}
- Predicted class: {predicted_class}

The model's input values for this driver
{values}

What pushed this probability (model-score units; size words: strongly >= {STRONG}, moderately >= {MODERATE}, slightly >= {SLIGHT})
Up:
{push(pushes['up'])}
Down:
{push(pushes['down'])}

How the model behaves in general (Milestone 1 global findings)
{global_findings()}

Background facts from the knowledge graph, races before this one only (not model inputs)
{facts}

Write the explanation now."""
    return {"system": SYSTEM, "user": user}


def prompt_text(prompt: dict) -> str:
    """One string for the turn log."""
    return f"[system]\n{prompt['system']}\n\n[user]\n{prompt['user']}"
