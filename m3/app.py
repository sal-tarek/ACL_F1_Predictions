"""Streamlit app: chat view + prediction view (Section 5).

Run (from inside m3/):  streamlit run app.py

The screens only call the pipeline and display what it returns: no graph,
LLM or model logic lives here. Look and feel is in ui/ (theme, charts).
"""
from __future__ import annotations

import re
import time

import pandas as pd
import streamlit as st

import config
from pipeline import adapters
from pipeline import trace_view as tv
from pipeline.features import FEATURE_SPEC, CONTEXT_FIELDS, default_values, range_text
from pipeline.integration import handle_message
from pipeline.logger import TurnLogger
from pipeline.prediction import run_prediction
from pipeline.session import SessionState
from ui import charts, theme

st.set_page_config(page_title="F1 Pit Wall · Graph-RAG", page_icon="🏎️", layout="wide")

CHAT, PREDICT = "💬 Chat", "🏁 Podium prediction"
VIEWS = [CHAT, PREDICT]
EXAMPLES = [
    "How many wins did Hamilton have at Silverstone before 2020?",
    "How reliable was Williams between 2014 and 2021?",
    "Who finished ahead more often, Norris or Ricciardo at McLaren?",
    "Who won the 2019 German Grand Prix?",
    "Predict Norris at the 2024 Miami Grand Prix from P3",
    "What's the weather in Cairo today?",
]


@st.cache_resource
def get_logger() -> TurnLogger:
    return TurnLogger(config.LOG_PATH)


@st.cache_resource(show_spinner="Loading name lists and models…")
def warm_up() -> bool:
    """Load Member 1's name lists (and embedding model, if used) once."""
    adapters.warm_up()
    return True


def show_html_page(html: str, height: int) -> None:
    """Embed a full HTML page. st.iframe (Streamlit >= 1.68) replaces the
    deprecated components.html; keep the old call for older versions."""
    if hasattr(st, "iframe"):
        st.iframe(html, height=height)
    else:
        import streamlit.components.v1 as components
        components.html(html, height=height)


def fast_mode() -> bool:
    return bool(st.session_state.get("fast_mode", False))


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
    # Toasts queued by the previous run (st.rerun would swallow them).
    for msg in ss.pop("_toasts", []):
        st.toast(msg, icon="🧠")


def apply_prefill(prefill: dict) -> None:
    """Chat -> prediction view: fill fields from extracted entities; the rest = defaults (grey).

    A race in the data first fills the 9 features with the values the MS1 model used
    (grey, "from MS1 data"); what the message says (e.g. "from P3") then overrides them."""
    ss = st.session_state
    prefill = dict(prefill)
    if "grid_position" in prefill:                     # chat slot -> the model's feature name
        prefill["grid_clean"] = prefill.pop("grid_position")
    values = blank_prediction_values()
    source = {k: "default" for k in values}
    known = adapters.known_race_features(prefill.get("driver"), prefill.get("race"), prefill.get("season"))
    for k, v in (known or {}).items():
        if k in values and (k != "constructor" or not prefill.get("constructor")):
            values[k] = v
            source[k] = "data"
    for k, v in prefill.items():
        if k in values and v is not None:
            values[k] = v
            source[k] = "chat"
    ss.pred_values, ss.pred_source = values, source
    ss.pred_version += 1
    ss.pred_output = None


def go_to_prediction(prefill: dict | None = None) -> None:
    if prefill is not None:
        apply_prefill(prefill)
    st.session_state["_pending_view"] = PREDICT


def cache_changes(before: dict, after: dict) -> list[str]:
    """One toast per turn, e.g. 'Cache: season → 2016 · year_from, year_to cleared'."""
    changed = [f"{k} → {v}" for k, v in after.items() if before.get(k) != v]
    cleared = [k for k in before if k not in after]
    if cleared:
        changed.append(", ".join(cleared) + " cleared")
    return ["Cache: " + " · ".join(changed)] if changed else []


