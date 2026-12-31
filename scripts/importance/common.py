"""Shared paths, CSV helpers and school-name matching."""
import csv
import html
import json
import os
import re
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
RAW = DATA / "raw"
LATEST = 2026  # ages are measured from this season

TEAMS = [
    json.loads(row)
    for row in re.findall(r'^  (\{.*"school".*\}),$', (ROOT / "js" / "teams.js").read_text("utf8"), re.M)
]
SCHOOLS = [t["school"] for t in TEAMS]
INDEX = {s: i for i, s in enumerate(SCHOOLS)}
BY_ID = {t["id"]: i for i, t in enumerate(TEAMS)}


def read_csv(path):
    if not path.exists():
        raise SystemExit(f"Missing {path.relative_to(ROOT)}. See data/README.md for how to get it.")
    with open(path, encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def write_csv(path, header, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(rows)
    print(f"Wrote {path.relative_to(ROOT)}")


# Former FBS schools that dropped football: ESPN's id for their other sports, which has their logo
_LOGOS = {"Cal State Fullerton": "2239", "Long Beach State": "299", "Pacific": "279", "Texas-Arlington": "250",
          "Wichita State": "2724"}


def other_teams():
    """Every FCS school, and the former FBS schools that are in neither division now."""
    campus = {r["school"]: [round(float(r[k]), 4) for k in ("lat", "lon")]
              for r in read_csv(RAW / "fcs_campus_locations.csv")}
    return [{"id": r["espn_id"], "logo": _LOGOS.get(r["school"], r["espn_id"]), "school": r["school"],
             "mascot": r["mascot"], "abbr": r["abbreviation"], "status": r["conference"] if r["conference"] in ("Division II", "No football") else "FCS",
             "campus": campus[r["school"]]} for r in read_csv(DATA / "fcs_schools.csv")]


def cfbd_client():
    """Connect to CollegeFootballData.

    Needs a free API key from https://collegefootballdata.com/key, in the CFBD_API_KEY environment variable
    or in a file named .cfbd_key in the repo folder (ignored by git) or your home folder.
    """
    import cfbd

    key = os.environ.get("CFBD_API_KEY", "")
    for folder in (ROOT, Path.home()):
        if not key and (folder / ".cfbd_key").exists():
            key = (folder / ".cfbd_key").read_text("utf-8-sig").strip()
    if not key:
        raise SystemExit(cfbd_client.__doc__)
    return cfbd.ApiClient(cfbd.Configuration(access_token=key))


def fetch(url, data=None, tries=4):
    """GET (or POST) a URL as text, retrying and honouring rate limits. None on 404."""
    for attempt in range(tries):
        try:
            request = urllib.request.Request(url, data=data, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(request, timeout=60) as r:
                return r.read().decode("utf8")
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            wait = float(e.headers.get("Retry-After") or attempt + 1)
        except OSError:
            wait = attempt + 1
        if attempt < tries - 1:
            time.sleep(wait + 1)
    raise SystemExit(f"Could not fetch {url}")


def wikipedia(titles, **params):
    """Query the Wikipedia API. Returns {requested title: page}, following redirects."""
    titles, result = sorted(set(titles)), {}
    for i in range(0, len(titles), 46):
        batch = titles[i:i + 46]
        query = {"action": "query", "format": "json", "redirects": 1, "titles": "|".join(batch), **params}
        reply = json.loads(fetch("https://en.wikipedia.org/w/api.php", urllib.parse.urlencode(query).encode()))["query"]
        alias = {x["from"]: x["to"] for k in ("normalized", "redirects") for x in reply.get(k, [])}
        pages = {p["title"]: p for p in reply["pages"].values()}
        for title in batch:
            final = title
            for _ in range(3):
                final = alias.get(final, final)
            result[title] = pages.get(final, {})
    return result


def plain(name):
    name = re.sub(r"(?<=\S )St\.", "State", html.unescape(name))  # but not "St. Thomas"
    name = name.replace("–", " ").replace("-", " ").replace("ʻ", "")
    name = unicodedata.normalize("NFD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9& ]", "", name)).strip()


# Names used by other sources, including former names. Run aliases.py after a change to update the site's search.
ALIASES = {
    "Louisiana State": "LSU", "Southern Cal": "USC", "Southern Methodist": "SMU", "Texas Christian": "TCU",
    "Brigham Young": "BYU", "Mississippi": "Ole Miss", "Miami (Florida)": "Miami",
    "Miami (Ohio)": "Miami (OH)", "Central Florida": "UCF",
    "North Carolina State": "NC State", "Texas El Paso": "UTEP", "Hawaii": "Hawai'i",
    "Appalachian State": "App State", "Louisiana Lafayette": "Louisiana", "Southwestern Louisiana": "Louisiana",
    "Southern Mississippi": "Southern Miss", "Connecticut": "UConn", "Memphis State": "Memphis",
    "North Texas State": "North Texas", "Northeast Louisiana": "UL Monroe", "Louisiana Monroe": "UL Monroe",
    "Nevada Las Vegas": "UNLV", "Troy State": "Troy", "Sam Houston State": "Sam Houston",
    "Middle Tennessee State": "Middle Tennessee", "Southwest Texas State": "Texas State",
    "Boston Col.": "Boston College", "Pitt": "Pittsburgh", "Miami (FL)": "Miami", "La Monroe": "UL Monroe",
    "Middle Tenn. State": "Middle Tennessee", "Ala Birmingham": "UAB", "Texas San Antonio": "UTSA",
    "FIU": "Florida International", "Southwest Missouri State": "Missouri State",
}
_NAMES = {plain(s): i for s, i in INDEX.items()} | {plain(k): INDEX[v] for k, v in ALIASES.items()}


def find_school(name):
    """Index of a school from its name alone, or None if it isn't in FBS."""
    return _NAMES.get(plain(name))
