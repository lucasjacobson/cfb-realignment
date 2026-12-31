"""Learn how much blowouts should count in each season -> data/margin_curve.csv

A margin m becomes sign(m) * ((1 + |m|)^p - 1) / p. With p = 1 every point counts fully; smaller
values shrink blowouts. For each p, teams get a separate rating every season and predict games held
out of the fit. The best p has the highest Box-Cox likelihood: squared error between transformed
margin and rating difference, plus the Jacobian term that stops the function shrinking everything
to zero. Each season borrows from its neighbours, with Gaussian weights. Their width is the largest
that fits left-out seasons about as well as the best one.
"""
from collections import Counter

import numpy as np

from common import BY_ID, DATA, RAW, read_csv, write_csv

POWERS = np.round(np.arange(.3, 1.301, .01), 2)
WIDTHS = [2, 3, 5, 7, 10, 15, 20, 30, 50, 1000]  # years; 1000 is one p for all time
FOLDS = 5
PENALTY = 1
MIN_GAMES = 500  # seasons with fewer nearby games copy the first season that has enough


def season_errors(games, rng):
    """Games, held-out squared error for each power, Jacobian sum and transformed mean square."""
    margin = np.array([float(g["home_score"]) - float(g["away_score"]) for g in games])
    size = np.log1p(np.abs(margin))
    y = np.sign(margin)[:, None] * np.expm1(size[:, None] * POWERS) / POWERS

    # Opponents outside FBS with fewer than three games share one rating
    played = Counter(g[side] for g in games for side in ("home_id", "away_id"))
    slots = {}
    x = np.zeros((len(games), 2 * len(games) + 1))
    for row, g in zip(x, games):
        for side, sign in (("home_id", 1), ("away_id", -1)):
            team = g[side] if g[side] in BY_ID or played[g[side]] >= 3 else "other"
            row[slots.setdefault(team, len(slots))] += sign
        row[-1] = 1 - int(g["neutral_site"])
    x = np.c_[x[:, :len(slots)], x[:, -1]]

    predicted = np.zeros_like(y)
    fold = rng.integers(0, FOLDS, len(games))
    for k in range(FOLDS):
        test = fold == k
        train = x[~test]
        predicted[test] = x[test] @ np.linalg.solve(
            train.T @ train + PENALTY * np.eye(x.shape[1]), train.T @ y[~test])
    return len(games), ((y - predicted) ** 2).sum(0), size.sum(), (y ** 2).sum(0)


def season_weights(width):
    return np.exp(-.5 * ((seasons[:, None] - seasons) / width) ** 2)


def left_out_score(width):
    """Total log-likelihood of each season at the power chosen without it."""
    w = season_weights(width)
    np.fill_diagonal(w, 0)
    return likelihood[rows, (w @ likelihood).argmax(1)].sum()


by_season = {}
for game in read_csv(RAW / "game_history.csv"):
    if game["home_id"] in BY_ID or game["away_id"] in BY_ID:
        by_season.setdefault(int(game["season"]), []).append(game)
seasons = np.array(sorted(by_season))
rows = np.arange(len(seasons))
generator = np.random.default_rng(1)
count, error, jacobian, square = map(
    np.array, zip(*(season_errors(by_season[s], generator) for s in seasons)))

# Each season has its own error variance, so only the shape of the function is shared between seasons
likelihood = -count[:, None] / 2 * np.log(error / count[:, None]) + (POWERS - 1) * jacobian[:, None]

scores = [left_out_score(w) for w in WIDTHS]
for width, value in zip(WIDTHS, scores):
    print(f"Width {width:4d} years: {value - max(scores):8.1f}")
width = max(w for w, value in zip(WIDTHS, scores) if value > max(scores) - 2)  # smoothest of the near-ties

weights = season_weights(width)
smooth = weights @ likelihood
best = smooth.argmax(1)
# Refine between grid points with a parabola through the top three
inner = np.clip(best, 1, len(POWERS) - 2)
a, b, c = (smooth[rows, inner + d] for d in (-1, 0, 1))
power = POWERS[inner] + (POWERS[1] - POWERS[0]) * np.clip((a - c) / (2 * (a - 2 * b + c)), -1, 1)
typical = np.sqrt((weights @ square)[rows, best] / (weights @ count))
first = np.argmax(weights @ count >= MIN_GAMES)
power[:first], typical[:first] = power[first], typical[first]
print(f"Using width {width}; seasons before {seasons[first]} copy its value")
write_csv(DATA / "margin_curve.csv", ["season", "power", "typical_size"],
          [[s, f"{p:.6f}", f"{t:.6f}"] for s, p, t in zip(seasons, power, typical)])