# =============================================================================
# Sidebar: view switch, models, ENTITY CACHE
# =============================================================================
def sidebar(state: SessionState) -> list[str]:
    with st.sidebar:
        st.markdown("### 🏎️ Pit Wall")
        st.radio("View", VIEWS, key="view", horizontal=True)
        st.toggle("⚡ Fast demo mode", key="fast_mode",
                  help="Turns off the animations (lights, streaming, podium) for a quick live demo.")

        st.markdown('<div class="f1-label">Models to compare</div>', unsafe_allow_html=True)
        a = st.selectbox("Model A", config.MODELS, index=config.MODELS.index(config.DEFAULT_MODELS[0]),
                         key="model_a")
        b = st.selectbox("Model B", config.MODELS, index=config.MODELS.index(config.DEFAULT_MODELS[1]),
                         key="model_b")
        if a == b:
            st.warning("Pick two different models to compare.")
        models = [a] if a == b else [a, b]

        st.markdown('<div class="f1-label">🧠 Entity cache</div>', unsafe_allow_html=True)
        cache = state.cache
        if cache.entities:
            st.markdown(theme.cache_html(cache.entities, cache.updated_turn, cache.intent_turn),
                        unsafe_allow_html=True)
        else:
            st.caption("Empty: ask a question to fill it.")
        intent_html = (f'<span class="f1-intent">{cache.intent}</span> '
                       f'<span style="color:#9A9AAB;font-size:12px">turn {cache.intent_turn}</span>'
                       if cache.intent else '<span style="color:#9A9AAB">none yet</span>')
        st.markdown('<div class="f1-label">Cached intent</div>' + intent_html, unsafe_allow_html=True)
        if state.pending:
            st.info(f"Waiting for your answer: **{state.pending.slot}**"
                    + (f": {', '.join(state.pending.options)}" if state.pending.options else ""))

        st.divider()
        c1, c2 = st.columns(2)
        if c1.button("🆕 New chat", width="stretch"):
            state.reset()
            st.rerun()
        log_path = config.LOG_PATH
        c2.download_button("⬇️ Log", data=log_path.read_bytes() if log_path.exists() else b"",
                           file_name="turns.jsonl", width="stretch",
                           disabled=not log_path.exists())
        st.caption(f"Session `{state.session_id}` · log `{log_path.name}`  \n"
                   f"Intent + entities: `{adapters.NLU_SOURCE}`  \n"
                   f"Retrieval: `{adapters.RETRIEVAL_SOURCE}`  \n"
                   f"Prediction: `{adapters.PREDICT_SOURCE}`")
    return models


# =============================================================================
# Chat view
# =============================================================================
def _words(text: str):
    for tok in re.findall(r"\S+\s*|\s+", text):
        yield tok
        time.sleep(0.018)


def render_entities_line(trace: dict) -> None:
    used = trace.get("used", trace.get("entities", {}))
    if used:
        st.markdown('<div class="f1-label">Used in the query</div>'
                    + theme.chips_html(used, trace.get("provenance", {})), unsafe_allow_html=True)


