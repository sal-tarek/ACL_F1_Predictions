"""Streamlit app: chat view + prediction view (Section 5).

Run:  streamlit run app.py
"""
from __future__ import annotations


import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

import config  # noqa: E402
from pipeline import adapters  # noqa: E402
from pipeline import trace_view as tv  # noqa: E402
from pipeline.features import FEATURE_SPEC, CONTEXT_FIELDS, default_values, range_text  # noqa: E402
from pipeline.integration import handle_message  # noqa: E402
from pipeline.logger import TurnLogger  # noqa: E402
from pipeline.prediction import run_prediction  # noqa: E402
from pipeline.session import SessionState  # noqa: E402

st.set_page_config(page_title="F1 Graph-RAG Assistant", page_icon="🏎️", layout="wide")

CHAT, PREDICT = "💬 Chat", "🏁 Podium prediction"
VIEWS = [CHAT, PREDICT]
SOURCE_BADGE = {"message": "🟢 message", "cache": "🔵 cache",
                "clarification": "🟣 clarification", "chat": "🟢 from chat",
                "user": "✏️ edited", "default": "⚪ default"}


@st.cache_resource
def get_logger() -> TurnLogger:
    return TurnLogger(config.LOG_PATH)


@st.cache_resource(show_spinner="Loading name lists and models…")
def warm_up() -> bool:
    """Load Member 1's name lists (and embedding model, if used) once."""
    adapters.warm_up()
    return True


# =============================================================================
# State
# =============================================================================
def blank_prediction_values() -> dict:
    return {**default_values(), "driver": "", "constructor": "", "race": "", "season": None}


def init_state() -> None:
    ss = st.session_state
    ss.setdefault("session", SessionState())
    ss.setdefault("view", CHAT)
    ss.setdefault("pred_values", blank_prediction_values())
    ss.setdefault("pred_source", {k: "default" for k in ss.pred_values})
    ss.setdefault("pred_version", 0)       # bump -> fresh widgets with new values
    ss.setdefault("pred_output", None)
    # A view switch requested by the chat must happen BEFORE the radio widget exists.
    if "_pending_view" in ss:
        ss.view = ss.pop("_pending_view")


def apply_prefill(prefill: dict) -> None:
    """Chat -> prediction view: fill fields from extracted entities; the rest = defaults (gray)."""
    ss = st.session_state
    values, source = blank_prediction_values(), {}
    for k in values:
        source[k] = "default"
    for k, v in prefill.items():
        if k in values:
            values[k] = v
            source[k] = "chat"
    ss.pred_values, ss.pred_source = values, source
    ss.pred_version += 1
    ss.pred_output = None


def go_to_prediction(prefill: dict | None = None) -> None:
    if prefill is not None:
        apply_prefill(prefill)
    st.session_state["_pending_view"] = PREDICT


# =============================================================================
# Sidebar: view switch, model pickers, ENTITY CACHE
# =============================================================================
def sidebar(state: SessionState) -> list[str]:
    with st.sidebar:
        st.title("🏎️ F1 Graph-RAG")
        st.radio("View", VIEWS, key="view", horizontal=True)

        st.subheader("Models to compare")
        a = st.selectbox("Model A", config.MODELS, index=config.MODELS.index(config.DEFAULT_MODELS[0]),
                         key="model_a")
        b = st.selectbox("Model B", config.MODELS, index=config.MODELS.index(config.DEFAULT_MODELS[1]),
                         key="model_b")
        if a == b:
            st.warning("Pick two different models to compare.")
        models = [a] if a == b else [a, b]

        st.subheader("🧠 Entity cache")
        cache = state.cache
        if cache.entities:
            st.dataframe(pd.DataFrame([
                {"slot": k, "value": str(v), "set at turn": cache.updated_turn.get(k)}
                for k, v in cache.entities.items()]), hide_index=True, width="stretch")
        else:
            st.caption("Empty — ask a question to fill it.")
        st.markdown(f"**Cached intent:** `{cache.intent or '—'}`"
                    + (f" (turn {cache.intent_turn})" if cache.intent_turn else ""))
        if state.pending:
            st.info(f"Waiting for clarification: **{state.pending.slot}**"
                    + (f" — options: {', '.join(state.pending.options)}" if state.pending.options else ""))

        st.divider()
        c1, c2 = st.columns(2)
        if c1.button("🆕 New chat", width="stretch"):
            state.reset()
            st.rerun()
        log_path = config.LOG_PATH
        c2.download_button("⬇️ Log", data=log_path.read_bytes() if log_path.exists() else b"",
                           file_name="turns.jsonl", width="stretch",
                           disabled=not log_path.exists())
        st.caption(f"Session `{state.session_id}` · log: `{log_path.name}`")
        st.caption(f"Intent + entities: `{adapters.NLU_SOURCE}`")
    return models


