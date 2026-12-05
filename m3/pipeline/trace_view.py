"""Helpers to turn a retrieved subgraph into the four required views:
a drawing (Graphviz DOT), a node table, an edge table, and relationship
statements like (Result)-[:BY_DRIVER]->(Driver)."""
from __future__ import annotations

import pandas as pd

_COLORS = {"Driver": "#4C78A8", "Constructor": "#F58518", "Race": "#54A24B",
           "Circuit": "#B279A2", "Result": "#9D9D9D", "Season": "#E45756",
           "PitStop": "#72B7B2"}


def _caption(node: dict) -> str:
    p = node.get("props", {})
    # Milestone 2 property names (the real graph), then the generic ones
    if "forename" in p or "surname" in p:
        return f"{p.get('forename', '')} {p.get('surname', '')}".strip()
    for key in ("constructor_name", "circuit_name", "status"):
        if key in p:
            return str(p[key])
    if "positionText" in p:
        return f"P{p['positionText']}"
    for key in ("name", "year", "position"):
        if key in p:
            extra = f" {p['year']}" if key == "name" and "year" in p else ""
            return f"{p[key]}{extra}"
    return node["id"]


def to_dot(graph: dict) -> str:
    lines = ["digraph G {", "rankdir=LR;", 'node [shape=box, style="rounded,filled", '
             'fontname="Helvetica", fontcolor="white", fontsize=10];',
             'edge [fontname="Helvetica", fontsize=9, color="#888888"];']
    for n in graph["nodes"]:
        label = f"{n['label']}\\n{_caption(n)}".replace('"', "'")
        color = _COLORS.get(n["label"], "#666666")
        lines.append(f'"{n["id"]}" [label="{label}", fillcolor="{color}"];')
    for e in graph["edges"]:
        lines.append(f'"{e["source"]}" -> "{e["target"]}" [label="{e["type"]}"];')
    lines.append("}")
    return "\n".join(lines)


def node_table(graph: dict) -> pd.DataFrame:
    return pd.DataFrame([{"id": n["id"], "label": n["label"], **n.get("props", {})}
                         for n in graph["nodes"]])


def edge_table(graph: dict) -> pd.DataFrame:
    by_id = {n["id"]: n for n in graph["nodes"]}
    return pd.DataFrame([{
        "source": e["source"], "source_label": by_id.get(e["source"], {}).get("label"),
        "type": e["type"],
        "target": e["target"], "target_label": by_id.get(e["target"], {}).get("label"),
    } for e in graph["edges"]])


def relationship_statements(graph: dict) -> list[str]:
    """Distinct pattern statements, plus concrete instances."""
    by_id = {n["id"]: n for n in graph["nodes"]}
    patterns, instances = [], []
    for e in graph["edges"]:
        s, t = by_id.get(e["source"], {}), by_id.get(e["target"], {})
        pat = f"({s.get('label')})-[:{e['type']}]->({t.get('label')})"
        if pat not in patterns:
            patterns.append(pat)
        instances.append(f"({s.get('label')} {{{_caption(s)}}})-[:{e['type']}]->"
                         f"({t.get('label')} {{{_caption(t)}}})")
    return patterns + ["—"] + instances if instances else patterns
