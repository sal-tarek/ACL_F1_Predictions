"""Look and feel: CSS, banner, entity chips, lights-out loader, podium reveal.

All HTML here is built from escaped strings (values can come from the user's
message or the data), and nothing here hides what the brief requires: the
cache, the trace, the model ids and the error text are plain Streamlit elements.
"""
from __future__ import annotations

from html import escape

import streamlit as st

RED = "#E10600"

# Constructor colours (approximate livery colours). Unknown teams get grey.
TEAM_COLOURS = {
    "ferrari": "#DC0000", "mercedes": "#00D2BE", "red bull": "#3671C6",
    "mclaren": "#FF8700", "williams": "#005AFF", "aston martin": "#229971",
    "alpine": "#0093CC", "haas": "#B6BABD", "sauber": "#52E252", "kick sauber": "#52E252",
    "alfa romeo": "#A42134", "rb": "#6692FF", "alphatauri": "#5E8FAA", "toro rosso": "#469BFF",
    "renault": "#FFD800", "racing point": "#F596C8", "force india": "#F596C8",
    "lotus f1": "#FFB800", "brawn": "#C8FF00", "toyota": "#CC0000", "jordan": "#F9D71C",
    "benetton": "#46B4E6", "bmw sauber": "#6CD3FF", "minardi": "#191919",
}
NODE_COLOURS = {"Driver": "#3B82F6", "Constructor": "#F59E0B", "Race": "#22C55E",
                "Circuit": "#A855F7", "Result": "#6B7280", "Season": "#EF4444",
                "PitStop": "#14B8A6", "Status": "#F97316", "Qualifying": "#EAB308"}
SOURCE_STYLE = {  # provenance -> (label, colour)
    "message": ("message", "#22C55E"), "cache": ("cache", "#3B82F6"),
    "clarification": ("clarified", "#A855F7"), "chat": ("from chat", "#22C55E"),
    "user": ("edited", "#F59E0B"), "default": ("default", "#6B7280"),
}


def team_colour(name: str) -> str | None:
    n = (name or "").lower()
    for key, colour in TEAM_COLOURS.items():
        if n == key or n.startswith(key + " ") or n.startswith(key + "-"):
            return colour
    return None


