"""Turn the raw data into one number per school for each part of the score."""
from collections import Counter, defaultdict

import numpy as np

from common import BY_ID, DATA, INDEX, LATEST, RAW, SCHOOLS, find_school, read_csv

N = len(SCHOOLS)

# Rough typical audience, in millions, for one game on each network (an assumption, not measured)
AUDIENCE = {
    "ABC": 4, "CBS": 4, "NBC": 4, "Fox": 4, "FOXNET": 4, "ESPN": 2, "ESPN2": .8, "FS1": .7, "TNT": .7,
    "Peacock": .7, "CW": .5, "SEC Network": .5, "BTN": .5, "USA Net": .5, "NFL Net": .4, "NBCSN": .4,
    "ACC Network": .3, "ESPNU": .25, "CBSSN": .15, "PACN": .15, "FS2": .15, "ESPNEWS": .15,
}
STREAMING = .05


def scale(x):
    """Rescale to 0-100."""
    return 100 * (x - x.min()) / (x.max() - x.min())


def fade(season, half_life):
    """Weight of a season: 1 now, halving every `half_life` years."""
    return .5 ** ((LATEST - int(season)) / half_life)


def ridge(rows, y, weights, penalty):
    """Weighted ridge regression. The last two columns are non-FBS opponents and the unpenalised intercept."""
    x = np.zeros((len(rows), N + 2))
    for i, row in enumerate(rows):
        for j, v in row:
            x[i, j] += v
    weights = np.array(weights)
    shrink = np.full(N + 2, float(penalty))
    shrink[-1] = 1e-6
    return np.linalg.solve(x.T @ (x * weights[:, None]) + np.diag(shrink), x.T @ (weights * np.array(y)))


def weighted_mean(rows, half_life):
    """Fading average per school from (school index, season, value)."""
    total, weight = np.zeros(N), np.zeros(N)
    for i, season, value in rows:
        w = fade(season, half_life)
        total[i] += w * value
        weight[i] += w
    return np.where(weight > 0, total / np.maximum(weight, 1e-9), np.nan)


def team_index(espn_id):
    return BY_ID.get(espn_id, N)  # every non-FBS opponent shares one slot


def tv_draw(games):
    """Audience = base + home draw + away draw, so credit is shared with the opponent."""
    games = [g for g in games if g["season_type"] == "regular" and int(g["season"]) >= 2016]
    return ridge(
        [[(team_index(g["home_id"]), 1), (team_index(g["away_id"]), 1), (N + 1, 1)] for g in games],
        [max(AUDIENCE.get(n, STREAMING) for n in g["networks"].split("|")) for g in games],
        [fade(g["season"], 5) for g in games], 2)


def margin_transform():
    """Function giving a game's home margin with blowouts shrunk, by a curve that changes smoothly over
    time (see fit_margins.py). Each season is put on the same scale so high-scoring years don't count extra.
    """
    curve = {r["season"]: (float(r["power"]), float(r["typical_size"])) for r in read_csv(DATA / "margin_curve.csv")}

    def transformed(g):
        margin = int(g["home_score"]) - int(g["away_score"])
        power, typical = curve[g["season"]]
        return np.sign(margin) * ((1 + abs(margin)) ** power - 1) / power / typical

    return transformed


def to_points(rating):
    """A game-score rating as a margin in the latest season's scoring."""
    curve = next(r for r in read_csv(DATA / "margin_curve.csv") if int(r["season"]) == LATEST)
    power, typical = float(curve["power"]), float(curve["typical_size"])
    return float(np.sign(rating) * ((1 + power * typical * abs(rating)) ** (1 / power) - 1))


def in_points(rating):
    """The same as text, such as "+22 pts"."""
    points = round(to_points(rating))
    return f"{points:+d} pts" if points else "0 pts"


def score_rating(games, half_life):
    """SRS-style rating: margin adjusted for opponent and home field."""
    transformed = margin_transform()
    return ridge(
        [[(team_index(g["home_id"]), 1), (team_index(g["away_id"]), -1), (N + 1, 1 - int(g["neutral_site"]))]
         for g in games],
        [transformed(g) for g in games],
        [fade(g["season"], half_life) for g in games], 1)


def attendance(games, half_life):
    return np.nan_to_num(weighted_mean(
        [(BY_ID[g["home_id"]], g["season"], int(g["attendance"])) for g in games
         if g["home_id"] in BY_ID and g["neutral_site"] == "0" and g["season"] != "2020"
         and int(g["attendance"]) >= 1000 and g["season_type"] == "regular"], half_life))


def finish_points(place):
    """A title counts a third more than 2nd place and nine times as much as 25th."""
    return 1 / (place + 2)


def poll_points(half_life, find=find_school, size=N, value=finish_points):
    """Points for every top 25 finish. Tied teams split the points for the places they cover."""
    rows = read_csv(RAW / "polls.csv")
    tied = Counter((r["season"], r["rank"]) for r in rows)
    points = np.zeros(size)
    for r in rows:
        i, n = find(r["team"]), tied[r["season"], r["rank"]]
        if i is not None:
            points[i] += sum(value(int(r["rank"]) + k) for k in range(n)) / n * fade(r["season"], half_life)
    return np.sqrt(points)


def draft_points(half_life):
    points = np.zeros(N)
    for r in read_csv(RAW / "draft_picks.csv"):
        i = find_school(r["college"])
        if i is not None:
            points[i] += np.exp(-(int(r["pick"]) - 1) / 75) * fade(r["year"], half_life)
    return np.sqrt(points)


