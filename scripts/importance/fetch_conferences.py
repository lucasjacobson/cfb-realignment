"""Download every season's conference lineups -> data/raw/conferences.csv, data/raw/former_teams.csv

Starts in 1978, when Division I-A (now FBS) began. former_teams.csv describes the schools that have
since left FBS. Needs an API key, see cfbd_client in common.py. Uses one API call per season.
"""
from concurrent.futures import ThreadPoolExecutor

import cfbd

from common import BY_ID, LATEST, RAW, cfbd_client, write_csv

with cfbd_client() as client:
    api = cfbd.TeamsApi(client)
    seasons = range(1978, LATEST + 1)
    with ThreadPoolExecutor(4) as pool:
        lineups = list(pool.map(lambda year: api.get_fbs_teams(year=year), seasons))

rows = [[year, t.conference, t.id, t.school] for year, teams in zip(seasons, lineups) for t in teams]
write_csv(RAW / "conferences.csv", ["season", "conference", "team_id", "team"], sorted(rows, key=lambda r: (r[0], r[1], r[3])))

former = {t.id: t for teams in lineups for t in teams if str(t.id) not in BY_ID}
place = lambda t, name: getattr(t.location, name, None) if t.location else None
write_csv(
    RAW / "former_teams.csv", ["team_id", "team", "mascot", "abbreviation", "lat", "lon"],
    [[t.id, t.school, t.mascot, t.abbreviation, place(t, "latitude"), place(t, "longitude")]
     for t in sorted(former.values(), key=lambda t: t.school)])
