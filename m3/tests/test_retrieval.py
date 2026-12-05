"""Member 2: every template's numbers must match the Milestone 1 CSVs (like M2's verify script).

Needs the Neo4j graph and ../data; skipped when either is missing.
Run from m3/:  ../.venv/Scripts/python -m pytest -q tests/test_retrieval.py
"""
from pathlib import Path

import pandas as pd
import pytest

from retrieval import db, run_template
from retrieval.templates import NOT_STARTED

DATA = Path(__file__).resolve().parents[2] / "data"
pytestmark = pytest.mark.skipif(not (DATA / "results.csv").exists() or not db.available(),
                                reason="needs the Neo4j graph and ../data CSVs")


@pytest.fixture(scope="module")
def csv():
    na = [chr(92) + "N"]                     # the CSVs write a missing value as backslash-N
    res = pd.read_csv(DATA / "results.csv", na_values=na)
    races = pd.read_csv(DATA / "races.csv", na_values=na)
    drivers = pd.read_csv(DATA / "drivers.csv", na_values=na)
    cons = pd.read_csv(DATA / "constructors.csv", na_values=na)
    circ = pd.read_csv(DATA / "circuits.csv", na_values=na)
    status = pd.read_csv(DATA / "status.csv", na_values=na)
    df = (res.merge(races[["raceId", "year", "circuitId"]], on="raceId")
             .merge(drivers.assign(driver=drivers.forename + " " + drivers.surname)[["driverId", "driver"]], on="driverId")
             .merge(cons[["constructorId", "name"]].rename(columns={"name": "team"}), on="constructorId")
             .merge(circ[["circuitId", "name"]].rename(columns={"name": "circuit"}), on="circuitId")
             .merge(status, on="statusId"))
    df["started"] = ~df.status.isin(NOT_STARTED)
    df["finished"] = (df.status == "Finished") | df.status.str.startswith("+")
    return df


def _driver_expected(df, driver, year_from=1950, year_to=2100, circuit=None, team=None):
    d = df[df.started & (df.driver == driver) & df.year.between(year_from, year_to)]
    if circuit:
        d = d[d.circuit == circuit]
    if team:
        d = d[d.team == team]
    best = d.groupby("raceId").position.min()            # a race counts once (shared drives)
    return {"starts": d.raceId.nunique(), "wins": int((best == 1).sum()),
            "podiums": int((best <= 3).sum()), "points": float(d.points.sum())}


@pytest.mark.parametrize("params", [
    {"driver": "Lewis Hamilton", "circuit": "Silverstone Circuit", "year_from": 1950, "year_to": 2019},
    {"driver": "Charles Leclerc", "season": 2022},
    {"driver": "Sebastian Vettel", "constructor": "Ferrari"},
    {"driver": "Fernando Alonso"},
    {"driver": "Juan Fangio"},                            # 1950s shared drives
])
def test_driver_totals_match_csv(csv, params):
    r = run_template("driver_performance", params)
    assert r.template == "driver_totals" and len(r.rows) == 1
    yf = params.get("season", params.get("year_from", 1950))
    yt = params.get("season", params.get("year_to", 2100))
    exp = _driver_expected(csv, params["driver"], yf, yt, params.get("circuit"), params.get("constructor"))
    got = r.rows[0]
    for k, v in exp.items():
        assert got[k] == pytest.approx(v), k


def test_known_answer_from_the_brief():
    row = run_template("driver_performance", {"driver": "Lewis Hamilton", "circuit": "Silverstone Circuit",
                                              "year_from": 1950, "year_to": 2019}).rows[0]
    assert (row["starts"], row["wins"]) == (13, 6)


def test_empty_result_gives_no_rows():
    assert run_template("driver_performance", {"driver": "Charles Leclerc", "season": 1990}).rows == []


def test_user_text_stays_a_parameter():
    nasty = "x' OR 1=1 //"
    r = run_template("driver_performance", {"driver": nasty})
    assert r.rows == [] and nasty not in r.cypher and r.params["driver"] == nasty



