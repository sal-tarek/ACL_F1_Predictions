"""Parameterised Cypher templates (Member 2).

Rules every template follows (brief section 2b):
  * user values only as $parameters, never pasted into the text;
  * Milestone 2 labels, properties and relationship directions, unchanged;
  * named columns; ends with an aggregation or a LIMIT;
  * one template returns all the main numbers, the language model picks the asked one.

Shared conventions:
  * A race counts once per driver even with shared drives (1950s): best result per race.
  * "Started" = every entry except NOT_STARTED statuses.
  * "Finished" = status Finished or "+N Lap(s)" (as in M2 query 2).
  * Times: year_from..year_to (a single season is year_from = year_to).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

DATA_FIRST, DATA_LAST = 1950, 2024
NOT_STARTED = ["Did not qualify", "Did not prequalify", "Withdrew", "107% Rule"]


def years_text(p: dict) -> str:
    yf, yt = p["year_from"], min(p["year_to"], DATA_LAST)
    if yf <= DATA_FIRST and yt >= DATA_LAST:
        return f"every season in the graph ({DATA_FIRST}-{DATA_LAST})"
    if yf == yt:
        return f"{yf}"
    if yf <= DATA_FIRST:
        return f"every season up to {yt}"
    if yt >= DATA_LAST:
        return f"every season from {yf} (data ends in {DATA_LAST})"
    return f"{yf}-{yt}"


@dataclass
class Template:
    name: str
    cypher: str
    slots: tuple                       # params this template reads (others are sent as None)
    scope: Callable[[dict], str]       # one sentence: what the figures cover and exclude
    graph_cypher: str | None = None    # optional: same filters, returns nodes + relationships


# ---------------------------------------------------------------- driver_performance
DRIVER_TOTALS = Template(
    name="driver_totals",
    slots=("driver", "constructor", "circuit"),
    cypher="""
MATCH (d:Driver)<-[:BY_DRIVER]-(res:Result)-[:FOR_RACE]->(r:Race)-[:AT_CIRCUIT]->(c:Circuit)
WHERE d.forename + ' ' + d.surname = $driver
  AND r.year >= $year_from AND r.year <= $year_to
  AND ($circuit IS NULL OR c.circuit_name = $circuit)
MATCH (res)-[:FOR_CONSTRUCTOR]->(t:Constructor)
WHERE $constructor IS NULL OR t.constructor_name = $constructor
MATCH (res)-[:HAS_STATUS]->(s:Status)
WHERE NOT s.status IN $not_started
WITH d, r,
     min(res.position) AS best_pos,
     min(res.positionOrder) AS best_order,
     sum(coalesce(res.points, 0)) AS pts,
     max(CASE WHEN res.grid = 1 THEN 1 ELSE 0 END) AS pole,
     max(CASE WHEN res.rank = 1 THEN 1 ELSE 0 END) AS fastest_lap,
     max(CASE WHEN s.status = 'Finished' OR s.status STARTS WITH '+' THEN 1 ELSE 0 END) AS finished,
     collect(DISTINCT t.constructor_name) AS race_teams
WITH d, collect(race_teams) AS team_lists,
     count(r) AS starts,
     sum(CASE WHEN best_pos = 1 THEN 1 ELSE 0 END) AS wins,
     sum(CASE WHEN best_pos <= 3 THEN 1 ELSE 0 END) AS podiums,
     round(sum(pts), 2) AS points, sum(pole) AS poles, sum(fastest_lap) AS fastest_laps,
     round(avg(best_order), 2) AS avg_finish, min(best_pos) AS best_finish,
     sum(finished) AS finishes, min(r.year) AS first_season, max(r.year) AS last_season
RETURN d.forename + ' ' + d.surname AS driver, starts, wins, podiums, points, poles,
       fastest_laps, avg_finish, best_finish, starts - finishes AS did_not_finish,
       first_season, last_season,
       reduce(acc = [], ts IN team_lists | acc + [x IN ts WHERE NOT x IN acc]) AS teams
""",
    scope=lambda p: (
        f"{p['driver']}'s Grand Prix starts in {years_text(p)}"
        + (f" at {p['circuit']}" if p.get("circuit") else "")
        + (f" with {p['constructor']}" if p.get("constructor") else "")
        + ". Sprint races are not in the graph. A race counts once even with a shared drive."
          " Poles = started first on the grid. Fastest laps are recorded from 2004."
          " Average finish uses the finishing order of every start, retirements included."),
)


# ---------------------------------------------------------------- constructor_performance
CONSTRUCTOR_TOTALS = Template(
    name="constructor_totals",
    slots=("constructor", "circuit"),
    cypher="""