# =============================================================================
# Chat view
# =============================================================================
def render_entities_line(trace: dict) -> None:
    prov = trace.get("provenance", {})
    parts = [f"`{k}` = **{v}** _{SOURCE_BADGE.get(prov.get(k), '')}_"
             for k, v in trace.get("entities", {}).items()]
    if parts:
        st.caption("Entities used: " + " · ".join(parts))


def render_trace(trace: dict, key: str) -> None:
    with st.expander("🔎 Retrieval trace"):
        info = trace.get("intent_info", {})
        st.markdown(f"**Intent:** `{trace['intent']}` — source: *{info.get('source', '?')}*"
                    + (f", score {info['score']}" if info.get("score") is not None else "")
                    + (f", method {info['method']}" if info.get("method") else ""))
        prov = trace.get("provenance", {})
        st.markdown("**Extracted entities**")
        st.dataframe(pd.DataFrame([{"slot": k, "value": str(v), "source": prov.get(k, "")}
                                   for k, v in trace.get("entities", {}).items()]),
                     hide_index=True, width="stretch")

        st.markdown(f"**Template:** `{trace.get('template')}`")
        st.code(trace.get("cypher") or "", language="cypher")
        st.markdown("**Parameters**")
        st.json(trace.get("params", {}))

        graph = trace.get("graph")
        if graph and graph.get("nodes"):
            st.markdown("**Retrieved subgraph**")
            t1, t2, t3, t4 = st.tabs(["Drawing", "Nodes", "Edges", "Relationships"])
            with t1:
                st.graphviz_chart(tv.to_dot(graph))
            with t2:
                st.dataframe(tv.node_table(graph), hide_index=True, width="stretch")
            with t3:
                st.dataframe(tv.edge_table(graph), hide_index=True, width="stretch")
            with t4:
                st.code("\n".join(tv.relationship_statements(graph)), language="text")
        elif trace.get("value") is not None:
            st.metric("Value", trace["value"])

        st.markdown("**Raw results**")
        rows = trace.get("rows") or []
        if rows:
            st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
        else:
            st.caption("No rows returned.")


def render_message(m: dict, i: int) -> None:
    if m["role"] == "user":
        with st.chat_message("user"):
            st.markdown(m["content"])
        return
    with st.chat_message("assistant", avatar="🏎️"):
        kind = m.get("type")
        if kind == "answer":
            cols = st.columns(len(m["answers"]))
            for col, ans in zip(cols, m["answers"]):
                with col:
                    st.markdown(f"**`{ans['model']}`**")
                    if ans["error"]:
                        st.error(config.API_ERROR_TEXT)
                    st.markdown(ans["text"])
            render_entities_line(m["trace"])
            render_trace(m["trace"], key=f"t{i}")
        elif kind == "no_data":
            st.info(m["content"])
            render_entities_line(m["trace"])
            render_trace(m["trace"], key=f"t{i}")
        elif kind == "refusal":
            st.warning(m["content"])          # no retrieval trace on purpose
        elif kind == "clarification":
            st.markdown(f"❓ {m['content']}")
            if m.get("options"):
                st.caption("Reply with a name or a number: "
                           + " · ".join(f"{n}. {o}" for n, o in enumerate(m["options"], 1)))
        elif kind == "route_prediction":
            st.markdown(m["content"])
            render_entities_line(m["trace"])
            if st.button("Open prediction view ↗", key=f"route{i}"):
                go_to_prediction(m["prefill"])
                st.rerun()
        else:
            st.error(m.get("content", ""))


def chat_view(state: SessionState, models: list[str]) -> None:
    st.header("💬 Ask the F1 knowledge graph")
    if not state.messages:
        st.caption("Try: “How many points did Hamilton score in 2019?” → “And in 2020?” → "
                   "“What about Norris?” · “How many wins did Schumacher have in 2004?” · "
                   "“Predict Norris at the 2024 Miami Grand Prix from P3”")
    for i, m in enumerate(state.messages):
        render_message(m, i)

    if prompt := st.chat_input("Ask about drivers, teams, races, pit stops… or ask for a podium prediction"):
        out = handle_message(state, prompt, models, get_logger())
        route = next((m for m in out if m.get("type") == "route_prediction"), None)
        if route:
            go_to_prediction(route["prefill"])
        st.rerun()


# =============================================================================
# Prediction view
# =============================================================================
def _label(text: str, name: str) -> str:
    src = st.session_state.pred_source.get(name, "default")
    return f":gray[{text} — default]" if src == "default" else text