# ---------------------------------------------------------------- constructor_totals
@pytest.mark.parametrize("params", [
    {"constructor": "Williams", "year_from": 2014, "year_to": 2021},     # the brief's example
    {"constructor": "Red Bull", "season": 2024},
    {"constructor": "Ferrari", "circuit": "Autodromo Nazionale di Monza"},
    {"constructor": "McLaren"},
])
def test_constructor_totals_match_csv(csv, params):
    r = run_template("constructor_performance", params)
    assert r.template == "constructor_totals" and len(r.rows) == 1
    yf = params.get("season", params.get("year_from", 1950))
    yt = params.get("season", params.get("year_to", 2100))
    d = csv[(csv.team == params["constructor"]) & csv.year.between(yf, yt)]
    if params.get("circuit"):
        d = d[d.circuit == params["circuit"]]
    got = r.rows[0]
    assert got["races"] == d.raceId.nunique()
    assert got["entries"] == len(d)
    assert got["wins"] == d[d.position == 1].raceId.nunique()
    assert got["podiums"] == len(d[d.position <= 3][["raceId", "position"]].drop_duplicates())
    assert got["points"] == pytest.approx(d.points.sum())
    assert got["reliability"] == pytest.approx(round(d.finished.sum() / len(d), 3))


def test_williams_reliability_equals_milestone2_query2():
    row = run_template("constructor_performance",
                       {"constructor": "Williams", "year_from": 2014, "year_to": 2021}).rows[0]
    assert (row["entries"], row["finished"], row["reliability"]) == (320, 266, 0.831)


def test_line_up_for_one_season():
    row = run_template("constructor_performance", {"constructor": "Red Bull", "season": 2024}).rows[0]
    assert {x.split(" (")[0] for x in row["main_drivers"]} == {"Max Verstappen", "Sergio Pérez"}


# ---------------------------------------------------------------- h2h_compare
def test_head_to_head_teammates_match_csv(csv):
    a, b, team = "Lando Norris", "Daniel Ricciardo", "McLaren"
    r = run_template("head_to_head", {"driver": a, "driver2": b, "constructor": team})
    rows = {x["driver"]: x for x in r.rows}
    assert r.template == "h2h_compare" and set(rows) == {a, b}
    d = csv[csv.started & (csv.team == team)]
    da = d[d.driver == a].groupby("raceId").positionOrder.min()
    db_ = d[d.driver == b].groupby("raceId").positionOrder.min()
    shared = da.index.intersection(db_.index)
    assert rows[a]["shared_races"] == len(shared)
    assert rows[a]["finished_ahead_in_shared_races"] == int((da[shared] < db_[shared]).sum())
    assert rows[b]["finished_ahead_in_shared_races"] == int((db_[shared] < da[shared]).sum())


def test_head_to_head_rivals_totals(csv):
    r = run_template("head_to_head", {"driver": "Lewis Hamilton", "driver2": "Max Verstappen", "season": 2021})
    rows = {x["driver"]: x for x in r.rows}
    for name in rows:
        assert rows[name]["points"] == pytest.approx(_driver_expected(csv, name, 2021, 2021)["points"])
    assert rows["Max Verstappen"]["races_as_teammates"] == 0


# ---------------------------------------------------------------- race_results + circuit_history
M2_RELATIONSHIPS = {("Race", "AT_CIRCUIT", "Circuit"), ("Race", "IN_SEASON", "Season"),
                    ("Result", "FOR_RACE", "Race"), ("Result", "BY_DRIVER", "Driver"),
                    ("Result", "FOR_CONSTRUCTOR", "Constructor"), ("Result", "HAS_STATUS", "Status"),
                    ("Qualifying", "FOR_RACE", "Race"), ("Qualifying", "BY_DRIVER", "Driver"),
                    ("Qualifying", "FOR_CONSTRUCTOR", "Constructor"),
                    ("PitStop", "FOR_RACE", "Race"), ("PitStop", "BY_DRIVER", "Driver")}


def test_race_results_brief_example(csv):
    r = run_template("race_circuit_facts", {"race": "German Grand Prix", "season": 2019})
    assert r.template == "race_results"
    assert r.rows[0]["driver"] == "Max Verstappen" and r.rows[0]["finish"] == "1"
    assert r.rows[0]["circuit"] == "Hockenheimring"
    race_ids = csv[(csv.year == 2019)].merge(
        pd.read_csv(DATA / "races.csv")[["raceId", "name"]], on="raceId")
    assert len(r.rows) == (race_ids.name == "German Grand Prix").sum()
    # the drawn subgraph uses only real Milestone 2 relationships, in their direction
    labels = {n["id"]: n["label"] for n in r.graph.nodes}
    for e in r.graph.edges:
        assert (labels[e["source"]], e["type"], labels[e["target"]]) in M2_RELATIONSHIPS