MATCH (t:Constructor)<-[:FOR_CONSTRUCTOR]-(res:Result)-[:FOR_RACE]->(r:Race)-[:AT_CIRCUIT]->(c:Circuit)
WHERE t.constructor_name = $constructor
  AND r.year >= $year_from AND r.year <= $year_to
  AND ($circuit IS NULL OR c.circuit_name = $circuit)
MATCH (res)-[:HAS_STATUS]->(s:Status)
WITH t,
     count(DISTINCT r) AS races, count(res) AS entries,
     sum(CASE WHEN s.status = 'Finished' OR s.status STARTS WITH '+' THEN 1 ELSE 0 END) AS finished,
     count(DISTINCT CASE WHEN res.position = 1 THEN r.raceId END) AS wins,
     count(DISTINCT CASE WHEN res.position <= 3
                         THEN toString(r.raceId) + '-' + toString(res.position) END) AS podiums,
     round(sum(coalesce(res.points, 0)), 2) AS points,
     count(DISTINCT CASE WHEN res.grid = 1 THEN r.raceId END) AS poles,
     min(r.year) AS first_season, max(r.year) AS last_season
CALL (t) {
  MATCH (t)<-[:FOR_CONSTRUCTOR]-(res2:Result)-[:FOR_RACE]->(r2:Race)-[:AT_CIRCUIT]->(c2:Circuit),
        (res2)-[:BY_DRIVER]->(d:Driver)
  WHERE r2.year >= $year_from AND r2.year <= $year_to
    AND ($circuit IS NULL OR c2.circuit_name = $circuit)
  WITH d, count(DISTINCT r2) AS n
  ORDER BY n DESC, d.surname
  LIMIT 10
  RETURN collect(d.forename + ' ' + d.surname + ' (' + toString(n) + ' races)') AS main_drivers
}
RETURN t.constructor_name AS team, races, entries, wins, podiums, points, poles,
       finished, round(toFloat(finished) / entries, 3) AS reliability,
       first_season, last_season, main_drivers
""",
    scope=lambda p: (
        f"{p['constructor']}'s Grand Prix entries in {years_text(p)}"
        + (f" at {p['circuit']}" if p.get("circuit") else "")
        + ". Sprint races are not in the graph. Podiums count each car on the podium."
          " Reliability = share of all entries that finished (status Finished or +N Laps),"
          " the same definition as Milestone 2 query 2."
          " main_drivers lists up to 10 drivers with the most races for the team."),
)

# ---------------------------------------------------------------- head_to_head
H2H_COMPARE = Template(
    name="h2h_compare",
    slots=("driver", "driver2", "constructor"),
    cypher="""
UNWIND [[$driver, $driver2], [$driver2, $driver]] AS pair
MATCH (d:Driver), (o:Driver)
WHERE d.forename + ' ' + d.surname = pair[0] AND o.forename + ' ' + o.surname = pair[1]
CALL (d) {
  MATCH (d)<-[:BY_DRIVER]-(res:Result)-[:FOR_RACE]->(r:Race),
        (res)-[:HAS_STATUS]->(s:Status), (res)-[:FOR_CONSTRUCTOR]->(t:Constructor)
  WHERE r.year >= $year_from AND r.year <= $year_to AND NOT s.status IN $not_started
    AND ($constructor IS NULL OR t.constructor_name = $constructor)
  WITH r, min(res.position) AS bp, sum(coalesce(res.points, 0)) AS pts,
       max(CASE WHEN res.grid = 1 THEN 1 ELSE 0 END) AS pole
  RETURN count(r) AS starts, sum(CASE WHEN bp = 1 THEN 1 ELSE 0 END) AS wins,
         sum(CASE WHEN bp <= 3 THEN 1 ELSE 0 END) AS podiums, round(sum(pts), 2) AS points, sum(pole) AS poles
}
CALL (d, o) {
  MATCH (d)<-[:BY_DRIVER]-(a:Result)-[:FOR_RACE]->(r:Race)<-[:FOR_RACE]-(b:Result)-[:BY_DRIVER]->(o),
        (a)-[:HAS_STATUS]->(sa:Status), (b)-[:HAS_STATUS]->(sb:Status),
        (a)-[:FOR_CONSTRUCTOR]->(ta:Constructor), (b)-[:FOR_CONSTRUCTOR]->(tb:Constructor)
  WHERE r.year >= $year_from AND r.year <= $year_to
    AND NOT sa.status IN $not_started AND NOT sb.status IN $not_started
    AND ($constructor IS NULL OR (ta.constructor_name = $constructor AND tb.constructor_name = $constructor))
  WITH r, min(a.positionOrder) AS pa, min(b.positionOrder) AS pb,
       max(CASE WHEN ta = tb THEN 1 ELSE 0 END) AS mates,
       max(CASE WHEN a.position <= 3 THEN 1 ELSE 0 END) AS podium
  RETURN count(r) AS shared_races,
         sum(CASE WHEN pa < pb THEN 1 ELSE 0 END) AS finished_ahead_in_shared_races,
         sum(mates) AS races_as_teammates,
         sum(CASE WHEN mates = 1 AND pa < pb THEN 1 ELSE 0 END) AS finished_ahead_as_teammates,
         sum(CASE WHEN mates = 1 THEN podium ELSE 0 END) AS podiums_as_teammates
}
CALL (d, o) {
  OPTIONAL MATCH (d)<-[:BY_DRIVER]-(qa:Qualifying)-[:FOR_RACE]->(r:Race)<-[:FOR_RACE]-(qb:Qualifying)-[:BY_DRIVER]->(o)
  WHERE r.year >= $year_from AND r.year <= $year_to
    AND ($constructor IS NULL OR
         (EXISTS { (qa)-[:FOR_CONSTRUCTOR]->(:Constructor {constructor_name: $constructor}) } AND
          EXISTS { (qb)-[:FOR_CONSTRUCTOR]->(:Constructor {constructor_name: $constructor}) }))
  RETURN count(r) AS shared_qualifying_sessions,
         sum(CASE WHEN qa.position < qb.position THEN 1 ELSE 0 END) AS out_qualified
}
RETURN pair[0] AS driver, starts, wins, podiums, points, poles,
       shared_races, finished_ahead_in_shared_races, races_as_teammates,
       finished_ahead_as_teammates, podiums_as_teammates,
       shared_qualifying_sessions, out_qualified