def award_points(half_life, find=find_school, size=N):
    """A point for each consensus All-American and 3 more for a Heisman Trophy."""
    points = np.zeros(size)
    for file, worth in (("all_americans.csv", 1), ("heisman.csv", 3)):
        for r in read_csv(RAW / file):
            i = find(r["school"])
            if i is not None:
                points[i] += worth * fade(r["year"], half_life)
    return np.sqrt(points)


def sagarin(half_life):
    rows = [(find_school(r["team"]), r["season"], float(r["rating"])) for r in read_csv(RAW / "sagarin.csv")]
    return weighted_mean([r for r in rows if r[0] is not None], half_life)


def research():
    """Fading average of yearly spending, on a log scale. Schools NSF doesn't list get the minimum."""
    mean = weighted_mean(
        [(INDEX[r["school"]], r["fiscal_year"], int(r["spending_thousands"]))
         for r in read_csv(RAW / "research_spending.csv") if int(r["spending_thousands"]) > 0], 10)
    return np.log(np.where(np.isnan(mean), np.nanmin(mean), mean))


def academics(prefix="", schools=SCHOOLS):
    """Blend of rankings as a US News-equivalent national rank, returned as -log(rank).

    Half US News national, half the average of four global rankings. Forbes, WSJ and Washington
    Monthly weigh cost, earnings and mobility heavily, so they are only a fallback.
    With prefix "fcs_", returns the FCS schools given, converted the same way as FBS schools.
    """
    names = SCHOOLS + [s for s in schools if s not in INDEX]
    fbs = np.arange(len(names)) < N
    ranked = {r["school"]: r for p in {"", prefix} for r in read_csv(RAW / f"{p}academic_rankings.csv")}
    lists = ["usnwr_nu", "usnwr_w", "arwu_w", "qs_w", "thes_w", "forbes", "the_wsj", "wamo_nu"]
    x = np.array([[-np.log(float(ranked[s][k])) if ranked[s][k] else np.nan for k in lists] for s in names])
    national = x[:, 0]
    converted = np.full_like(x, np.nan)  # match each list's mean and spread to US News
    for j in range(len(lists)):
        has = ~np.isnan(x[:, j])
        both = has & ~np.isnan(national) & fbs
        spread = national[both].std() / x[both, j].std()
        converted[has, j] = national[both].mean() + spread * (x[has, j] - x[both, j].mean())

    q = np.full(len(names), np.nan)
    for i in range(len(names)):
        world = converted[i, 1:5][~np.isnan(converted[i, 1:5])]
        other = converted[i, 5:][~np.isnan(converted[i, 5:])]
        if not np.isnan(national[i]):
            share = .5 if len(world) >= 3 else .125 * len(world) / (.5 + .125 * len(world))
            q[i] = (1 - share) * national[i] + (share * world.mean() if len(world) else 0)
        elif len(world) or len(other):
            q[i] = (world if len(world) else other).mean()

    # Schools on no list: estimate from recent research spending
    recent = defaultdict(list)
    for p in {"", prefix}:
        for r in read_csv(RAW / f"{p}research_spending.csv"):
            recent[r["school"]].append((int(r["fiscal_year"]), int(r["spending_thousands"])))
    spend = np.array([np.log(np.mean([v for _, v in sorted(recent[s])[-5:]])) if s in recent else np.nan
                      for s in names])
    known = ~np.isnan(q) & ~np.isnan(spend) & fbs
    line, worst = np.polyfit(spend[known], q[known], 1), np.nanmin(q[fbs])
    for i in np.where(np.isnan(q))[0]:
        q[i] = worst if np.isnan(spend[i]) else max(np.polyval(line, spend[i]), worst)
    # US News ranks the academies with liberal arts colleges, so this is a judgement call
    for s in ("Army", "Navy", "Air Force"):
        q[INDEX[s]] = -np.log(50)
    return np.maximum(q, -np.log(450))[~fbs if prefix else fbs]


def valuations(column, predictors):
    """Published valuations in $M. Missing ones are predicted, capped at the lowest published value."""
    value = np.full(N, np.nan)
    for r in read_csv(RAW / "valuations.csv"):
        if r[column]:
            value[INDEX[r["school"]]] = float(r[column])
    known = ~np.isnan(value)
    x = np.c_[np.ones(N), predictors]
    fit = np.linalg.lstsq(x[known], np.log(value[known]), rcond=None)[0]
    return np.where(known, value, np.minimum(np.exp(x @ fit), np.nanmin(value))), ~known


def all_measures(history=25, performance=10):
    """Everything except the fan estimate. Arguments are half-lives in years."""
    games = read_csv(RAW / "games.csv")
    past_games = [g for g in read_csv(RAW / "game_history.csv") if g["home_id"] in BY_ID or g["away_id"] in BY_ID]
    m = {
        "tv": tv_draw(games)[:N], "attendance": attendance(games, performance), "polls": poll_points(history),
        "draft": draft_points(history), "awards": award_points(history),
        "sagarin": sagarin(performance),
        "score_rating": score_rating(past_games, history)[:N], "academics": academics(), "research": research(),
    }
    predictors = np.c_[tuple(scale(m[k]) / 100 for k in ("tv", "attendance", "polls", "score_rating"))]
    football, football_estimated = valuations("football_value_musd", predictors)
    department, department_estimated = valuations("department_value_musd", predictors)
    m["football_value"], m["department_value"] = np.sqrt(football), np.sqrt(department)
    return m, {"football_value_estimated": football_estimated, "department_value_estimated": department_estimated}