def test_race_by_circuit_and_season():
    r = run_template("race_circuit_facts", {"circuit": "Autodromo Nazionale di Monza", "season": 2021})
    assert r.template == "race_results" and r.rows[0]["race"] == "Italian Grand Prix"


def test_circuit_history_match_csv(csv):
    races = pd.read_csv(DATA / "races.csv")
    r = run_template("race_circuit_facts", {"circuit": "Circuit de Monaco"})
    row = r.rows[0]
    assert r.template == "circuit_history"
    assert row["races_held"] == (races.circuitId == 6).sum()
    assert row["first_year"] == 1950 and row["most_wins_drivers"][0] == "Ayrton Senna: 6"


# ---------------------------------------------------------------- helpers for the CSV side
def _read(name):
    return pd.read_csv(DATA / name, na_values=[chr(92) + "N"])


@pytest.fixture(scope="module")
def names():
    d = _read("drivers.csv")
    return dict(zip(d.driverId, d.forename + " " + d.surname))


def _race_id(name, year):
    races = _read("races.csv")
    return int(races[(races.name == name) & (races.year == year)].raceId.iloc[0])


# ---------------------------------------------------------------- qualifying_grid
def test_race_grid_brief_example_monza_2021(csv):
    r = run_template("qualifying_grid", {"circuit": "Autodromo Nazionale di Monza", "season": 2021})
    assert r.template == "race_grid"
    d = csv[(csv.year == 2021) & (csv.circuit == "Autodromo Nazionale di Monza")]
    ok = d[(d.grid > 0) & d.position.notna()]
    best = ok.loc[(ok.grid - ok.position).idxmax()]
    row = r.rows[0]
    assert row["most_places_gained"][0].startswith(f"{best.driver}: +{int(best.grid - best.position)}")
    assert row["pole_sitter"] == d[d.grid == 1].driver.iloc[0]


def test_race_grid_one_driver():
    row = run_template("qualifying_grid", {"driver": "Max Verstappen", "race": "Monaco Grand Prix",
                                           "season": 2023}).rows[0]
    assert (row["driver_grid"], row["driver_qualifying_position"], row["driver_q3"]) == (1, 1, "1:11.365")


@pytest.mark.parametrize("driver,yf,yt", [("Lewis Hamilton", 2019, 2019), ("Lando Norris", 2023, 2023),
                                          ("Ayrton Senna", 1950, 2100)])
def test_driver_quali_totals_match_csv(csv, names, driver, yf, yt):
    r = run_template("qualifying_grid", {"driver": driver, "year_from": yf, "year_to": yt})
    assert r.template == "driver_quali_totals"
    d = csv[csv.started & (csv.driver == driver) & csv.year.between(yf, yt)]
    grid = d[d.grid > 0].groupby("raceId").grid.min()
    q = _read("qualifying.csv").merge(_read("races.csv")[["raceId", "year"]], on="raceId")
    q = q[(q.driverId.map(names) == driver) & q.year.between(yf, yt)]
    row = r.rows[0]
    assert row["poles"] == int((grid == 1).sum())
    assert row["qualifying_sessions"] == len(q)
    assert row["q3_appearances"] == int(q.q3.notna().sum())


# ---------------------------------------------------------------- pit_stops
def test_race_pitstops_brief_example_qatar_2023(names):
    r = run_template("pit_stops", {"race": "Qatar Grand Prix", "season": 2023})
    ps = _read("pit_stops.csv")
    ps = ps[ps.raceId == _race_id("Qatar Grand Prix", 2023)]
    fastest = ps[ps.milliseconds <= 60000].sort_values("milliseconds").iloc[0]
    row = r.rows[0]
    assert r.template == "race_pitstops" and row["total_stops"] == len(ps)
    assert row["drivers_who_stopped"] == ps.driverId.nunique()
    assert row["fastest_stops"][0] == f"{names[fastest.driverId]}: {fastest.duration} s on lap {fastest.lap}"


def test_red_flag_stop_is_labelled():
    row = run_template("pit_stops", {"race": "British Grand Prix", "season": 2021,
                                     "driver": "Lewis Hamilton"}).rows[0]
    assert row["driver_stops"] == 2 and "red flag" in row["driver_stop_list"][0]


