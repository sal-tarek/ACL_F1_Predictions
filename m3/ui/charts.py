"""Charts: podium probability gauge, local SHAP bars, interactive subgraph."""
from __future__ import annotations

import functools
import json
from pathlib import Path

import plotly.graph_objects as go

from ui.theme import NODE_COLOURS, RED

_FONT = dict(family="Titillium Web, Segoe UI, sans-serif", color="#F1F1F4")


def gauge(probability: float, threshold: float) -> go.Figure:
    pct = probability * 100
    colour = "#22C55E" if probability >= threshold else RED
    fig = go.Figure(go.Indicator(
        mode="gauge+number", value=pct,
        number={"suffix": "%", "valueformat": ".1f", "font": {"size": 44, "family": "JetBrains Mono, Consolas, monospace"}},
        title={"text": "PODIUM PROBABILITY", "font": {"size": 13, "family": "JetBrains Mono, Consolas, monospace", "color": "#9A9AAB"}},
        gauge={
            "axis": {"range": [0, 100], "tickcolor": "#555", "ticksuffix": "%"},
            "bar": {"color": colour, "thickness": 0.32},
            "bgcolor": "#1A1A23", "borderwidth": 0,
            "steps": [{"range": [0, threshold * 100], "color": "#24141A"},
                      {"range": [threshold * 100, 100], "color": "#14241A"}],
            "threshold": {"line": {"color": "#fff", "width": 3}, "thickness": 0.85,
                          "value": threshold * 100},
        }))
    fig.update_layout(height=260, margin=dict(l=24, r=24, t=50, b=6),
                      paper_bgcolor="rgba(0,0,0,0)", font=_FONT)
    return fig


def shap_bars(contributions: dict) -> go.Figure:
    items = sorted(contributions.items(), key=lambda kv: kv[1])
    names, vals = [k for k, _ in items], [v for _, v in items]
    fig = go.Figure(go.Bar(
        x=vals, y=names, orientation="h",
        marker_color=["#22C55E" if v > 0 else RED for v in vals],
        text=[f"{v:+.2f}" for v in vals], textposition="outside",
        hovertemplate="%{y}: %{x:+.3f}<extra></extra>"))
    fig.add_vline(x=0, line_color="#777", line_width=1)
    lo, hi = min(vals + [0.0]), max(vals + [0.0])
    pad = 0.3 * ((hi - lo) or 1.0)            # room for the +/- value labels
    fig.update_layout(
        title={"text": "What the model relied on for this row (local SHAP)",
               "font": {"size": 14}},
        height=70 + 42 * len(items), margin=dict(l=10, r=40, t=46, b=30),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font=_FONT,
        xaxis=dict(title="← pushes probability down · pushes it up →", gridcolor="#2A2A36",
                   zeroline=False, range=[lo - pad, hi + pad]),
        yaxis=dict(gridcolor="rgba(0,0,0,0)"))
    return fig


def _caption(node: dict) -> str:
    p = node.get("props", {})
    # Milestone 2 property names (the real graph)
    if "forename" in p or "surname" in p:
        return f"{p.get('forename', '')} {p.get('surname', '')}".strip()
    for key in ("constructor_name", "circuit_name"):
        if key in p:
            return str(p[key])
    if "positionText" in p:
        return f"P{p['positionText']}"
    if "name" in p:
        return f"{p['name']} {p['year']}" if "year" in p else str(p["name"])
    for key in ("year", "position", "status"):
        if key in p:
            return f"{key} {p[key]}"
    return str(node["id"])


_VIS_JS = Path(__file__).parent / "vendor" / "vis-network.min.js"   # v9.1.2, MIT/Apache-2.0


@functools.lru_cache(maxsize=1)
def _vis_js() -> str | None:
    return _VIS_JS.read_text(encoding="utf-8") if _VIS_JS.exists() else None


def subgraph_html(graph: dict, height: int = 430) -> str | None:
    """Draggable, zoomable subgraph (vis-network), coloured by node label.

    The vis-network library is bundled in ui/vendor, so this works offline and
    needs no extra Python package. Returns None if the bundled file is missing
    (the app then shows the static drawing)."""
    js = _vis_js()
    if js is None:
        return None
    nodes = []
    for n in graph["nodes"]:
        is_result = n["label"] == "Result"
        props = "\n".join(f"{k}: {v}" for k, v in n.get("props", {}).items())
        nodes.append({
            "id": n["id"], "label": f"{n['label']}\n{_caption(n)}",
            "title": f"{n['label']}\n{props}",
            "color": NODE_COLOURS.get(n["label"], "#9CA3AF"),
            "shape": "ellipse" if is_result else "box",
            "font": {"color": "#fff" if is_result else "#0E0E13",
                     "face": "Titillium Web, Segoe UI, sans-serif"},
        })
    edges = [{"from": e["source"], "to": e["target"], "label": e["type"], "color": "#8A8A99",
              "font": {"color": "#C9C9D4", "strokeWidth": 0, "size": 11,
                       "face": "JetBrains Mono, Consolas, monospace"}}
             for e in graph["edges"]]
    options = {
        "physics": {"solver": "forceAtlas2Based",
                    "forceAtlas2Based": {"gravitationalConstant": -60, "springLength": 120},
                    "stabilization": {"iterations": 150}},
        "interaction": {"hover": True},
        "edges": {"arrows": {"to": {"enabled": True, "scaleFactor": 0.6}},
                  "smooth": {"type": "dynamic"}},
    }
    # json.dumps output is safe inside <script> once "</" is escaped.
    data = lambda obj: json.dumps(obj).replace("</", "<\\/")  # noqa: E731
    return f"""<!doctype html><html><head><meta charset="utf-8">
<style>html,body{{margin:0;background:#0E0E13}}#g{{width:100%;height:{height}px}}
div.vis-tooltip{{position:absolute;padding:6px 9px;background:#1D1D27;color:#F1F1F4;
border:1px solid #2A2A36;border-radius:6px;font:12px Consolas,monospace;white-space:pre}}</style>
<script>{js}</script></head><body><div id="g"></div><script>
var container = document.getElementById("g");
var network = new vis.Network(container,
  {{nodes: new vis.DataSet({data(nodes)}), edges: new vis.DataSet({data(edges)})}}, {data(options)});
network.once("stabilizationIterationsDone", function () {{ network.fit(); }});
// drawn while the trace panel is closed (size 0): re-fit when it becomes visible
new ResizeObserver(function () {{ network.redraw(); network.fit(); }}).observe(container);
</script></body></html>"""