LIMIT 2
""",
    scope=lambda p: (
        f"{p['driver']} and {p['driver2']}, Grand Prix starts in {years_text(p)}"
        + (f", only races for {p['constructor']}" if p.get("constructor") else "")
        + ". Totals are each driver's own; 'shared races' are races both started; 'as teammates'"
          " means both drove for the same team that day. Qualifying exists from 1994."
          " Sprint races are not in the graph."),
)

# ---------------------------------------------------------------- race_circuit_facts
_RACE_MATCH = """
MATCH (r:Race)-[:AT_CIRCUIT]->(c:Circuit)
WHERE r.year = $season
  AND (($race IS NOT NULL AND r.name = $race) OR ($race IS NULL AND c.circuit_name = $circuit))
"""
RACE_RESULTS = Template(
    name="race_results",
    slots=("race", "circuit"),
    cypher=_RACE_MATCH + """
MATCH (r)<-[:FOR_RACE]-(res:Result)-[:BY_DRIVER]->(d:Driver),
      (res)-[:FOR_CONSTRUCTOR]->(t:Constructor), (res)-[:HAS_STATUS]->(s:Status)
RETURN r.name AS race, r.year AS season, toString(r.date) AS date,
       c.circuit_name AS circuit, c.circuit_loc AS location, c.circuit_country AS country,
       res.positionText AS finish, d.forename + ' ' + d.surname AS driver,
       t.constructor_name AS team, res.grid AS grid, res.points AS points, s.status AS status,
       coalesce(res.rank = 1, false) AS fastest_lap, res.fastestLapTime AS fastest_lap_time
ORDER BY r.date, res.positionOrder
LIMIT 60
""",
    graph_cypher=_RACE_MATCH + """
MATCH (r)-[ac:AT_CIRCUIT]->(c), (r)-[ins:IN_SEASON]->(se:Season)
MATCH (r)<-[fr:FOR_RACE]-(res:Result)-[bd:BY_DRIVER]->(d:Driver),
      (res)-[fc:FOR_CONSTRUCTOR]->(t:Constructor)
WHERE res.positionOrder <= 3
RETURN r, c, se, res, d, t, ac, ins, fr, bd, fc
LIMIT 10
""",
    scope=lambda p: (
        f"Full Grand Prix result of the {p.get('race') or 'race at ' + str(p.get('circuit'))} {p['season']},"
        " ordered by finishing position (finish 'R' = retired, 'D' = disqualified, 'W' = withdrew)."
        " fastest_lap marks the race's fastest lap (recorded from 2004). Sprint races are not in the graph."),
)

CIRCUIT_HISTORY = Template(
    name="circuit_history",
    slots=("circuit",),
    cypher="""
MATCH (c:Circuit)<-[:AT_CIRCUIT]-(r:Race)
WHERE c.circuit_name = $circuit AND r.year >= $year_from AND r.year <= $year_to
WITH c, count(r) AS races_held, min(r.year) AS first_year, max(r.year) AS last_year,
     collect(DISTINCT r.name) AS race_names
