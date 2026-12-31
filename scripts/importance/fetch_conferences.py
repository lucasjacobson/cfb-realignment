"""Download every season's conference lineups -> data/raw/conferences.csv, data/raw/fcs_seasons.csv

Starts in 1978, when Division I-A (now FBS) began. Needs an API key, see cfbd_client in common.py.
Uses two API calls per season.
"""
from concurrent.futures import ThreadPoolExecutor

import cfbd

from common import LATEST, RAW, cfbd_client, write_csv

with cfbd_client() as client:
    api = cfbd.TeamsApi(client)
    seasons = range(1978, LATEST + 1)
    with ThreadPoolExecutor(4) as pool:
        lineups = list(pool.map(lambda year: api.get_fbs_teams(year=year), seasons))
    with ThreadPoolExecutor(4) as pool:
        everyone = list(pool.map(lambda year: api.get_teams(year=year), seasons))

rows = [[year, t.conference, t.id, t.school] for year, teams in zip(seasons, lineups) for t in teams]
write_csv(RAW / "conferences.csv", ["season", "conference", "team_id", "team"], sorted(rows, key=lambda r: (r[0], r[1], r[3])))
write_csv(RAW / "fcs_seasons.csv", ["season", "team_id", "team"],
          sorted(([year, t.id, t.school] for year, teams in zip(seasons, everyone) for t in teams if t.classification == "fcs"),
                 key=lambda r: (r[0], r[2])))
