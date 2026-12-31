"""Download every game score since 1869 from CollegeFootballData -> data/raw/game_history.csv

Needs an API key, see cfbd_client in common.py. Uses one API call per season.
"""
from concurrent.futures import ThreadPoolExecutor
from datetime import time, timedelta
from zoneinfo import ZoneInfo

import cfbd

from common import LATEST, RAW, cfbd_client, write_csv


def game_date(season, start, home):
    """The day a game was played. The source has plain dates through 2000 and kickoff times in UTC after that."""
    if season <= 2000:
        return start.date()
    eastern = start.astimezone(ZoneInfo("America/New_York"))
    midnight = eastern.time() == time(0)
    if midnight and (home != "Hawai'i" or eastern.weekday() == 5):
        return eastern.date()  # the time is unknown, except for Saturday evening games in Hawaii
    # Just after midnight, the game kicked off the evening before, farther west
    return eastern.date() - timedelta(days=eastern.hour < 4)


with cfbd_client() as client:
    api = cfbd.GamesApi(client)
    with ThreadPoolExecutor(4) as pool:
        seasons = list(pool.map(lambda y: api.get_games(year=y), range(1869, LATEST + 1)))

rows = [
    [g.id, g.season, getattr(g.season_type, "value", g.season_type), g.week, game_date(g.season, g.start_date, g.home_team), int(bool(g.neutral_site)),
     g.home_id, g.away_id, g.home_team, g.away_team, g.home_points, g.away_points]
    for games in seasons for g in games
    if g.home_points is not None and g.away_points is not None
]
write_csv(
    RAW / "game_history.csv",
    ["game_id", "season", "season_type", "week", "date", "neutral_site", "home_id", "away_id", "home", "away",
     "home_score", "away_score"],
    rows,
)
