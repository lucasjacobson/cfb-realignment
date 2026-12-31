"""Score today's FCS schools, and former FBS schools now in neither division, on the FBS scale -> data/fcs_importance.csv, js/fcs.js

Usage: python fcs.py    (after fans.py and score.py)

Every part uses the same formula as measures.py. The FBS results are held fixed and the FCS schools
are measured against them, so nothing here can change an FBS score. Values below the lowest FBS
school are negative.
"""
import json
from collections import Counter

import numpy as np

import fans
import measures as m
from common import BY_ID, DATA, RAW, ROOT, other_teams, plain, read_csv, write_csv
from details import academic_notes, money
from score import WEIGHTS, combine_raw, load

FCS = read_csv(DATA / "fcs_schools.csv")
NAMES = [s["school"] for s in FCS]
SLOT = {s["espn_id"]: i for i, s in enumerate(FCS)}
K = len(FCS)
LOOKUP = {}
for i, s in enumerate(FCS):
    for name in (s["school"], f'{s["school"]} {s["mascot"]}', *s["other_names"].split(";")):
        LOOKUP[plain(name)] = i


def find(name):
    return LOOKUP.get(plain(name)) if name else None


def relative_ridge(games, target, weight, away_sign, home_edge, fbs, penalty):
    """Solve for FCS teams with every FBS value fixed. `fbs` is the full result of measures.ridge.

    Teams start from the value shared by all non-FBS opponents in the FBS model, and move away from
    it as their games add evidence. Opponents in neither division, mostly from Division II, share
    one value of their own.
    """
    start, edge = fbs[-2], fbs[-1]
    x, y, w = np.zeros((len(games), K + 1)), np.zeros(len(games)), np.zeros(len(games))
    for row, g in enumerate(games):
        y[row], w[row] = target(g) - edge * home_edge(g), weight(g)
        for side, sign in (("home_id", 1), ("away_id", away_sign)):
            if g[side] in BY_ID:
                y[row] -= sign * fbs[BY_ID[g[side]]]
            else:
                x[row, SLOT.get(g[side], K)] += sign
                y[row] -= sign * start
    return start + np.linalg.solve(x.T @ (x * w[:, None]) + penalty * np.eye(K + 1), x.T @ (w * y))[:K]


def weighted_mean(rows, half_life):
    total, weight = np.zeros(K), np.zeros(K)
    for i, season, value in rows:
        w = m.fade(season, half_life)
        total[i] += w * value
        weight[i] += w
    return np.where(weight > 0, total / np.maximum(weight, 1e-9), np.nan)


def involving_fcs(games):
    return [g for g in games if g["home_id"] in SLOT or g["away_id"] in SLOT]


all_games = read_csv(RAW / "games.csv")
fcs_games = involving_fcs(all_games + read_csv(RAW / "fcs_games.csv"))
history = read_csv(RAW / "game_history.csv")
on_tv = Counter(SLOT.get(g[side]) for g in fcs_games for side in ("home_id", "away_id")
                if g["season_type"] == "regular" and int(g["season"]) >= 2016)
NO_FOOTBALL = np.array([s["conference"] == "No football" for s in FCS])


def tv():
    recent = [g for g in fcs_games if g["season_type"] == "regular" and int(g["season"]) >= 2016]
    audience = lambda g: max(m.AUDIENCE.get(n, m.STREAMING) for n in g["networks"].split("|"))
    value = relative_ridge(recent, audience, lambda g: m.fade(g["season"], 5), 1, lambda g: 1, m.tv_draw(all_games), 2)
    return np.where([on_tv[i] > 0 for i in range(K)], value, np.nan)  # nan without any games


def score_rating(half_life=25):
    fbs = m.score_rating([g for g in history if g["home_id"] in BY_ID or g["away_id"] in BY_ID], half_life)
    return relative_ridge(involving_fcs(history), m.margin_transform(), lambda g: m.fade(g["season"], half_life), -1,
                          lambda g: 1 - int(g["neutral_site"]), fbs, 1)