CALL (c) {
  MATCH (c)<-[:AT_CIRCUIT]-(r:Race)<-[:FOR_RACE]-(res:Result)-[:BY_DRIVER]->(d:Driver)
  WHERE r.year >= $year_from AND r.year <= $year_to AND res.position = 1
  WITH d, count(DISTINCT r) AS wins
  ORDER BY wins DESC, d.surname
  LIMIT 5
  RETURN collect(d.forename + ' ' + d.surname + ': ' + toString(wins)) AS most_wins_drivers
}
CALL (c) {
  MATCH (c)<-[:AT_CIRCUIT]-(r:Race)<-[:FOR_RACE]-(res:Result)-[:FOR_CONSTRUCTOR]->(t:Constructor)
  WHERE r.year >= $year_from AND r.year <= $year_to AND res.position = 1
  WITH t, count(DISTINCT r) AS wins
  ORDER BY wins DESC, t.constructor_name
  LIMIT 5
  RETURN collect(t.constructor_name + ': ' + toString(wins)) AS most_wins_teams
}
RETURN c.circuit_name AS circuit, c.circuit_loc AS location, c.circuit_country AS country,
       races_held, first_year, last_year, race_names, most_wins_drivers, most_wins_teams
""",
    scope=lambda p: (
        f"Grand Prix races held at {p['circuit']} in {years_text(p)}; the top 5 drivers and teams"
        " by wins there. Sprint races are not in the graph."),
)

# ---------------------------------------------------------------- qualifying_grid
_NAME = "d.forename + ' ' + d.surname"
RACE_GRID = Template(
    name="race_grid",
    slots=("race", "circuit", "driver"),
    cypher=_RACE_MATCH + """
CALL (r) {
  MATCH (r)<-[:FOR_RACE]-(res:Result)-[:BY_DRIVER]->(d:Driver), (res)-[:FOR_CONSTRUCTOR]->(t:Constructor)
  OPTIONAL MATCH (r)<-[:FOR_RACE]-(q:Qualifying)-[:BY_DRIVER]->(d)
  WITH res, d, t, q
  ORDER BY CASE WHEN res.grid = 0 THEN 999 ELSE res.grid END, res.positionOrder
  RETURN collect(CASE WHEN res.grid = 1 THEN """ + _NAME + """ END)[0] AS pole_sitter,
         collect(CASE WHEN res.grid = 1 THEN t.constructor_name END)[0] AS pole_team,
         collect(CASE WHEN res.grid = 1 THEN coalesce(q.q3, q.q2, q.q1) END)[0] AS pole_lap_time,
         collect(CASE WHEN q.position = 1 THEN """ + _NAME + """ END)[0] AS fastest_in_qualifying,
         collect(CASE WHEN res.grid = 0 THEN 'pit lane' ELSE 'grid ' + toString(res.grid) END
                 + ': ' + """ + _NAME + """ + ' (' + t.constructor_name + ')'
                 + coalesce(', qualified ' + toString(q.position), '')
                 + ', finished ' + res.positionText)[0..40] AS starting_grid
}
CALL (r) {
  MATCH (r)<-[:FOR_RACE]-(res:Result)-[:BY_DRIVER]->(d:Driver)
  WHERE res.grid > 0 AND res.position IS NOT NULL
  WITH d, res, res.grid - res.position AS gained
  ORDER BY gained DESC, res.position
  LIMIT 5
  RETURN collect(""" + _NAME + """ + ': ' + CASE WHEN gained > 0 THEN '+' ELSE '' END + toString(gained)
                 + ' (grid ' + toString(res.grid) + ', finished ' + toString(res.position) + ')') AS most_places_gained
}
CALL (r) {
  OPTIONAL MATCH (r)<-[:FOR_RACE]-(res:Result)-[:BY_DRIVER]->(d:Driver)
  WHERE """ + _NAME + """ = $driver
  OPTIONAL MATCH (r)<-[:FOR_RACE]-(q:Qualifying)-[:BY_DRIVER]->(d)
  RETURN res.grid AS driver_grid, q.position AS driver_qualifying_position,
         q.q1 AS driver_q1, q.q2 AS driver_q2, q.q3 AS driver_q3, res.positionText AS driver_finish
  ORDER BY res.positionOrder
  LIMIT 1
}
RETURN r.name AS race, r.year AS season, toString(r.date) AS date, c.circuit_name AS circuit,
       pole_sitter, pole_team, pole_lap_time, fastest_in_qualifying, most_places_gained,
       driver_grid, driver_qualifying_position, driver_q1, driver_q2, driver_q3, driver_finish,
       starting_grid
LIMIT 1
""",
    scope=lambda p: (
        f"Starting grid and qualifying of the {p.get('race') or 'race at ' + str(p.get('circuit'))} {p['season']}."
        " Pole = started first on the grid (penalties can make it differ from fastest_in_qualifying)."
        " Places gained = grid minus finishing position, only for classified finishers who did not"
        " start from the pit lane. Qualifying times exist from 1994, Q3 from 2006."
        + (f" driver_* columns are {p['driver']}'s own." if p.get("driver") else "")),
)

DRIVER_QUALI_TOTALS = Template(
    name="driver_quali_totals",
    slots=("driver", "circuit"),
    cypher="""