def _mark_edited(name: str, key: str) -> None:
    st.session_state.pred_values[name] = st.session_state[key]
    st.session_state.pred_source[name] = "user"


def shap_figure(contribs: dict):
    items = sorted(contribs.items(), key=lambda kv: kv[1])
    fig, ax = plt.subplots(figsize=(5.5, 0.45 * len(items) + 1))
    ax.barh([k for k, _ in items], [v for _, v in items],
            color=["#d62728" if v < 0 else "#2ca02c" for _, v in items])
    ax.axvline(0, color="#555", linewidth=0.8)
    ax.set_xlabel("Contribution to podium score (local SHAP)")
    ax.set_title("What the model relied on for this row")
    fig.tight_layout()
    return fig


def prediction_view(state: SessionState, models: list[str]) -> None:
    ss = st.session_state
    # Gray out the VALUE of fields still holding defaults (labels end with "— default").
    st.markdown("""<style>
        input[aria-label*="— default"] { color: #9aa0a6 !important; font-style: italic; }
        </style>""", unsafe_allow_html=True)
    st.header("🏁 Podium prediction")
    st.caption("Fields in :gray[gray] use default values (not taken from your message). "
               "Every value can be edited. Out-of-range values are refused.")
    v, vals = ss.pred_version, ss.pred_values

    # ---- context
    st.subheader("Race")
    c = st.columns(4)
    ctx = {}
    for col, name, label, help_ in zip(
            c, CONTEXT_FIELDS, ["Driver", "Constructor", "Grand Prix", "Season"],
            ["Full name, e.g. Lando Norris", "e.g. McLaren", "e.g. Miami Grand Prix",
             "Year of the race (used for graph facts before the race date and the actual finish)"]):
        key = f"ctx_{name}_{v}"
        with col:
            if name == "season":
                ctx[name] = st.number_input(_label(label, name), value=vals.get(name), step=1,
                                            format="%d", help=help_, key=key,
                                            on_change=_mark_edited, args=(name, key))
            else:
                ctx[name] = st.text_input(_label(label, name), value=vals.get(name) or "",
                                          help=help_, key=key,
                                          on_change=_mark_edited, args=(name, key))

    # ---- features
    st.subheader("Pre-race features")
    raw = {}
    cols = st.columns(2)
    for i, spec in enumerate(FEATURE_SPEC):
        name, key = spec["name"], f"feat_{spec['name']}_{v}"
        val = vals.get(name)
        is_int = spec["type"] == "int"
        if val is not None:
            val = int(val) if is_int and float(val).is_integer() else float(val)
            if is_int and isinstance(val, float):
                is_int = False  # let a bad pre-filled value show, validation will refuse it
        with cols[i % 2]:
            raw[name] = st.number_input(
                _label(f"{spec['label']} ({range_text(spec)})", name),
                value=val, step=1 if is_int else 0.5, format="%d" if is_int else "%.1f",
                help=f"{spec['help']} Valid range: {range_text(spec)}.",
                key=key, on_change=_mark_edited, args=(name, key))

    b1, b2, _ = st.columns([1, 1, 4])
    if b1.button("🔮 Predict", type="primary", width="stretch"):
        ss.pred_output = run_prediction(state, get_logger(), ctx, raw, models[0])
    if b2.button("↺ Reset", width="stretch"):
        apply_prefill({})
        st.rerun()

    out = ss.pred_output
    if not out:
        return
    if out.get("errors"):
        st.error("**Cannot predict — please fix these values:**\n\n"
                 + "\n".join(f"- {e}" for e in out["errors"]))
        return

    r = out["result"]
    m1, m2, m3 = st.columns(3)
    m1.metric("Podium probability", f"{r.probability:.1%}")
    m2.metric("Predicted class", r.predicted_class, help=f"Threshold {r.threshold:.2f} (from Milestone 1)")
    m3.metric("Actual finish", f"P{r.actual_finish}" if r.actual_finish else "Unknown",
              help="Shown when the race is in the data.")

    left, right = st.columns(2)
    with left:
        st.pyplot(shap_figure(r.contributions))
    with right:
        exp = out["explanation"]
        st.markdown(f"**Explanation** · `{exp['model']}`")
        if exp["error"]:
            st.error(config.API_ERROR_TEXT)
        st.markdown(exp["text"])
        if r.graph_facts:
            st.markdown("**Pre-race facts from the knowledge graph**")
            for f in r.graph_facts:
                st.markdown(f"- {f}")


# =============================================================================
def main() -> None:
    warm_up()
    init_state()
    state: SessionState = st.session_state.session
    models = sidebar(state)
    if st.session_state.view == CHAT:
        chat_view(state, models)
    else:
        prediction_view(state, models)


main()
