"""Download every game score since 1869 from CollegeFootballData -> data/raw/game_history.csv

Needs a free API key from https://collegefootballdata.com/key, in the CFBD_API_KEY environment
variable or in a file named .cfbd_key in the repo folder (ignored by git) or your home folder. Uses one API call per season.
"""
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cfbd

from common import LATEST, RAW, ROOT, write_csv

key = os.environ.get("CFBD_API_KEY", "")
for folder in (ROOT, Path.home()):
    if not key and (folder / ".cfbd_key").exists():
        key = (folder / ".cfbd_key").read_text("utf-8-sig").strip()
if not key:
    raise SystemExit(__doc__)

with cfbd.ApiClient(cfbd.Configuration(access_token=key)) as client:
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