def attendance():
    return weighted_mean(
        [(SLOT[g["home_id"]], g["season"], int(g["attendance"])) for g in fcs_games
         if g["home_id"] in SLOT and g["neutral_site"] == "0" and g["season"] != "2020"
         and int(g["attendance"]) >= 200 and g["season_type"] == "regular"], 10)


def polls(half_life=25):
    points = np.zeros(K)
    for r in read_csv(RAW / "polls.csv"):
        if find(r["team"]) is not None:
            points[find(r["team"])] += (26 - min(int(r["rank"]), 25)) * m.fade(r["season"], half_life)
    return np.sqrt(points)


def draft(half_life=25):
    points = np.zeros(K)
    for r in read_csv(RAW / "draft_picks.csv"):
        if find(r["college_team"]) is not None:
            points[find(r["college_team"])] += np.exp(-(int(r["pick"]) - 1) / 75) * m.fade(r["year"], half_life)
    return np.sqrt(points)


def sagarin():
    return weighted_mean([(find(r["team"]), r["season"], float(r["rating"]))
                          for r in read_csv(RAW / "sagarin.csv") if find(r["team"]) is not None], 10)


def research(lowest):
    """Schools NSF doesn't list get the lowest value of any school, FBS or FCS."""
    mean = np.log(weighted_mean([(NAMES.index(r["school"]), r["fiscal_year"], int(r["spending_thousands"]))
                                 for r in read_csv(RAW / "fcs_research_spending.csv")
                                 if int(r["spending_thousands"]) > 0], 10))
    return np.where(np.isnan(mean), min(lowest, np.nanmin(mean)), mean)


def fan_counts(parts, fbs):
    """Fans each school would have if it alone joined the FBS teams in the fan model."""
    on_scale = lambda k: 100 * (parts[k] - fbs[k].min()) / np.ptp(fbs[k])
    strength = (3 * on_scale("attendance") + 3 * on_scale("polls") + 2 * on_scale("draft")
                + 2 * on_scale("sagarin")) / 1000
    place = {r["school"]: (float(r["lat"]), float(r["lon"])) for r in read_csv(RAW / "fcs_campus_locations.csv")}
    lat, lon = np.array([place[s] for s in NAMES]).T
    pull, decay, home, national, near = fans.fit()
    near = np.exp(near)

    def appeal(strength, lat, lon):
        distance = fans.miles(fans.lat[:, None], fans.lon[:, None], lat, lon)
        nearest = fans.miles(fans.county_lat[:, None], fans.county_lon[:, None], lat, lon).argmin(0)
        at_home = fans.state[:, None] == fans.county_state[nearest][None, :]
        return (np.exp(pull * strength) * ((distance + near) / near) ** -decay * np.exp(max(home, 0) * at_home)
                + np.exp(1.6 * pull * strength + national))

    rivals = appeal(fans.strength, fans.campus_lat, fans.campus_lon).sum(1)[:, None]
    own = appeal(strength, lat, lon)
    return fans.fans @ (own / (rivals + own))


def measure():
    fbs, _ = load()
    parts = {"tv": tv(), "score_rating": score_rating(), "attendance": attendance(), "polls": polls(),
             "draft": draft(), "sagarin": sagarin(), "research": research(fbs["research"].min()),
             "academics": m.academics("fcs_", NAMES)}
    parts["attendance"][NO_FOOTBALL] = 0
    for k in ("attendance", "tv"):  # no recent games in the data
        parts[k] = np.where(np.isnan(parts[k]), np.nanmin(parts[k][~NO_FOOTBALL]), parts[k])
    # Some schools have no Sagarin ratings since 1998, so estimate those from the game rating
    rated = ~np.isnan(parts["sagarin"])
    line = np.polyfit(parts["score_rating"][rated], parts["sagarin"][rated], 1)
    parts["sagarin"] = np.where(rated, parts["sagarin"], np.polyval(line, parts["score_rating"]))
    parts["fans"] = np.sqrt(fan_counts(parts, fbs))
    # Neither valuation list includes any FCS school, so they get the lowest published value, like unlisted FBS schools
    for k in ("football_value", "department_value"):
        parts[k] = np.full(K, fbs[k].min())
    raw, fcs_raw = combine_raw(fbs, fbs), combine_raw(parts, fbs)
    score = 100 * (fcs_raw - raw.min()) / np.ptp(raw)
    points = {k: 100 * (parts[k] - fbs[k].min()) / np.ptp(fbs[k]) for k in WEIGHTS}
    return score, parts, points, rated