MATCH (d:Driver)<-[:BY_DRIVER]-(res:Result)-[:FOR_RACE]->(r:Race)-[:AT_CIRCUIT]->(c:Circuit)
WHERE """ + _NAME + """ = $driver
  AND r.year >= $year_from AND r.year <= $year_to
  AND ($circuit IS NULL OR c.circuit_name = $circuit)
MATCH (res)-[:HAS_STATUS]->(s:Status)
WHERE NOT s.status IN $not_started
WITH d, r, min(CASE WHEN res.grid > 0 THEN res.grid END) AS g
WITH d, count(r) AS starts,
     sum(CASE WHEN g = 1 THEN 1 ELSE 0 END) AS poles,
     sum(CASE WHEN g <= 2 THEN 1 ELSE 0 END) AS front_row_starts,
     round(avg(g), 2) AS avg_grid
CALL (d) {
  OPTIONAL MATCH (d)<-[:BY_DRIVER]-(q:Qualifying)-[:FOR_RACE]->(r:Race)-[:AT_CIRCUIT]->(c:Circuit)
  WHERE r.year >= $year_from AND r.year <= $year_to
    AND ($circuit IS NULL OR c.circuit_name = $circuit)
  RETURN count(q) AS qualifying_sessions,
         round(avg(q.position), 2) AS avg_qualifying_position,
         min(q.position) AS best_qualifying_position,
         sum(CASE WHEN q.position = 1 THEN 1 ELSE 0 END) AS fastest_in_qualifying,
         sum(CASE WHEN q.q2 IS NOT NULL THEN 1 ELSE 0 END) AS q2_appearances,
         sum(CASE WHEN q.q3 IS NOT NULL THEN 1 ELSE 0 END) AS q3_appearances
}
RETURN """ + _NAME + """ AS driver, starts, poles, front_row_starts, avg_grid,
       qualifying_sessions, avg_qualifying_position, best_qualifying_position,
       fastest_in_qualifying, q2_appearances, q3_appearances
""",
    scope=lambda p: (
        f"{p['driver']}'s starting positions and qualifying in {years_text(p)}"
        + (f" at {p['circuit']}" if p.get("circuit") else "")
        + ". Poles = started first on the grid (every year); avg_grid leaves out pit-lane starts."
          " Qualifying sessions exist from 1994, Q2/Q3 from 2006 (earlier years count 0)."),
)


# ---------------------------------------------------------------- pit_stops
# A stop over 60 s is a red-flag stop or a repair, not a pit stop: left out of fastest / average.
MAX_STOP_MS = 60000
RACE_PITSTOPS = Template(
    name="race_pitstops",
    slots=("race", "circuit", "driver"),
    cypher=_RACE_MATCH + """
  AND EXISTS { (r)<-[:FOR_RACE]-(:PitStop) }
CALL (r) {
  MATCH (r)<-[:FOR_RACE]-(p:PitStop)-[:BY_DRIVER]->(d:Driver)
  WITH d, count(p) AS n
  ORDER BY n DESC, d.surname
  RETURN count(d) AS drivers_who_stopped, sum(n) AS total_stops,
         round(toFloat(sum(n)) / count(d), 2) AS avg_stops_per_driver,
         collect(""" + _NAME + """ + ': ' + toString(n)) AS stops_per_driver
}
CALL (r) {
  MATCH (r)<-[:FOR_RACE]-(p:PitStop)-[:BY_DRIVER]->(d:Driver)
  WHERE p.milliseconds <= $max_stop_ms
  WITH d, p
  ORDER BY p.milliseconds
  RETURN collect(""" + _NAME + """ + ': ' + p.duration + ' s on lap ' + toString(p.lap))[0..5] AS fastest_stops,
         round(avg(p.milliseconds) / 1000.0, 3) AS avg_stop_seconds
}
CALL (r) {
  OPTIONAL MATCH (r)<-[:FOR_RACE]-(p:PitStop)-[:BY_DRIVER]->(d:Driver)
  WHERE """ + _NAME + """ = $driver
  WITH p
  ORDER BY p.stop
  RETURN count(p) AS driver_stops,
         collect('stop ' + toString(p.stop) + ' on lap ' + toString(p.lap) + ': ' + p.duration
                 + CASE WHEN p.milliseconds > $max_stop_ms THEN ' (over 60 s: red flag or repair)' ELSE ' s' END)
         AS driver_stop_list
}
RETURN r.name AS race, r.year AS season, c.circuit_name AS circuit,
       total_stops, drivers_who_stopped, avg_stops_per_driver, fastest_stops, avg_stop_seconds,
       driver_stops, driver_stop_list, stops_per_driver