def test_season_pitstops_match_csv(names):
    r = run_template("pit_stops", {"season": 2022})
    ps = _read("pit_stops.csv").merge(_read("races.csv")[["raceId", "year"]], on="raceId")
    ps = ps[ps.year == 2022]
    ok = ps[ps.milliseconds <= 60000]
    g = ok.groupby("driverId").milliseconds.agg(["mean", "size"])
    best = g[g["size"] >= 5]["mean"].idxmin()
    row = r.rows[0]
    assert r.template == "season_pitstops" and row["total_stops"] == len(ps)
    assert row["fastest_average_stop"][0].startswith(names[best] + ":")


def test_no_pit_stop_data_gives_no_rows():
    assert run_template("pit_stops", {"season": 2005}).rows == []


# ---------------------------------------------------------------- season_history
def test_season_points_leader_and_counts(csv):
    row = run_template("season_history", {"season": 2016}).rows[0]
    d = csv[csv.started & (csv.year == 2016)]
    pts = d.groupby("driver").points.sum().sort_values(ascending=False)
    assert row["most_points_drivers"][0] == f"{pts.index[0]}: {pts.iloc[0]}"
    assert row["races"] == d.raceId.nunique() and row["drivers"] == d.driver.nunique()


def test_all_time_wins_record(csv):
    row = run_template("season_history", {}).rows[0]
    wins = csv[csv.position == 1].groupby("driver").raceId.nunique().sort_values(ascending=False)
    assert row["most_wins_drivers"][0] == f"{wins.index[0]}: {wins.iloc[0]}"
    assert row["team_changes"] is None                  # only asked for with two years


def test_team_changes_equal_milestone2_query5(csv):
    row = run_template("season_history", {"year_from": 2020, "year_to": 2021}).rows[0]
    d = csv[csv.year.isin([2020, 2021])]
    main = (d.groupby(["driver", "year", "constructorId", "team"]).size().reset_index(name="n")
              .sort_values(["n", "constructorId"], ascending=[False, True])
              .groupby(["driver", "year"]).first().team.unstack().dropna())
    changed = main[main[2020] != main[2021]]
    assert row["drivers_changed_teams"] == len(changed) == 6
    assert {x.split(":")[0] for x in row["team_changes"]} == set(changed.index)


# ---------------------------------------------------------------- retirements
@pytest.mark.parametrize("params", [
    {"driver": "Lewis Hamilton", "season": 2016},
    {"season": 2010},
    {"race": "Monaco Grand Prix", "season": 2021},
    {"constructor": "Ferrari", "season": 2006},
])
def test_retirements_match_csv(csv, params):
    r = run_template("retirements", params)
    y = params["season"]
    d = csv[csv.started & (csv.year == y)]
    if "driver" in params:
        d = d[d.driver == params["driver"]]
    if "constructor" in params:
        d = d[d.team == params["constructor"]]
    if "race" in params:
        d = d[d.raceId == _race_id(params["race"], y)]
    out = d[~d.finished]
    row = r.rows[0]
    assert (row["started_entries"], row["retirements"]) == (len(d), len(out))
    assert row["engine_failures"] == int(out.status.isin(["Engine", "Engine fire", "Engine misfire"]).sum())
    top = out.status.value_counts()
    assert int(row["top_reasons"][0].split(": ")[1]) == top.iloc[0]


# ---------------------------------------------------------------- driver_profile
def test_driver_profile_match_csv(csv):
    row = run_template("driver_profile", {"driver": "Kimi Räikkönen"}).rows[0]
    d = csv[csv.started & (csv.driver == "Kimi Räikkönen")]
    races = _read("races.csv").set_index("raceId")
    first = races.loc[d.raceId].sort_values("date").iloc[0]
    assert row["starts"] == d.raceId.nunique() and row["seasons"] == d.year.nunique()
    assert row["first_race"] == f"{first['name']} {first.year}"
    assert row["nationality"] == "Finnish" and row["driver_code"] == "RAI"
    assert [t.split(" (")[0] for t in row["teams"]] == ["Sauber", "McLaren", "Ferrari", "Lotus F1", "Alfa Romeo"]


def test_unknown_intent_gives_no_rows():
    r = run_template("out_of_scope", {})
    assert r.rows == [] and r.template == "none"
