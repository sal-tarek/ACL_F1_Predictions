"""Name lists for drivers, teams, circuits and Grand Prix names.

Built once from the CSVs in ../data. Used by name replacing (preprocess.py)
and later by entity extraction.
"""

import re
import unicodedata
from pathlib import Path

import pandas as pd

DATA = Path(__file__).resolve().parent.parent / "data"

# Extra spellings people type that are not in the CSVs.
TEAM_ALIASES = {
    "redbull": "Red Bull",
    "red bull racing": "Red Bull",
    "mercedes amg": "Mercedes",
    "merc": "Mercedes",
    "aston": "Aston Martin",
    "alpine": "Alpine F1 Team",
    "haas": "Haas F1 Team",
}
CIRCUIT_ALIASES = {  # common names that differ from the CSV name and city
    "monaco": "Circuit de Monaco",
    "interlagos": "Autódromo José Carlos Pace",
    "bahrain": "Bahrain International Circuit",
    "singapore": "Marina Bay Street Circuit",
    "las vegas": "Las Vegas Street Circuit",
    "qatar": "Losail International Circuit",
    "cota": "Circuit of the Americas",
}
RACE_ALIASES = {
    "brazilian grand prix": "São Paulo Grand Prix",  # renamed from 2021 in the data
}


def plain(text):
    """Lower case, accents removed ('Pérez' -> 'perez'), '&amp;' fixed."""
    text = text.replace("&amp;", "&")
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return text.lower().strip()


def load_names():
    """Return a dict: kind -> {plain name: [original values]}.

    One name can point to several values, e.g. 'hamilton' -> Lewis and Duncan.
    """
    read = lambda f: pd.read_csv(DATA / f, na_values=["\\N"])
    drivers = read("drivers.csv")
    teams = read("constructors.csv")
    circuits = read("circuits.csv")
    races = read("races.csv")

    names = {"DRIVER": {}, "TEAM": {}, "CIRCUIT": {}, "RACE": {}}

    def add(kind, key, value):
        names[kind].setdefault(plain(key), [])
        if value not in names[kind][plain(key)]:
            names[kind][plain(key)].append(value)

    for _, d in drivers.iterrows():
        full = f"{d.forename} {d.surname}"
        add("DRIVER", full, full)
        add("DRIVER", d.surname, full)

    for _, t in teams.iterrows():
        add("TEAM", t["name"], t["name"])
    for alias, team in TEAM_ALIASES.items():
        add("TEAM", alias, team)

    for _, c in circuits.iterrows():
        add("CIRCUIT", c["name"], c["name"])
        add("CIRCUIT", c["location"], c["name"])
    for alias, circuit in CIRCUIT_ALIASES.items():
        add("CIRCUIT", alias, circuit)

    for name in races["name"].unique():
        add("RACE", name, name)
    for alias, race in RACE_ALIASES.items():
        add("RACE", alias, race)

    return names


if __name__ == "__main__":
    names = load_names()
    for kind, table in names.items():
        print(f"{kind:8s} {len(table):5d} names")
    print("hamilton ->", names["DRIVER"]["hamilton"])
    print("redbull  ->", names["TEAM"]["redbull"])