LIMIT 1
""",
    scope=lambda p: (
        f"Pit stops at the {p.get('race') or 'race at ' + str(p.get('circuit'))} {p['season']}."
        " A stop's time is the time in the pit lane, not the time the car stood still."
        " Fastest and average leave out stops over 60 s (red flags, repairs)."
        " avg_stops_per_driver counts drivers who stopped at least once. Pit stop data exists from 2011."
        + (f" driver_* columns are {p['driver']}'s own." if p.get("driver") else "")),
)

SEASON_PITSTOPS = Template(
    name="season_pitstops",
    slots=("driver",),
    cypher="""
MATCH (p:PitStop)-[:FOR_RACE]->(r:Race)
WHERE r.year >= $year_from AND r.year <= $year_to
WITH count(p) AS total_stops, count(DISTINCT r) AS races_with_data,
     round(avg(CASE WHEN p.milliseconds <= $max_stop_ms THEN p.milliseconds END) / 1000.0, 3) AS avg_stop_seconds
WHERE total_stops > 0
CALL () {
  MATCH (d:Driver)<-[:BY_DRIVER]-(p:PitStop)-[:FOR_RACE]->(r:Race)
  WHERE r.year >= $year_from AND r.year <= $year_to AND p.milliseconds <= $max_stop_ms
  WITH d, count(p) AS n, avg(p.milliseconds) AS a
  WHERE n >= 5
  ORDER BY a
  LIMIT 5
  RETURN collect(""" + _NAME + """ + ': ' + toString(round(a / 1000.0, 3)) + ' s over ' + toString(n) + ' stops')
         AS fastest_average_stop
}
CALL () {
  MATCH (d:Driver)<-[:BY_DRIVER]-(p:PitStop)-[:FOR_RACE]->(r:Race)
  WHERE r.year >= $year_from AND r.year <= $year_to AND p.milliseconds <= $max_stop_ms
  WITH d, p, r
  ORDER BY p.milliseconds
  LIMIT 5
  RETURN collect(""" + _NAME + """ + ': ' + p.duration + ' s, ' + r.name + ' ' + toString(r.year)
                 + ' lap ' + toString(p.lap)) AS fastest_single_stops
}
CALL () {
  MATCH (d:Driver)<-[:BY_DRIVER]-(p:PitStop)-[:FOR_RACE]->(r:Race)
  WHERE r.year >= $year_from AND r.year <= $year_to
  WITH d, count(p) AS n
  ORDER BY n DESC, d.surname
  LIMIT 5
  RETURN collect(""" + _NAME + """ + ': ' + toString(n)) AS most_stops
}
CALL () {
  OPTIONAL MATCH (d:Driver)<-[:BY_DRIVER]-(p:PitStop)-[:FOR_RACE]->(r:Race)
  WHERE """ + _NAME + """ = $driver AND r.year >= $year_from AND r.year <= $year_to
  RETURN count(p) AS driver_stops,
         round(avg(CASE WHEN p.milliseconds <= $max_stop_ms THEN p.milliseconds END) / 1000.0, 3) AS driver_avg_stop_seconds,
         min(CASE WHEN p.milliseconds <= $max_stop_ms THEN p.milliseconds END) / 1000.0 AS driver_fastest_stop_seconds
}
RETURN total_stops, races_with_data, avg_stop_seconds, fastest_average_stop,
       fastest_single_stops, most_stops, driver_stops, driver_avg_stop_seconds,
       driver_fastest_stop_seconds
""",
    scope=lambda p: (
        f"Pit stops in {years_text(p)} (data exists from 2011)."
        " Times are time in the pit lane; stops over 60 s (red flags, repairs) are left out of"
        " fastest and average. The average-stop ranking needs at least 5 stops."
        " Pit stops are linked to drivers, not teams."
        + (f" driver_* columns are {p['driver']}'s own." if p.get("driver") else "")),
)


# ---------------------------------------------------------------- season_history
def _top5(lst: str, measure: str) -> str:
    return (f"COLLECT {{ UNWIND [y IN {lst} WHERE y.{measure} > 0] AS x WITH x "
            f"ORDER BY x.{measure} DESC, x.n LIMIT 5 RETURN x.n + ': ' + toString(x.{measure}) }}")


SEASON_RECORDS = Template(
    name="season_records",
    slots=("circuit",),
    cypher="""
MATCH (r:Race)-[:AT_CIRCUIT]->(c:Circuit)
WHERE r.year >= $year_from AND r.year <= $year_to
  AND ($circuit IS NULL OR c.circuit_name = $circuit)
