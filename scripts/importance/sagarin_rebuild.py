"""Rebuild Jeff Sagarin's ratings from game scores, to see how they are made. Writes nothing.

Usage: python sagarin_rebuild.py           compare the rebuilt ratings with his, season by season
       python sagarin_rebuild.py --tune    find the settings below again, from the odd seasons only (about a minute)

Every component gives each team the rating where its results add up to what its opponents' ratings predict:

    sum over games of target(margin) = sum over games of P(d / spread)

where d is the rating difference plus home field and P is the normal curve. Only the target differs:

    ELO           WIN for a win and 1 - WIN for a loss, whatever the score
    the others    P(scale * margin ** power / spread), and RECENT gives later games more weight

The overall rating turns each component into a win probability against an average team, averages those and turns
the result back into points. Close, but not his exact formula: predictor, golden_mean and recent are approximations.
"""
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import date

import numpy as np
from scipy.optimize import brentq, minimize
from scipy.stats import norm

from common import RAW, read_csv

# (spread, win) for elo, (spread, power, scale) or (spread, power, scale, half-life in days) for the rest
EARLY = {"elo": (12.914, .943), "predictor": (39.715, 1.017, .899)}  # 2001-2012
LATE = {"predictor": (78.302, .988, .959), "golden_mean": (32.896, .677, 2.835),  # 2015 on
        "recent": (31.75, .587, 3.843, 67.701)}
BLEND_SPREAD = {"early": 18, "late": 20}


def era(season):
    """1998-2000 have no components and 2013-14 have others, so both borrow the early formula."""
    return ("early", EARLY) if season < 2015 else ("late", LATE)


class Season:
    ratings = read_csv(RAW / "sagarin_components.csv")
    edges = {int(r["season"]): r for r in read_csv(RAW / "sagarin_home_edges.csv")}
    games = None

    def __init__(self, season):
        if Season.games is None:
            Season.games = [g for g in read_csv(RAW / "game_history.csv") if int(g["season"]) >= 1998
                            and (g["home_score"], g["away_score"]) != ("0", "0")]
        self.season = season
        self.teams = list({r["espn_id"]: r for r in Season.ratings if int(r["season"]) == season and r["espn_id"]}.values())
        slot = {r["espn_id"]: i for i, r in enumerate(self.teams)}
        played, wins, losses = [g for g in Season.games if int(g["season"]) == season], Counter(), Counter()
        for g in played:
            home_won = int(g["home_score"]) > int(g["away_score"])
            for side, won in (("home_id", home_won), ("away_id", not home_won)):
                (wins if won else losses)[g[side]] += 1
        both = [g for g in played if g["home_id"] in slot and g["away_id"] in slot]
        self.home, self.away = (np.array([slot[g[k]] for g in both]) for k in ("home_id", "away_id"))
        self.margin = np.array([int(g["home_score"]) - int(g["away_score"]) for g in both])
        self.at_home = np.array([1 - int(g["neutral_site"]) for g in both])
        day = np.array([date.fromisoformat(g["date"]).toordinal() for g in both])
        self.age = day.max() - day
        # Teams with the same record in our data as on his page
        self.complete = np.array([wins[r["espn_id"]] == int(r["wins"]) and losses[r["espn_id"]] == int(r["losses"])
                                  for r in self.teams])
        self.fbs = self.complete & np.array([r["division"] == "A" for r in self.teams])

    def his(self, column):
        return np.array([float(r[column] or "nan") for r in self.teams])


def solve(s, target, spread, weight=1.):
    """Ratings and home edge that balance every team's results, by Newton's method."""
    n, i, j, weight = len(s.teams), s.home, s.away, np.ones(len(s.home)) * weight
    x = np.zeros(n + 1)
    x[n] = 3
    for _ in range(60):
        z = (x[i] - x[j] + x[n] * s.at_home) / spread
        miss, slope = weight * (target - norm.cdf(z)), weight * np.maximum(norm.pdf(z), 1e-4) / spread
        gap = np.bincount(i, miss, n + 1) - np.bincount(j, miss, n + 1)
        gap[:n] -= 1e-5 * x[:n]
        gap[n] = miss @ s.at_home
        a = np.zeros((n + 1, n + 1))
        for rows, columns, value in ((i, i, slope), (j, j, slope), (i, j, -slope), (j, i, -slope),
                                     (i, n, slope * s.at_home), (j, n, -slope * s.at_home)):
            np.add.at(a, (rows, np.broadcast_to(columns, rows.shape)), value)
        a[n, :n], a[n, n] = a[:n, n], slope @ s.at_home ** 2 + 1e-9
        a[np.arange(n), np.arange(n)] += 1e-5
        step = np.linalg.solve(a, gap)
        x += step * min(1, 15 / np.abs(step).max())
        if np.abs(step).max() < 1e-3:
            break
    return x[:n], x[n]


