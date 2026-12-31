"""Look up academic rankings and campus locations on Wikipedia.

-> data/raw/academic_rankings.csv, data/raw/campus_locations.csv
With --fcs: the same for FCS schools -> data/raw/fcs_academic_rankings.csv, data/raw/fcs_campus_locations.csv

Article titles come from data/schools.csv and data/fcs_schools.csv. Ranking ranges such as 601-700 are stored as their midpoint.
"""
import re
import sys

from common import DATA, RAW, read_csv, wikipedia, write_csv

LISTS = ["USNWR_NU", "USNWR_W", "ARWU_W", "QS_W", "THES_W", "FORBES", "THE_WSJ", "WAMO_NU"]
NO_COORDINATES = {"Ole Miss": (34.365, -89.538), "West Georgia": (33.573, -85.104)}  # missing from Wikipedia
WRONG = {("Tennessee State", "USNWR_NU")}  # listed as #29, which can't be its national rank
ALTERNATE_KEYS = {"WSJ_NU": "THE_WSJ", "FORBES_NU": "FORBES", "THE_W": "THES_W"}


def infobox(text):
    """The university ranking template, with nested templates kept intact."""
    start = re.search(r"(?i)\{\{\s*Infobox US university ranking", text)
    if not start:
        return ""
    depth, i = 0, start.start()
    while i < len(text):
        pair = text[i:i + 2]
        if pair in ("{{", "}}"):
            depth += 1 if pair == "{{" else -1
            i += 2
            if depth == 0:
                break
        else:
            i += 1
    return re.sub(r"(?is)<ref.*?(</ref>|/>)|<!--.*?-->", "", text[start.start():i])


def rankings(text):
    found = {}
    for key, value in re.findall(r"\|\s*([A-Za-z_]+)\s*=\s*([^\n|]*)", infobox(text)):
        key = ALTERNATE_KEYS.get(key.upper(), key.upper())
        value = re.sub(r"<[^>]+>", "", value).replace(",", "").strip().lstrip("=T# ").strip()
        m = re.match(r"(\d+)(?:\s*[–—-]\s*(\d+))?", value)
        if m and key in LISTS and key not in found:
            found[key] = (int(m[1]) + int(m[2] or m[1])) / 2
    return found


prefix = "fcs_" if "--fcs" in sys.argv else ""
schools = read_csv(DATA / f"{prefix}schools.csv")
titles = [s["wikipedia_article"] for s in schools]
texts = wikipedia(titles, prop="revisions", rvslots="main", rvprop="content")
places = wikipedia(titles, prop="coordinates", colimit="max")

ranks, locations = [], []
for s in schools:
    title = s["wikipedia_article"]
    found = rankings(texts[title]["revisions"][0]["slots"]["main"]["*"])
    ranks.append([s["school"], *(f"{found[k]:g}" if k in found and (s["school"], k) not in WRONG else "" for k in LISTS)])
    c = places[title].get("coordinates")
    locations.append([s["school"], *((c[0]["lat"], c[0]["lon"]) if c else NO_COORDINATES[s["school"]])])
write_csv(RAW / f"{prefix}academic_rankings.csv", ["school", *(k.lower() for k in LISTS)], ranks)
write_csv(RAW / f"{prefix}campus_locations.csv", ["school", "lat", "lon"], locations)
