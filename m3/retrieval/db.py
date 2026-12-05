"""One Neo4j driver for the whole app, created on first use.

Login comes from environment variables or m3/.streamlit/secrets.toml
(both kept out of git): NEO4J_URI, NEO4J_USER, NEO4J_PASSWORD.
"""
from __future__ import annotations

import os
import tomllib
from pathlib import Path

from neo4j import GraphDatabase

_SECRETS = Path(__file__).resolve().parent.parent / ".streamlit" / "secrets.toml"
_driver = None


def _settings() -> dict:
    cfg = {}
    if _SECRETS.exists():
        with open(_SECRETS, "rb") as f:
            cfg = tomllib.load(f)
    get = lambda k, default=None: os.environ.get(k) or cfg.get(k) or default  # noqa: E731
    return {"uri": get("NEO4J_URI", "bolt://localhost:7687"),
            "user": get("NEO4J_USER", "neo4j"),
            "password": get("NEO4J_PASSWORD"),
            "database": get("NEO4J_DATABASE")}      # None = the server's default database


def get_driver():
    global _driver
    if _driver is None:
        s = _settings()
        _driver = GraphDatabase.driver(s["uri"], auth=(s["user"], s["password"]))
    return _driver


def run(cypher: str, params: dict) -> list[dict]:
    """Run one read query with parameters; rows come back as plain dicts."""
    records, _, _ = get_driver().execute_query(
        cypher, params, database_=_settings()["database"], routing_="r")
    return [r.data() for r in records]


def available() -> bool:
    try:
        get_driver().verify_connectivity()
        return True
    except Exception:
        return False


def run_graph(cypher: str, params: dict):
    """Run a query that returns nodes and relationships; build the app's GraphData.

    Nodes: {"id", "label", "props"}; edges: {"source", "target", "type"} with the
    real Milestone 2 relationship types and directions.
    """
    from neo4j.graph import Node, Relationship
    from pipeline.contracts import GraphData

    records, _, _ = get_driver().execute_query(
        cypher, params, database_=_settings()["database"], routing_="r")
    nodes, edges = {}, {}
    values = []
    for rec in records:
        for v in rec.values():
            values.extend(v if isinstance(v, list) else [v])
    for v in values:                       # full nodes first (labels + properties)
        if isinstance(v, Node):
            nodes.setdefault(v.element_id, {
                "id": v.element_id, "label": next(iter(v.labels), "Node"),
                "props": {k: (x if isinstance(x, (int, float, str, bool)) else str(x))
                          for k, x in dict(v).items()}})
    for v in values:                       # then edges between nodes we have
        if (isinstance(v, Relationship) and v.start_node.element_id in nodes
                and v.end_node.element_id in nodes):
            edges.setdefault(v.element_id, {"source": v.start_node.element_id,
                                            "target": v.end_node.element_id, "type": v.type})
    return GraphData(nodes=list(nodes.values()), edges=list(edges.values())) if nodes else None