WITH collect(r) AS races, count(r) AS race_count, min(r.year) AS first_season, max(r.year) AS last_season
WHERE race_count > 0
CALL (races) {
  UNWIND races AS r
  MATCH (r)<-[:FOR_RACE]-(res:Result)-[:BY_DRIVER]->(d:Driver), (res)-[:HAS_STATUS]->(s:Status)
  WHERE NOT s.status IN $not_started
  WITH d, r, min(res.position) AS bp, sum(coalesce(res.points, 0)) AS pts,
       max(CASE WHEN res.grid = 1 THEN 1 ELSE 0 END) AS pole
  WITH d, count(r) AS starts, sum(CASE WHEN bp = 1 THEN 1 ELSE 0 END) AS wins,
       sum(CASE WHEN bp <= 3 THEN 1 ELSE 0 END) AS podiums, round(sum(pts), 2) AS points, sum(pole) AS poles
  RETURN collect({n: """ + _NAME + """, starts: starts, wins: wins, podiums: podiums,
                  points: points, poles: poles}) AS ds
}
CALL (races) {
  UNWIND races AS r
  MATCH (r)<-[:FOR_RACE]-(res:Result)-[:FOR_CONSTRUCTOR]->(t:Constructor)
  WITH t, count(DISTINCT CASE WHEN res.position = 1 THEN r END) AS wins,
       count(CASE WHEN res.position <= 3 THEN 1 END) AS podiums, round(sum(coalesce(res.points, 0)), 2) AS points
  RETURN collect({n: t.constructor_name, wins: wins, podiums: podiums, points: points}) AS ts
}
CALL () {
  OPTIONAL MATCH (d:Driver)<-[:BY_DRIVER]-(res:Result)-[:FOR_RACE]->(r:Race),
                 (res)-[:FOR_CONSTRUCTOR]->(t:Constructor)
  WHERE r.year IN [$change_from, $change_to]
  WITH d, r.year AS year, t, count(res) AS entries
  ORDER BY entries DESC, t.constructorId ASC
  WITH d, year, collect(t)[0] AS main
  WITH d, collect({year: year, team: main.constructor_name}) AS seasons
  WHERE size(seasons) = 2
  WITH d, [x IN seasons WHERE x.year = $change_from][0].team AS before,
          [x IN seasons WHERE x.year = $change_to][0].team AS after
  WHERE before <> after
  WITH d, before, after
  ORDER BY d.surname, d.forename
  RETURN count(d) AS n_changed, collect(""" + _NAME + """ + ': ' + before + ' -> ' + after) AS changed
}
RETURN first_season, last_season, race_count AS races, size(ds) AS drivers, size(ts) AS teams,
       """ + _top5("ds", "wins") + """ AS most_wins_drivers,
       """ + _top5("ds", "podiums") + """ AS most_podiums_drivers,
       """ + _top5("ds", "points") + """ AS most_points_drivers,
       """ + _top5("ds", "poles") + """ AS most_poles_drivers,
       """ + _top5("ds", "starts") + """ AS most_starts_drivers,
       """ + _top5("ts", "wins") + """ AS most_wins_teams,
       """ + _top5("ts", "podiums") + """ AS most_podiums_teams,
       """ + _top5("ts", "points") + """ AS most_points_teams,
       CASE WHEN $change_from IS NULL THEN null ELSE n_changed END AS drivers_changed_teams,
       CASE WHEN $change_from IS NULL THEN null ELSE changed END AS team_changes
""",
    scope=lambda p: (
        f"Grand Prix races in {years_text(p)}"
        + (f" at {p['circuit']}" if p.get("circuit") else "")
        + "; top 5 drivers and teams for each measure. Points are summed Grand Prix points, not the"
          " official standings (the graph has none): they can differ from the champion (1988: Prost"
          " scored most, Senna was champion) and sprint points are missing. Poles = started first."
        + (f" team_changes compares each driver's main team (most entries) in {p['change_from']}"
           f" and {p['change_to']}, as Milestone 2 query 5." if p.get("change_from") else "")),
)


# ---------------------------------------------------------------- retirements
ENGINE_FAILURES = ["Engine", "Engine fire", "Engine misfire"]
RETIREMENTS = Template(
    name="retirements",
    slots=("driver", "constructor", "race"),
    cypher="""
MATCH (res:Result)-[:FOR_RACE]->(r:Race)
WHERE r.year >= $year_from AND r.year <= $year_to AND ($race IS NULL OR r.name = $race)
MATCH (res)-[:BY_DRIVER]->(d:Driver), (res)-[:FOR_CONSTRUCTOR]->(t:Constructor),
      (res)-[:HAS_STATUS]->(s:Status)
WHERE NOT s.status IN $not_started
  AND ($driver IS NULL OR """ + _NAME + """ = $driver)
  AND ($constructor IS NULL OR t.constructor_name = $constructor)
