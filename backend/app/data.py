"""Load the MoRTH / NCRB tables into one tidy 'series' table.

Every row: place, level, year, metric, value, source.
Metrics: accidents | killed | injured.
Different sources are kept separate on purpose: MoRTH and NCRB count slightly
differently, so we never mix them inside one comparison.
"""
from functools import lru_cache
from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).resolve().parents[2] / "data"

ALIASES = {
    "tn": "Tamil Nadu",
    "madras": "Chennai",
    "india": "All India",
    "nationwide": "All India",
    "delhi ut": "Delhi",
    "bangalore": "Bengaluru",
    "bombay": "Mumbai",
    "calcutta": "Kolkata",
    "trichy": "Tiruchirappalli",
    "53 cities": "All 53 cities",
    "53 major cities": "All 53 cities",
    "53 metropolitan cities": "All 53 cities",
}


def _rows(df, place, level, metric_cols, source):
    out = []
    for metric, col in metric_cols.items():
        if col not in df.columns:
            continue
        sub = df[[place, "year", col]].dropna()
        for p, y, v in sub.itertuples(index=False):
            out.append((str(p).strip(), level, int(y), metric, float(v), source))
    return out


@lru_cache(maxsize=1)
def load_series() -> pd.DataFrame:
    rows = []

    tn = pd.read_csv(DATA_DIR / "tamil_nadu_1993_2018.csv")
    tn["place"] = "Tamil Nadu"
    tn["injured"] = tn["grievously_injured"] + tn["minor_injured"]
    rows += _rows(
        tn, "place", "state", {"accidents": "total_accidents", "killed": "killed", "injured": "injured"},
        "Tamil Nadu series 1993-2018",
    )

    st = pd.read_csv(DATA_DIR / "india_states_2017_2020.csv")
    rows += _rows(
        st, "state", "state", {"accidents": "accidents", "killed": "killed", "injured": "injured"},
        "MoRTH (earlier reports) 2017-2020",
    )

    st2 = pd.read_csv(DATA_DIR / "india_states_accidents_2019_2023.csv")
    rows += _rows(st2, "state", "state", {"accidents": "accidents"}, "MoRTH 2023 report 2019-2023")

    ncrb = pd.read_csv(DATA_DIR / "india_states_cities_ncrb_2019.csv")
    for level in ncrb["level"].unique():
        sub = ncrb[ncrb["level"] == level]
        rows += _rows(
            sub, "name", level,
            {"accidents": "road_accidents", "killed": "died", "injured": "injured"},
            "NCRB 2019" if level == "india" else f"NCRB 2019 ({level})",
        )

    # NCRB deaths by place: summing the place categories gives total deaths per year.
    dp = pd.read_csv(DATA_DIR / "india_states_cities_deaths_by_place_2017_2019.csv")
    tot = dp.groupby(["name", "level", "year"], as_index=False)["died"].sum()
    for name, level, year, died in tot.itertuples(index=False):
        rows.append((name.strip(), level, int(year), "killed", float(died), "NCRB 2017-2019 (deaths by place, summed)"))

    df = pd.DataFrame(rows, columns=["place", "level", "year", "metric", "value", "source"])
    df = df.drop_duplicates(["place", "year", "metric", "source"])
    return df


def known_places() -> list[str]:
    return sorted(load_series()["place"].unique())


def normalise_place(name: str | None) -> str | None:
    if not name:
        return None
    key = name.strip().lower()
    key = ALIASES.get(key, key)
    for p in known_places():
        if p.lower() == key.lower():
            return p
    return None


def latest_year(place: str, metric: str) -> int | None:
    df = load_series()
    sub = df[(df.place == place) & (df.metric == metric)]
    return int(sub.year.max()) if len(sub) else None


def lookup(place: str, metric: str) -> dict[str, dict[int, float]]:
    """{source: {year: value}} for one place + metric."""
    df = load_series()
    sub = df[(df.place == place) & (df.metric == metric)]
    out: dict[str, dict[int, float]] = {}
    for src, g in sub.groupby("source"):
        out[src] = {int(y): float(v) for y, v in zip(g.year, g.value)}
    return out
