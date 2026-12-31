"""Download every FBS game since 2002 from ESPN -> data/raw/games.csv

Usage: python fetch_games.py         FBS games
       python fetch_games.py --fcs   games between FCS teams -> data/raw/fcs_games.csv
"""
import json
import sys
from concurrent.futures import ThreadPoolExecutor

from common import LATEST, RAW, fetch, read_csv, write_csv

FCS = "--fcs" in sys.argv
GROUP = 81 if FCS else 80

URL = ("https://site.api.espn.com/apis/site/v2/sports/football/college-football/scoreboard"
       f"?groups={GROUP}"
       "&limit=400&dates={}&seasontype={}&week={}")


def week(args):
    season, kind, number = args
    rows = []
    for event in json.loads(fetch(URL.format(*args)))["events"]:
        if not event.get("competitions"):
            continue
        game = event["competitions"][0]
        if not game["status"]["type"].get("completed"):
            continue
        home, away = sorted(game["competitors"], key=lambda t: t["homeAway"] != "home")
        networks = "|".join(n for b in game.get("broadcasts", []) for n in b["names"])
        rows.append([
            event["id"], season, "regular" if kind == 2 else "postseason", number,
            int(game.get("neutralSite", False)), game.get("attendance") or 0, networks,
            home["team"]["id"], away["team"]["id"], home["team"].get("location", ""), away["team"].get("location", ""),
            int(home.get("score") or 0), int(away.get("score") or 0),
        ])
    return rows


seasons = range(2002, LATEST + 1)
jobs = [(y, 2, w) for y in seasons for w in range(1, 17)] + [(y, 3, 1) for y in seasons]
with ThreadPoolExecutor(8) as pool:
    games = {row[0]: row for rows in pool.map(week, jobs) for row in rows}
if FCS:  # games against FBS teams are already in games.csv
    for g in read_csv(RAW / "games.csv"):
        games.pop(g["game_id"], None)
write_csv(
    RAW / ("fcs_games.csv" if FCS else "games.csv"),
    ["game_id", "season", "season_type", "week", "neutral_site", "attendance", "networks", "home_id", "away_id",
     "home", "away", "home_score", "away_score"],
    sorted(games.values(), key=lambda r: (r[1], r[2] != "regular", r[3], int(r[0]))),
)
