"""Combine every measure into a 0-100 importance score -> data/importance.csv

Usage: python score.py          write the scores
       python score.py --test   also show how far teams move under other weights and time spans
"""
import sys

import numpy as np

from common import DATA, SCHOOLS, TEAMS, read_csv, write_csv
from measures import all_measures, scale

WEIGHTS = {
    "football_value": 15, "department_value": 10, "polls": 15, "fans": 10, "attendance": 10, "tv": 5,
    "sagarin": 10, "score_rating": 5, "draft": 10, "academics": 5, "research": 5,
}
CONFERENCES = {
    "8": "SEC", "5": "Big Ten", "4": "Big 12", "1": "ACC", "9": "Pac-12", "151": "American",
    "17": "Mountain West", "37": "Sun Belt", "15": "MAC", "12": "Conference USA", None: "Independent",
}
POWER = np.array([CONFERENCES[t["conference"]] in ("SEC", "Big Ten", "Big 12", "ACC") or t["school"] == "Notre Dame"
                  for t in TEAMS])


def combine(measures, weights=WEIGHTS):
    """Weighted sum of the parts, each divided by its spread among power conference schools.

    Without that, a part where those schools barely differ would count for less than its weight says.
    """
    return scale(sum(w * measures[k] / measures[k][POWER].std() for k, w in weights.items()))


def ranks(score):
    return (-score).argsort().argsort() + 1


def load(*half_lives):
    measures, estimated = all_measures(*half_lives)
    measures["fans"] = np.sqrt([fan_counts[s] for s in SCHOOLS])
    return measures, estimated


fan_counts = {r["school"]: float(r["estimated_fans"]) for r in read_csv(DATA / "fans.csv")}

if __name__ == "__main__":
    measures, estimated = load()
    score = combine(measures)
    rank = ranks(score)
    rows = [
        [rank[i], SCHOOLS[i], CONFERENCES[TEAMS[i]["conference"]], f"{score[i]:.6f}",
         *(f"{scale(measures[k])[i]:.6f}" for k in WEIGHTS), *(int(v[i]) for v in estimated.values())]
        for i in np.argsort(-score)
    ]
    write_csv(DATA / "importance.csv", ["rank", "school", "conference", "score", *WEIGHTS, *estimated], rows)
    if "--test" in sys.argv:
        without = lambda *names: combine(measures, {k: 0 if k in names else w for k, w in WEIGHTS.items()})
        for name, other in {
            "Equal weights": combine(measures, dict.fromkeys(WEIGHTS, 1)),
            "No valuations": without("football_value", "department_value"),
            "No academics": without("academics", "research"),
            "No fan estimate": without("fans"),
            "Faster fade": combine(load(10, 5)[0]),
            "Slower fade": combine(load(50, 20)[0]),
        }.items():
            moved = abs(ranks(other) - rank)
            kept = (rank[ranks(other) <= 25] <= 25).sum()
            print(f"{name}: average move {moved.mean():.1f}, largest {moved.max()} "
                  f"({SCHOOLS[moved.argmax()]}), {kept} of the top 25 stay")