# ---------------------------------------------------------------------------- CSS
_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Titillium+Web:wght@400;600;700;900&family=JetBrains+Mono:wght@400;600&display=swap');
:root { --f1-red: #E10600; --f1-line: #2A2A36; --f1-muted: #9A9AAB; --f1-card: #16161E; }
html, body, p, li, label, input, textarea, button, .stMarkdown, .stChatMessage {
  font-family: 'Titillium Web', 'Segoe UI', sans-serif; }
/* keep Streamlit's icon font (icons are ligatures and would show as words) */
[data-testid="stIconMaterial"], .material-symbols-rounded { font-family: 'Material Symbols Rounded' !important; }
h1, h2, h3 { font-family: 'Titillium Web', sans-serif !important; font-weight: 900 !important;
             letter-spacing: .01em; text-transform: uppercase; }
code, pre, [data-testid="stMetricValue"] { font-family: 'JetBrains Mono', monospace !important; }
[data-testid="stMetricValue"] { color: #fff; }
.block-container { padding-top: 1.2rem; }

/* ---------- banner ---------- */
.f1-banner { position: relative; overflow: hidden; border-radius: 14px; padding: 18px 22px 16px;
  background: linear-gradient(100deg, #1B1B24 0%, #121219 55%, #2A0605 100%);
  border: 1px solid var(--f1-line); margin-bottom: 14px; }
.f1-banner::before { content: ""; position: absolute; right: -40px; top: 0; bottom: 0; width: 260px;
  background: repeating-conic-gradient(#ffffff14 0 25%, transparent 0 50%) 0 0 / 22px 22px;
  transform: skewX(-18deg); }
.f1-banner .speed { position: absolute; left: 0; bottom: 0; height: 4px; width: 100%;
  background: linear-gradient(90deg, var(--f1-red), #ff5a4f 40%, transparent);
  animation: f1-speed 2.8s ease-in-out infinite; transform-origin: left; }
@keyframes f1-speed { 0% { transform: scaleX(0); opacity: .2 } 60% { transform: scaleX(1); opacity: 1 }
                      100% { transform: scaleX(1); opacity: 0 } }
.f1-banner .eyebrow { font: 600 12px 'JetBrains Mono', monospace; color: var(--f1-red);
  letter-spacing: .18em; text-transform: uppercase; }
.f1-banner .title { font: 900 30px/1.1 'Titillium Web', sans-serif; text-transform: uppercase; color: #fff; }
.f1-banner .title span { color: var(--f1-red); }
.f1-banner .sub { color: var(--f1-muted); font-size: 14px; margin-top: 2px; }
.f1-live { display: inline-flex; align-items: center; gap: 6px; font: 600 11px 'JetBrains Mono', monospace;
  color: #fff; background: #ffffff10; border: 1px solid var(--f1-line); border-radius: 99px;
  padding: 2px 9px; margin-left: 8px; vertical-align: middle; }
.f1-live i { width: 7px; height: 7px; border-radius: 50%; background: var(--f1-red);
  animation: f1-pulse 1.4s infinite; }
@keyframes f1-pulse { 0%,100% { opacity: 1 } 50% { opacity: .25 } }

/* ---------- chips ---------- */
.f1-chips { display: flex; flex-wrap: wrap; gap: 6px; margin: 2px 0 6px; }
.f1-chip { display: inline-flex; align-items: center; gap: 6px; padding: 3px 10px 3px 4px;
  border-radius: 99px; background: #1D1D27; border: 1px solid var(--f1-line); font-size: 13px; }
.f1-chip .k { font: 600 10.5px 'JetBrains Mono', monospace; text-transform: uppercase; color: #0E0E13;
  background: var(--c, #6B7280); border-radius: 99px; padding: 1px 7px; }
.f1-chip .v { color: #fff; font-weight: 600; }
.f1-chip .s { color: var(--f1-muted); font-size: 11px; }
.f1-chip .team { width: 4px; height: 14px; border-radius: 2px; }
.f1-label { font: 600 11px 'JetBrains Mono', monospace; letter-spacing: .1em; color: var(--f1-muted);
  text-transform: uppercase; margin: 6px 0 2px; }

/* ---------- sidebar cache ---------- */
.f1-cache { display: flex; flex-direction: column; gap: 6px; }
.f1-slot { display: grid; grid-template-columns: 88px 1fr auto; align-items: center; gap: 8px;
  background: #17171F; border: 1px solid var(--f1-line); border-left: 3px solid var(--c, #3B82F6);
  border-radius: 8px; padding: 6px 9px; font-size: 13.5px; }
.f1-slot .k { font: 600 10.5px 'JetBrains Mono', monospace; text-transform: uppercase; color: var(--f1-muted); }
.f1-slot .v { color: #fff; font-weight: 600; overflow-wrap: anywhere; }
.f1-slot .t { font: 11px 'JetBrains Mono', monospace; color: var(--f1-muted); }
.f1-slot.new { animation: f1-flash 1.6s ease-out 1; }
@keyframes f1-flash { 0% { background: #E1060055; border-color: var(--f1-red) } 100% { background: #17171F } }
.f1-intent { font: 600 12px 'JetBrains Mono', monospace; color: #fff; background: #E1060022;
  border: 1px solid #E1060066; border-radius: 6px; padding: 3px 8px; display: inline-block; }

/* ---------- answers ---------- */
.f1-model { display: inline-flex; align-items: center; gap: 8px; font: 600 12px 'JetBrains Mono', monospace;
  color: #fff; background: #1D1D27; border: 1px solid var(--f1-line); border-left: 3px solid var(--f1-red);
  border-radius: 6px; padding: 3px 9px; margin-bottom: 6px; }
.f1-model b { color: var(--f1-red); }
[data-testid="stChatMessage"] { border-radius: 12px; }

/* ---------- lights out ---------- */
.f1-lights { display: flex; align-items: center; gap: 14px; padding: 6px 0; }
.f1-gantry { display: flex; gap: 8px; background: #0A0A0E; padding: 8px 10px; border-radius: 10px;
  border: 1px solid var(--f1-line); }
.f1-gantry i { width: 20px; height: 20px; border-radius: 50%; background: #2A1414;
  box-shadow: inset 0 0 6px #000; animation: f1-light 2.6s infinite; }
.f1-gantry i:nth-child(1) { animation-delay: 0s } .f1-gantry i:nth-child(2) { animation-delay: .3s }
.f1-gantry i:nth-child(3) { animation-delay: .6s } .f1-gantry i:nth-child(4) { animation-delay: .9s }
.f1-gantry i:nth-child(5) { animation-delay: 1.2s }
@keyframes f1-light { 0% { background: #2A1414; box-shadow: inset 0 0 6px #000 }
  8%, 62% { background: #FF1E10; box-shadow: 0 0 14px #FF1E10, inset 0 0 4px #fff6 }
  66%, 100% { background: #2A1414; box-shadow: inset 0 0 6px #000 } }
.f1-lights .msg { font: 600 13px 'JetBrains Mono', monospace; color: var(--f1-muted); letter-spacing: .08em; }

/* ---------- podium reveal ---------- */
.f1-podium { display: flex; align-items: flex-end; justify-content: center; gap: 8px; height: 170px;
  padding-top: 10px; }
.f1-podium .step { width: 92px; border-radius: 8px 8px 0 0; display: flex; flex-direction: column;
  align-items: center; justify-content: flex-start; padding-top: 8px; font: 900 26px 'Titillium Web', 'Segoe UI', sans-serif;
  color: #0E0E13; transform-origin: bottom; animation: f1-rise .9s cubic-bezier(.2,.9,.3,1.2) both; }
.f1-podium .p1 { height: 120px; background: linear-gradient(#FFD54A, #C9A227); animation-delay: .5s }
.f1-podium .p2 { height: 88px; background: linear-gradient(#E5E7EB, #9CA3AF); animation-delay: .25s }
.f1-podium .p3 { height: 66px; background: linear-gradient(#E3A272, #A0643A); animation-delay: 0s }
@keyframes f1-rise { from { transform: scaleY(0); opacity: 0 } to { transform: scaleY(1); opacity: 1 } }
.f1-podium-name { margin-top: 10px; text-align: center; font: 900 20px 'Titillium Web', 'Segoe UI', sans-serif; text-transform: uppercase; color: #fff;
  animation: f1-fade .6s 1.2s both; }
.f1-podium-name small { display: block; font: 600 11px 'JetBrains Mono', Consolas, monospace; color: var(--f1-muted);
  letter-spacing: .12em; }
@keyframes f1-fade { from { opacity: 0; transform: translateY(6px) } to { opacity: 1; transform: none } }
.f1-nopodium { text-align: center; padding: 30px 10px; border: 1px dashed var(--f1-line); border-radius: 12px;
  color: var(--f1-muted); font: 600 15px 'Titillium Web', 'Segoe UI', sans-serif; animation: f1-fade .6s both; }
.f1-nopodium b { display: block; color: #fff; font-size: 20px; text-transform: uppercase; }

/* default (not from chat) fields in the prediction form */
input[aria-label*="— default"] { color: #8A8A99 !important; font-style: italic; }
</style>
"""
_NO_ANIMATION = """<style>*, *::before, *::after { animation: none !important; transition: none !important; }
.f1-podium .step { transform: none !important; opacity: 1 !important; }</style>"""


def inject_css(fast_mode: bool) -> None:
    st.markdown(_CSS + (_NO_ANIMATION if fast_mode else ""), unsafe_allow_html=True)


def banner(subtitle: str) -> None:
    st.markdown(f"""<div class="f1-banner"><div class="eyebrow">ACL Milestone 3 · Graph-RAG
<span class="f1-live"><i></i>LIVE</span></div>
<div class="title">F1 <span>Pit Wall</span> Assistant</div>
<div class="sub">{escape(subtitle)}</div><div class="speed"></div></div>""", unsafe_allow_html=True)


def chips_html(entities: dict, provenance: dict) -> str:
    out = []
    for k, v in entities.items():
        label, colour = SOURCE_STYLE.get(provenance.get(k, ""), ("", "#6B7280"))
        team = team_colour(str(v)) if k == "constructor" else None
        bar = f'<span class="team" style="background:{team}"></span>' if team else ""
        out.append(f'<span class="f1-chip" style="--c:{colour}"><span class="k">{escape(k)}</span>'
                   f'{bar}<span class="v">{escape(str(v))}</span><span class="s">{escape(label)}</span></span>')
    return '<div class="f1-chips">' + "".join(out) + "</div>"


def cache_html(entities: dict, updated_turn: dict, fresh_turn: int | None) -> str:
    rows = []
    for k, v in entities.items():
        team = team_colour(str(v)) if k == "constructor" else None
        cls = "f1-slot new" if fresh_turn is not None and updated_turn.get(k) == fresh_turn else "f1-slot"
        rows.append(f'<div class="{cls}" style="--c:{team or "#3B82F6"}"><span class="k">{escape(k)}</span>'
                    f'<span class="v">{escape(str(v))}</span>'
                    f'<span class="t">t{updated_turn.get(k, "")}</span></div>')
    return '<div class="f1-cache">' + "".join(rows) + "</div>"


def model_tag(model: str) -> str:
    return f'<div class="f1-model"><b>■</b>{escape(model)}</div>'


def lights_html(message: str) -> str:
    return (f'<div class="f1-lights"><div class="f1-gantry"><i></i><i></i><i></i><i></i><i></i></div>'
            f'<span class="msg">{escape(message)}</span></div>')


def podium_html(driver: str, is_podium: bool, probability: float) -> str:
    if is_podium:
        return (f'<div class="f1-podium"><div class="step p2">2</div><div class="step p1">1</div>'
                f'<div class="step p3">3</div></div><div class="f1-podium-name">'
                f'<small>MODEL PREDICTS A PODIUM · {probability:.0%}</small>{escape(driver or "Driver")}</div>')
    return (f'<div class="f1-nopodium"><b>Outside the top 3</b>Model predicts no podium for '
            f'{escape(driver or "this driver")} · {probability:.0%}</div>')