def component(s, name, settings):
    if name == "elo":
        spread, win = settings
        return solve(s, np.where(s.margin > 0, win, 1 - win), spread)
    spread, power, scale, *half_life = settings
    target = norm.cdf(scale * np.sign(s.margin) * np.abs(s.margin) ** power / spread)
    return solve(s, target, spread, .5 ** (s.age / half_life[0]) if half_life else 1)


def blend(parts, average, spread):
    chance = np.mean([norm.cdf((p - p[average].mean()) / spread) for p in parts], axis=0)
    return spread * norm.ppf(np.clip(chance, 1e-9, 1 - 1e-9))


def misses(ours, his, teams):
    """Differences after lining up the averages, since the overall level is arbitrary."""
    e = (ours - his)[teams]
    e = e[~np.isnan(e)]
    return e - e.mean()


def rms(e):
    return np.sqrt((e ** 2).mean())


def schedule_error(s):
    """How closely his schedule ratings follow from his ratings, 1998-2012."""
    r, edge = s.his("rating"), float(Season.edges[s.season]["rating"])
    faced = [[] for _ in s.teams]
    for i, j, h in zip(s.home, s.away, s.at_home):
        faced[i].append(r[j] - edge * h)
        faced[j].append(r[i] + edge * h)
    spread, error = 15 if s.season < 2011 else 16, []
    for i in np.where(s.fbs)[0]:
        v = np.array(faced[i])
        level = v.mean() if s.season < 2009 else brentq(
            lambda x: norm.cdf((x - v) / spread).sum() - len(v) / 2, v.min() - 1, v.max() + 1)
        error.append(abs(level - float(s.teams[i]["schedule"])))
    return np.median(error)


def compare(season):
    s = Season(season)
    label, settings = era(season)
    parts, edges = zip(*(component(s, name, q) for name, q in settings.items()))
    ours, his = blend(parts, s.fbs, BLEND_SPREAD[label]), s.his("rating")
    e = misses(ours, his, s.fbs)
    rank = lambda v: np.argsort(np.argsort(-v[s.fbs])) + 1
    a, b = rank(ours), rank(his)
    each = {name: rms(misses(p, s.his(name), s.fbs)) for name, p in zip(settings, parts) if not np.isnan(s.his(name)).all()}
    tuned = season % 2 and (2001 <= season <= 2011 or season >= 2015)
    print(f"{season} {'tuned' if tuned else 'test ':5}  typical miss {np.median(np.abs(e)):.2f}  rms {rms(e):.2f}  "
          f"rank off by {np.abs(a - b).mean():.1f}  top 25 shared {((a <= 25) & (b <= 25)).sum()}  "
          f"home edge {np.mean(edges):.2f} (his {Season.edges[season]['rating']})  "
          + (f"his schedule rating within {schedule_error(s):.3f}  " if season < 2013 else "")
          + "  ".join(f"{k} rms {v:.2f}" for k, v in each.items()), flush=True)


def tune(job):
    label, name = job
    start = {"elo": (11.5, .96), "predictor": (33, 1, 1), "golden_mean": (28, .57, 4), "recent": (28, .55, 4.5, 60)}[name]
    seasons = [Season(y) for y in (range(2001, 2012, 2) if label == "early" else range(2015, 2026, 2))]

    def error(q):
        if min(q) <= 0 or name == "elo" and q[1] >= 1:
            return 1e3
        return np.mean([rms(misses(component(s, name, q)[0], s.his(name), s.fbs)) for s in seasons])

    best = minimize(error, start, method="Nelder-Mead", options={"maxfev": 70})
    return f"{label} {name}: {best.x.round(3).tolist()}, rms {best.fun:.2f}"


if __name__ == "__main__":
    if "--tune" in sys.argv:
        with ProcessPoolExecutor(5) as pool:
            for line in pool.map(tune, [("early", k) for k in EARLY] + [("late", k) for k in LATE]):
                print(line)
    else:
        for season in range(1998, 2026):
            compare(season)