WITH res, r, d, t, s, NOT (s.status = 'Finished' OR s.status STARTS WITH '+') AS out
WITH count(res) AS started_entries,
     sum(CASE WHEN out THEN 1 ELSE 0 END) AS retirements,
     sum(CASE WHEN out AND s.status IN $engine_failures THEN 1 ELSE 0 END) AS engine_failures,
     collect(CASE WHEN out THEN s.status END) AS reasons,
     collect(CASE WHEN out THEN {date: r.date, order: res.positionOrder,
             text: """ + _NAME + """ + ' (' + t.constructor_name + '): ' + s.status + ', '
                   + r.name + ' ' + toString(r.year) + ', after ' + toString(res.laps) + ' laps'} END) AS outs
WHERE started_entries > 0
RETURN started_entries, started_entries - retirements AS finished, retirements,
       round(toFloat(retirements) / started_entries, 3) AS retirement_rate, engine_failures,
       COLLECT { UNWIND reasons AS x WITH x, count(*) AS n ORDER BY n DESC, x LIMIT 5
                 RETURN x + ': ' + toString(n) } AS top_reasons,
       COLLECT { UNWIND outs AS o WITH o ORDER BY o.date DESC, o.order LIMIT 25
                 RETURN o.text } AS retired_list
""",
    scope=lambda p: (
        "Grand Prix entries that started"
        + (f" by {p['driver']}" if p.get("driver") else "")
        + (f" for {p['constructor']}" if p.get("constructor") else "")
        + (f" at the {p['race']}" if p.get("race") else "")
        + f" in {years_text(p)}."
        " A retirement = started but did not finish (status not Finished and not +N Laps);"
        " did-not-qualify and withdrawn cars are not counted. Engine failures = statuses"
        " Engine, Engine fire, Engine misfire. retired_list shows up to 25, most recent first."),
)


# ---------------------------------------------------------------- driver_profile
DRIVER_PROFILE = Template(
    name="driver_profile",
    slots=("driver",),
    cypher="""
MATCH (d:Driver)
WHERE """ + _NAME + """ = $driver
CALL (d) {
  OPTIONAL MATCH (d)<-[:BY_DRIVER]-(res:Result)-[:FOR_RACE]->(r:Race), (res)-[:HAS_STATUS]->(s:Status)
  WHERE NOT s.status IN $not_started
  WITH r
  ORDER BY r.date
  WITH collect(DISTINCT r) AS rs
  RETURN size(rs) AS starts, size(reduce(a = [], x IN rs | CASE WHEN x.year IN a THEN a ELSE a + x.year END)) AS seasons,
         rs[0] AS first, rs[-1] AS last
}
CALL (d) {
  OPTIONAL MATCH (d)<-[:BY_DRIVER]-(res:Result)-[:FOR_RACE]->(r:Race),
                 (res)-[:HAS_STATUS]->(s:Status), (res)-[:FOR_CONSTRUCTOR]->(t:Constructor)
  WHERE NOT s.status IN $not_started
  WITH t, min(r.year) AS y1, max(r.year) AS y2, count(DISTINCT r) AS n
  ORDER BY y1, t.constructor_name
  RETURN collect(t.constructor_name + ' (' + toString(y1)
                 + CASE WHEN y2 > y1 THEN '-' + toString(y2) ELSE '' END
                 + ', ' + toString(n) + ' races)') AS teams
}
RETURN """ + _NAME + """ AS driver, d.nationality AS nationality, toString(d.dob) AS date_of_birth,
       duration.between(d.dob, date()).years AS years_since_birth,
       d.number AS car_number, d.code AS driver_code, starts, seasons,
       first.name + ' ' + toString(first.year) AS first_race, toString(first.date) AS first_race_date,
       duration.between(d.dob, first.date).years AS age_at_first_race,
       last.name + ' ' + toString(last.year) AS last_race, toString(last.date) AS last_race_date,
       teams
LIMIT 1
""",
    scope=lambda p: (
        f"{p['driver']}'s profile from the Driver node and their Grand Prix starts."
        " years_since_birth counts to today: the data has no death dates, so it is not the age"
        " of a driver who has died. Car number and code exist only for modern drivers."
        " Teams are listed in the order the driver first raced for them. Data ends in 2024."),
)

TEMPLATES = {t.name: t for t in (DRIVER_TOTALS, CONSTRUCTOR_TOTALS, H2H_COMPARE, RACE_RESULTS,
                                 CIRCUIT_HISTORY, RACE_GRID, DRIVER_QUALI_TOTALS, RACE_PITSTOPS,
                                 SEASON_PITSTOPS, SEASON_RECORDS, RETIREMENTS, DRIVER_PROFILE)}
