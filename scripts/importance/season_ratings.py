"""Rate every team season on its own games and list the best. Writes nothing.

Usage: python season_ratings.py                 the 20 best team seasons
       python season_ratings.py 50 1936         the 50 best since 1936
       python season_ratings.py 1989 Houston    one team's season, game by game

The method is the game-score rating's (see measures.py), without the weight on recent seasons. Ratings are
points better than that year's average team, in today's scoring: the average FBS team from 1978 on, and the
average of all teams with at least 6 games in the data before that. Teams need 8 games to be listed.
"""
import sys
from collections import Counter, defaultdict

import numpy as np

from common import RAW, plain, read_csv
from measures import margin_transform, to_points

HOME_EDGE = .18  # where each season's home edge starts, from the rating over all seasons
transformed = margin_transform()

games, fbs = defaultdict(list), defaultdict(set)
for g in read_csv(RAW / "game_history.csv"):
    # Recent 0-0 scores are canceled games
    if (g["home_score"], g["away_score"]) != ("0", "0") or int(g["season"]) < 1950:
        games[int(g["season"])].append(g)
for r in read_csv(RAW / "conferences.csv"):
    fbs[int(r["season"])].add(r["team_id"])


def rate(season):
    """Each team's rating, games played, and whether it counts as top division, and the home edge."""
    played = games[season]
    slot = {t: k for k, t in enumerate(sorted({g[s] for g in played for s in ("home_id", "away_id")}))}
    n = len(slot)
    x = np.zeros((len(played), n + 1))
    for k, g in enumerate(played):
        x[k, slot[g["home_id"]]], x[k, slot[g["away_id"]]], x[k, n] = 1, -1, 1 - int(g["neutral_site"])
    start = np.zeros(n + 1)
    start[n] = HOME_EDGE
    y = np.array([transformed(g) for g in played])
    solved = start + np.linalg.solve(x.T @ x + np.eye(n + 1), x.T @ (y - x @ start))
    count = Counter(g[s] for g in played for s in ("home_id", "away_id"))
    top = {t for t in slot if (t in fbs[season] if fbs[season] else count[t] >= 6)}
    average = np.mean([solved[slot[t]] for t in top]) if len(top) > 5 else np.nan
    return {t: solved[k] - average for t, k in slot.items()}, count, top, solved[n]


def results(season, team):
    """(game, opponent's side, 1 at home or -1 away, points for, points against) for each of a team's games."""
    for g in sorted(games[season], key=lambda g: g["date"]):
        if g["home_id"] == team:
            yield g, "away", 1, int(g["home_score"]), int(g["away_score"])
        elif g["away_id"] == team:
            yield g, "home", -1, int(g["away_score"]), int(g["home_score"])


def record(season, team):
    scores = [(a, b) for *_, a, b in results(season, team)]
    wins, losses = sum(a > b for a, b in scores), sum(a < b for a, b in scores)
    ties = len(scores) - wins - losses
    return f"{wins}-{losses}" + (f"-{ties}" if ties else "")


def best(number, since):
    names = {(s, g[side + "_id"]): g[side] for s in games for g in games[s] for side in ("home", "away")}
    rated = []
    for season in games:
        if season >= since:
            rating, count, top, _ = rate(season)
            rated += [(rating[t], season, t) for t in top if count[t] >= 8 and not np.isnan(rating[t])]
    for place, (rating, season, team) in enumerate(sorted(rated, reverse=True)[:number], 1):
        print(f"{place:3}  {season} {names[season, team]:20} {record(season, team):7} {to_points(rating):+.1f}")


def explain(season, name):
    rating, _, top, edge = rate(season)
    names = {g[s + "_id"]: g[s] for g in games[season] for s in ("home", "away")}
    team = next((t for t, n in names.items() if plain(n) == plain(name)), None)
    if team is None:
        sys.exit(f"No games for {name} in {season}")
    order = sorted(top, key=lambda t: -rating[t])
    rank = lambda t: f"#{order.index(t) + 1}" if t in top else "lower division"
    print(f"{season} {names[team]}, {record(season, team)}: {to_points(rating[team]):+.1f}, {rank(team)}\n"
          "Each game, the opponent's rank and rating, and the rating this game alone would give:")
    for g, side, home, ours, theirs in results(season, team):
        other, neutral = g[side + "_id"], int(g["neutral_site"])
        alone = home * transformed(g) + rating[other] - home * edge * (1 - neutral)
        place = "vs" if home == 1 or neutral else "at"
        print(f"  {g['date']}  {place} {names[other]:20} {ours:3}-{theirs:<3} {rank(other):>14} "
              f"{to_points(rating[other]):+6.1f}  {to_points(alone):+6.1f}")


if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) >= 2 and not args[1].isdigit():
        explain(int(args[0]), " ".join(args[1:]))
    else:
        best(int(args[0]) if args else 20, int(args[1]) if len(args) > 1 else 0)