def figures(parts, rated):
    """The readable figures for the site, as in details.py."""
    recent = [g for g in fcs_games if g["season_type"] == "regular" and int(g["season"]) >= 2016]
    major = [g for g in recent if any(m.AUDIENCE.get(n, 0) >= 2 for n in g["networks"].split("|"))]
    shown = Counter(SLOT.get(g[side]) for g in major for side in ("home_id", "away_id"))
    finishes = Counter(find(r["team"]) for r in read_csv(RAW / "polls.csv"))
    picks = Counter(find(r["college_team"]) for r in read_csv(RAW / "draft_picks.csv"))
    funded = {r["school"] for r in read_csv(RAW / "fcs_research_spending.csv")}
    return [{
        "football_value": "≤" + money(parts["football_value"][i] ** 2 * 1e6),
        "department_value": "≤" + money(parts["department_value"][i] ** 2 * 1e6),
        "polls": str(finishes[i]),
        "fans": f'{parts["fans"][i] ** 2 / 1e3:.0f}K',
        "attendance": f'{parts["attendance"][i]:,.0f}' if on_tv[i] else "–",
        "tv": f"{100 * shown[i] / on_tv[i]:.0f}%" if on_tv[i] else "–",
        "sagarin": ("" if rated[i] else "~") + f'{parts["sagarin"][i]:.1f}',
        "score_rating": f'{parts["score_rating"][i]:+.2f}',
        "draft": str(picks[i]),
        "academics": f'#{np.exp(-parts["academics"][i]):.0f}',
        "research": money(np.exp(parts["research"][i]) * 1e3) if NAMES[i] in funded else "–",
    } for i in range(K)]


def write_site(score, points, figure):
    """The schools with their scores and details."""
    notes = academic_notes("fcs_")
    teams = "".join(f'  {json.dumps({k: v for k, v in t.items() if k != "campus"}, ensure_ascii=False)},\n' for t in other_teams())
    text = lambda x: json.dumps(x, ensure_ascii=False)
    scores = "".join(f'  "{FCS[i]["espn_id"]}": {score[i]:.4f}, // {NAMES[i]}\n' for i in range(K))
    details = "".join(
        f'  "{FCS[i]["espn_id"]}": {text([[figure[i][k], round(float(points[k][i]), 1), None] + ([notes[NAMES[i]]] if k == "academics" else []) for k in WEIGHTS])}, // {NAMES[i]}\n'
        for i in range(K))
    (ROOT / "js" / "fcs.js").write_text(
        "// Generated by scripts/importance/fcs.py. Do not edit by hand.\n"
        "// Every FCS school, and the former FBS schools that are in neither division now\n"
        f"const OTHER_TEAMS = [\n{teams}];\n"
        "// Scored on the FBS scale. Below 0 means below the lowest FBS school.\n"
        f"const OTHER_SCORES = {{\n{scores}}};\n"
        f"// The same parts as in details.js, without ranks\nObject.assign(DETAILS, {{\n{details}}});\n", "utf8", newline="\n")


if __name__ == "__main__":
    score, parts, points, rated = measure()
    write_site(score, points, figures(parts, rated))
    write_csv(DATA / "fcs_importance.csv", ["school", "conference", "score", *WEIGHTS],
              [[NAMES[i], FCS[i]["conference"], f"{score[i]:.6f}", *(f"{points[k][i]:.6f}" for k in WEIGHTS)]
               for i in np.argsort(-score)])
