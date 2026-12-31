"""Download monthly Wikipedia page views for each football program -> data/raw/pageviews.csv

The service allows roughly 25 requests a minute, so a full run takes 5-10 minutes. It saves as it
goes: rerun it to pick up where it stopped, or delete the CSV to start again.
"""
import json
import time
import urllib.parse
from collections import Counter

from common import DATA, LATEST, RAW, fetch, read_csv, write_csv

OUT = RAW / "pageviews.csv"
URL = ("https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/"
       "{}/monthly/2016010100/{}113000")

rows = [[r["school"], r["year"], r["views"]] for r in read_csv(OUT)] if OUT.exists() else []
done = {r[0] for r in rows}
for s in read_csv(DATA / "schools.csv"):
    if s["school"] in done:
        continue
    article = urllib.parse.quote(s["wikipedia_football_article"].replace(" ", "_"), safe="")
    reply = fetch(URL.format(article, LATEST), tries=8)
    years = Counter()
    for month in json.loads(reply)["items"] if reply else []:
        years[month["timestamp"][:4]] += month["views"]
    rows += [[s["school"], y, v] for y, v in sorted(years.items())]
    write_csv(OUT, ["school", "year", "views"], rows)
    time.sleep(2.3)