def render_trace(trace: dict, key: str, interactive_default: bool) -> None:
    with st.expander("🔎 Retrieval trace"):
        info = trace.get("intent_info", {})
        st.markdown(f"**Intent:** `{trace['intent']}` · source: *{info.get('source', '?')}*"
                    + (f" · score {info['score']}" if info.get("score") is not None else "")
                    + (f" · method `{info['method']}`" if info.get("method") else ""))
        prov, used = trace.get("provenance", {}), trace.get("used", {})
        st.markdown("**Extracted entities** (message, cache or clarification)")
        st.dataframe(pd.DataFrame([{"slot": k, "value": str(v), "source": prov.get(k, ""),
                                    "used in query": "✓" if k in used else ""}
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
                live = st.toggle("Interactive (drag nodes, zoom, hover)", value=interactive_default,
                                 key=f"live_{key}")
                html = charts.subgraph_html(graph) if live else None
                if html:
                    show_html_page(html, height=440)
                else:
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


def render_message(m: dict, i: int, latest_graph: int | None) -> None:
    if m["role"] == "user":
        with st.chat_message("user", avatar="🧑"):
            st.markdown(m["content"])
        return
    stream = (not fast_mode()) and m.get("turn") == st.session_state.get("_stream_turn")
    with st.chat_message("assistant", avatar="🏎️"):
        kind = m.get("type")
        if kind == "answer":
            cols = st.columns(len(m["answers"]))
            for col, ans in zip(cols, m["answers"]):
                with col:
                    st.markdown(theme.model_tag(ans["model"]), unsafe_allow_html=True)
                    if ans["error"]:
                        st.error(config.API_ERROR_TEXT)
                    if stream:
                        st.write_stream(_words(ans["text"]))
                    else:
                        st.markdown(ans["text"])
            render_entities_line(m["trace"])
            render_trace(m["trace"], key=f"t{i}", interactive_default=(i == latest_graph))
        elif kind == "no_data":
            st.info(m["content"])
            render_entities_line(m["trace"])
            render_trace(m["trace"], key=f"t{i}", interactive_default=False)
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


def _queue(prompt: str) -> None:
    st.session_state["_queued"] = prompt


def process(state: SessionState, prompt: str, models: list[str]) -> None:
    """Show the message and a lights-out loader while the pipeline runs."""
    ss = st.session_state
    with st.chat_message("user", avatar="🧑"):
        st.markdown(prompt)
    before = dict(state.cache.entities)
    with st.chat_message("assistant", avatar="🏎️"):
        if fast_mode():
            with st.spinner("Querying the knowledge graph…"):
                out = handle_message(state, prompt, models, get_logger())
        else:
            slot = st.empty()
            slot.markdown(theme.lights_html("LIGHTS OUT · QUERYING THE GRAPH"), unsafe_allow_html=True)
            t0 = time.perf_counter()
            out = handle_message(state, prompt, models, get_logger())
            time.sleep(max(0.0, 1.0 - (time.perf_counter() - t0)))  # let the lights finish a cycle
    ss["_toasts"] = cache_changes(before, state.cache.entities)
    ss["_stream_turn"] = state.turn
    route = next((m for m in out if m.get("type") == "route_prediction"), None)
    if route:
        go_to_prediction(route["prefill"])
    st.rerun()


def chat_view(state: SessionState, models: list[str]) -> None:
    theme.banner("Ask about drivers, teams, races, qualifying, pit stops and seasons. "
                 "Answers come only from the knowledge graph.")
    if not state.messages:
        st.markdown('<div class="f1-label">Try one</div>', unsafe_allow_html=True)
        cols = st.columns(3)
        for n, ex in enumerate(EXAMPLES):
            cols[n % 3].button(ex, key=f"ex{n}", width="stretch", on_click=_queue, args=(ex,))

    graph_msgs = [i for i, m in enumerate(state.messages)
                  if m.get("type") == "answer" and (m.get("trace") or {}).get("graph")]
    latest_graph = graph_msgs[-1] if graph_msgs else None
    for i, m in enumerate(state.messages):
        render_message(m, i, latest_graph)
    st.session_state["_stream_turn"] = None   # stream each answer once only

    prompt = st.chat_input("Ask about drivers, teams, races, pit stops… or ask for a podium prediction")
    prompt = prompt or st.session_state.pop("_queued", None)
    if prompt:
        process(state, prompt, models)


# =============================================================================
# Prediction view
# =============================================================================
def _label(text: str, name: str) -> str:
    src = st.session_state.pred_source.get(name, "default")
    if src == "data":
        return f":gray[{text} — from MS1 data]"
    return f":gray[{text} — default]" if src == "default" else text


def _mark_edited(name: str, key: str) -> None:
    st.session_state.pred_values[name] = st.session_state[key]
    st.session_state.pred_source[name] = "user"


def prediction_view(state: SessionState, models: list[str]) -> None:
    ss = st.session_state
    theme.banner("Saved Milestone 1 model · live local explanation · pre-race facts from the graph")
    st.caption("Fields in :gray[grey] were not taken from your message: either the values the Milestone 1 "
               "model used for this race (from MS1 data) or a default. Every value can be edited. "
               "Missing or out-of-range values are refused.")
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
                is_int = False  # let a bad pre-filled value show; validation will refuse it
        with cols[i % 2]:
            raw[name] = st.number_input(
                _label(f"{spec['label']} ({range_text(spec)})", name),
                value=val, step=1 if is_int else spec.get("step", 0.5),
                format="%d" if is_int else spec.get("format", "%.1f"),
                help=f"{spec['help']} Valid range: {range_text(spec)}.",
                key=key, on_change=_mark_edited, args=(name, key))

    b1, b2, b3, _ = st.columns([1, 1, 1.4, 2.6])
    if b1.button("🔮 Predict", type="primary", width="stretch"):
        ss.pred_output = run_prediction(state, get_logger(), ctx, raw, models[0])
    if b2.button("↺ Reset", width="stretch"):
        apply_prefill({})
        st.rerun()
    if b3.button("📥 Fill from data", width="stretch",
                 help="Driver + Grand Prix + season of a race in 1950-2024: load the values the "
                      "Milestone 1 model used for it."):
        found = adapters.known_race_features(ctx.get("driver"), ctx.get("race"), ctx.get("season"))
        if found:
            apply_prefill({k: v for k, v in ctx.items() if v not in (None, "")})
            st.rerun()
        st.warning("That driver did not start that race in the data (1950-2024): type the values instead.")

    out = ss.pred_output
    if not out:
        return
    if out.get("errors"):
        st.error("**Cannot predict: please fix these values.**\n\n"
                 + "\n".join(f"- {e}" for e in out["errors"]))
        return

    r = out["result"]
    st.divider()
    g, p = st.columns([1.1, 1])
    with g:
        st.plotly_chart(charts.gauge(r.probability, r.threshold), width="stretch",
                        config={"displayModeBar": False})
    with p:
        st.markdown(theme.podium_html(ctx.get("driver"), r.predicted_class == "Podium", r.probability),
                    unsafe_allow_html=True)
        m1, m2, m3 = st.columns(3)
        m1.metric("Predicted class", r.predicted_class, help=f"Threshold {r.threshold:.2f} (from Milestone 1)")
        m2.metric("Actual finish", f"P{r.actual_finish}" if r.actual_finish else "Unknown",
                  help="Shown when the race is in the data.")
        rr = getattr(r, "race_rank", None)
        m3.metric("Model's pre-race rank", f"{rr['rank']} of {rr['field']}" if rr else "Unknown",
                  help="The model's guess before the race, not the finishing position: this driver's "
                       "podium probability ranked against every driver of the same race (races in the "
                       "data only). The model scores one driver at a time, so it can call more or "
                       "fewer than 3 drivers 'podium'.")
        if rr:
            st.caption(f"Model's pre-race top 3: {', '.join(rr['top3'])}. "
                       f"{rr['above_threshold']} of {rr['field']} drivers are above the threshold.")

    left, right = st.columns(2)
    with left:
        st.plotly_chart(charts.shap_bars(r.contributions), width="stretch",
                        config={"displayModeBar": False})
    with right:
        exp = out["explanation"]
        st.markdown(theme.model_tag(exp["model"]), unsafe_allow_html=True)
        if exp["error"]:
            st.error(config.API_ERROR_TEXT)
        st.markdown(exp["text"])
        if r.graph_facts:
            st.markdown('<div class="f1-label">Pre-race facts from the knowledge graph</div>',
                        unsafe_allow_html=True)
            for f in r.graph_facts:
                st.markdown(f"- {f}")


# =============================================================================
def main() -> None:
    warm_up()
    init_state()
    theme.inject_css(fast_mode())
    state: SessionState = st.session_state.session
    models = sidebar(state)
    if st.session_state.view == CHAT:
        chat_view(state, models)
    else:
        prediction_view(state, models)


main()
