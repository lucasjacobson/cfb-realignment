"""Download every game score since 1869 from CollegeFootballData -> data/raw/game_history.csv

Needs an API key, see cfbd_client in common.py. Uses one API call per season.
"""
from concurrent.futures import ThreadPoolExecutor

import cfbd

from common import LATEST, RAW, cfbd_client, write_csv

with cfbd_client() as client:
    api = cfbd.GamesApi(client)
    with ThreadPoolExecutor(4) as pool:
        seasons = list(pool.map(lambda y: api.get_games(year=y), range(1869, LATEST + 1)))

rows = [
    [g.id, g.season, getattr(g.season_type, "value", g.season_type), g.week, int(bool(g.neutral_site)),
     g.home_id, g.away_id, g.home_team, g.away_team, g.home_points, g.away_points]
    for games in seasons for g in games
    if g.home_points is not None and g.away_points is not None
]
write_csv(
    RAW / "game_history.csv",
    ["game_id", "season", "season_type", "week", "neutral_site", "home_id", "away_id", "home", "away",
     "home_score", "away_score"],
    rows,
)
