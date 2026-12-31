"""Estimate how many fans each team has and where they are -> data/fans.csv, data/fans_by_metro.csv

Usage: python fans.py          fit the model and write the estimates (a few seconds)
       python fans.py --test   also predict each surveyed team with that team left out (about a minute)

Fans in an area = population x interest in college football, split between teams by strength,
distance and home state. Five settings are tuned to fan counts Nate Silver published in 2011.
"""
import sys

import numpy as np
from scipy.optimize import minimize

from common import DATA, INDEX, RAW, SCHOOLS, read_csv, write_csv
from measures import all_measures, scale

TOTAL_FANS = 77.5e6  # midpoint of the 75-80 million in Silver's article


def miles(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(np.radians, (lat1, lon1, lat2, lon2))
    h = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lon2 - lon1) / 2) ** 2
    return 3959 * 2 * np.arcsin(np.sqrt(h))


def column(rows, name):
    return np.array([float(r[name]) for r in rows])


counties = read_csv(RAW / "counties.csv")
metros = read_csv(RAW / "metro_interest.csv")
campuses = {r["school"]: r for r in read_csv(RAW / "campus_locations.csv")}
campus_lat = np.array([float(campuses[s]["lat"]) for s in SCHOOLS])
campus_lon = np.array([float(campuses[s]["lon"]) for s in SCHOOLS])

lat, lon = column(counties, "lat"), column(counties, "lon")
state = np.array([c["state"] for c in counties])
county_lat, county_lon, county_state = lat, lon, state
to_metro = miles(lat[:, None], lon[:, None], column(metros, "lat"), column(metros, "lon"))
metro = to_metro.argmin(1)
fans = column(counties, "population") * column(metros, "interest")[metro]
fans *= TOTAL_FANS / fans.sum()
campus_state = state[miles(lat[:, None], lon[:, None], campus_lat, campus_lon).argmin(0)]

# Merge counties sharing a metro, state and distance band: ~4x faster, same answer to within 2%
band = np.digitize(to_metro.min(1), [25, 60])
keys, cell = np.unique([f"{m}|{s}|{b}" for m, s, b in zip(metro, state, band)], return_inverse=True)
total = np.bincount(cell, fans)
lat, lon, fans = np.bincount(cell, fans * lat) / total, np.bincount(cell, fans * lon) / total, total
metro = np.array([int(k.split("|")[0]) for k in keys])
state = np.array([k.split("|")[1] for k in keys])
distance = miles(lat[:, None], lon[:, None], campus_lat, campus_lon)
at_home = state[:, None] == campus_state[None, :]

measures, _ = all_measures()
strength = (3 * scale(measures["attendance"]) + 3 * scale(measures["polls"]) + 2 * scale(measures["draft"])
            + 2 * scale(measures["sagarin"])) / 1000

survey = read_csv(RAW / "silver_2011_fans.csv")
members = [[INDEX[s] for s in r["schools"].split("|")] for r in survey]
target = np.log(column(survey, "value"))
weight = column(survey, "weight")
metro_named = {m["metro"]: i for i, m in enumerate(metros)}


def shares(p):
    pull, decay, home, national, near = p
    near = np.exp(near)
    local = np.exp(pull * strength) * ((distance + near) / near) ** -decay * np.exp(max(home, 0) * at_home)
    w = local + np.exp(1.6 * pull * strength + national)
    return w / w.sum(1)[:, None]


def predict(p):
    share = shares(p)
    by_team = fans @ share / 1e6
    out = []
    for row, group in zip(survey, members):
        if row["metro"]:  # a team's share of one market
            here = metro == metro_named[row["metro"]]
            out.append(fans[here] @ share[here][:, group[0]] / fans[here].sum())
        else:  # fans in millions
            out.append(by_team[group].sum())
    return np.log(out), share


START = np.array([5, 2, 1.5, -5, np.log(40)])
SPREAD = np.array([3, 1, 1, 3, .7])


def fit(include=1, iterations=450):
    def loss(p):
        error = (predict(p)[0] - target) ** 2 * weight * include
        return error.sum() + .1 * (((p - START) / SPREAD) ** 2).sum() + 10 * min(p[2], 0) ** 2
    starts = (START, START + [2, 1, .5, -2, .5])
    options = dict(maxiter=iterations, xatol=.01, fatol=.003)
    return min((minimize(loss, s, method="Nelder-Mead", options=options) for s in starts), key=lambda r: r.fun).x


def leave_one_out():
    teams = [k for k, r in enumerate(survey) if len(members[k]) == 1 and not r["metro"]]
    model, simple = [], []
    for k in teams:
        # Hide the team, and any group total or market share that includes it
        include = np.array([members[k][0] not in m for m in members], float)
        model.append(predict(fit(include, 250))[0][k] - target[k])
        rest = [j for j in teams if j != k]
        line = np.polyfit([strength[members[j][0]] for j in rest], target[rest], 1)
        simple.append(np.polyval(line, strength[members[k][0]]) - target[k])
    for name, e in (("Fan model", model), ("Team strength alone", simple)):
        print(f"{name}: hidden teams typically off by {np.exp(np.abs(e).mean()):.2f}x, "
              f"correlation {np.corrcoef(target[teams] + e, target[teams])[0, 1]:.2f}")


if __name__ == "__main__":
    settings = fit()
    print("Settings (pull, decay, home state, national, log near-miles):", settings.round(2))
    share = predict(settings)[1]
    by_team = fans @ share
    write_csv(DATA / "fans.csv", ["school", "estimated_fans"],
              [[SCHOOLS[i], f"{by_team[i]:.2f}"] for i in np.argsort(-by_team)])
    rows = []
    for m, info in enumerate(metros):
        here = metro == m
        local = fans[here] @ share[here]
        rows += [[info["metro"], SCHOOLS[i], f"{local[i]:.2f}"] for i in np.argsort(-local) if local[i] >= 1000]
    write_csv(DATA / "fans_by_metro.csv", ["metro", "school", "estimated_fans"], rows)
    if "--test" in sys.argv:
        leave_one_out()
