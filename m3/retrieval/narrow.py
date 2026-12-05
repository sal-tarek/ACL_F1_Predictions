"""Member 2: let the season settle an ambiguous name before the assistant asks back.

"How many points did Rosberg score in 1982?" names two drivers (Keke, Nico), but only
Keke raced in 1982. "Who won the 2008 Brazilian Grand Prix?" matches two race names
(Brazilian, Sao Paulo), but only one of them was held in 2008. The graph knows this,
so the user is not asked a question the message already answers.

Rules: only candidates the extractor found are kept (nothing is added); one left ->
resolved; several left -> ask about those only; none left (e.g. a year with no race)
-> keep all, so the question back is unchanged; no year in the message -> unchanged.
"""
from __future__ import annotations

from pipeline.contracts import Extraction

from . import db

# slot -> Cypher returning the candidates that appear in a race between $yf and $yt
_ACTIVE = {
    "driver": """MATCH (d:Driver)<-[:BY_DRIVER]-(:Result)-[:FOR_RACE]->(r:Race)
                 WHERE d.forename + ' ' + d.surname IN $names AND r.year >= $yf AND r.year <= $yt
                 RETURN DISTINCT d.forename + ' ' + d.surname AS name""",
    "constructor": """MATCH (t:Constructor)<-[:FOR_CONSTRUCTOR]-(:Result)-[:FOR_RACE]->(r:Race)
                      WHERE t.constructor_name IN $names AND r.year >= $yf AND r.year <= $yt
                      RETURN DISTINCT t.constructor_name AS name""",
    "race": """MATCH (r:Race) WHERE r.name IN $names AND r.year >= $yf AND r.year <= $yt
               RETURN DISTINCT r.name AS name""",
    "circuit": """MATCH (r:Race)-[:AT_CIRCUIT]->(c:Circuit)
                  WHERE c.circuit_name IN $names AND r.year >= $yf AND r.year <= $yt
                  RETURN DISTINCT c.circuit_name AS name""",
}
_ACTIVE["driver2"] = _ACTIVE["driver"]


def _years(entities: dict) -> tuple[int, int] | None:
    if entities.get("season") is not None:
        return int(entities["season"]), int(entities["season"])
    if entities.get("year_from") is not None and entities.get("year_to") is not None:
        return int(entities["year_from"]), int(entities["year_to"])
    return None


def narrow_by_season(ext: Extraction) -> Extraction:
    """A new Extraction where the message's own season or years settle ambiguous names."""
    years = _years(ext.entities)
    if not ext.ambiguous or years is None:
        return ext
    entities, ambiguous = dict(ext.entities), {}
    for slot, options in ext.ambiguous.items():
        if slot not in _ACTIVE:
            ambiguous[slot] = options
            continue
        found = {r["name"] for r in db.run(_ACTIVE[slot], {"names": list(options), "yf": years[0], "yt": years[1]})}
        kept = [o for o in options if o in found]          # the extractor's order
        if len(kept) == 1:
            entities[slot] = kept[0]
        else:
            ambiguous[slot] = kept or list(options)
    return Extraction(entities=entities, ambiguous=ambiguous)
