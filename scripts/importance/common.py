"""Shared paths, CSV helpers and school-name matching."""
import csv
import html
import json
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
    name = html.unescape(name).replace("–", " ").replace("-", " ").replace("ʻ", "")
    name = unicodedata.normalize("NFD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9& ]", "", name)).strip()


# Names used by other sources, including former names
_ALIASES = {
    "Louisiana State": "LSU", "Southern Cal": "USC", "Southern Methodist": "SMU", "Texas Christian": "TCU",
    "Brigham Young": "BYU", "Mississippi": "Ole Miss", "Miami (Florida)": "Miami", "Miami Florida": "Miami",
    "Miami (Ohio)": "Miami (OH)", "Miami Ohio": "Miami (OH)", "Central Florida": "UCF",
    "North Carolina State": "NC State", "Texas El Paso": "UTEP", "Hawaii": "Hawai'i",
    "Appalachian State": "App State", "Louisiana Lafayette": "Louisiana", "Southwestern Louisiana": "Louisiana",
    "Southern Mississippi": "Southern Miss", "Connecticut": "UConn", "Memphis State": "Memphis",
    "North Texas State": "North Texas", "Northeast Louisiana": "UL Monroe", "Louisiana Monroe": "UL Monroe",
    "Nevada Las Vegas": "UNLV", "Troy State": "Troy", "Sam Houston State": "Sam Houston",
    "Middle Tennessee State": "Middle Tennessee", "Southwest Texas State": "Texas State",
    "FIU": "Florida International", "Southwest Missouri State": "Missouri State",
}
_NAMES = {plain(s): i for s, i in INDEX.items()} | {plain(k): INDEX[v] for k, v in _ALIASES.items()}
_FULL = {plain(f"{t['school']} {t['mascot']}"): i for i, t in enumerate(TEAMS)}
_LONGEST_FIRST = sorted(_NAMES.items(), key=lambda x: -len(x[0]))
# Words that mean a longer name is a different school ("Tennessee State Tigers" is not Tennessee)
_OTHER_SCHOOL = set(
    "state southern tech a&m am central northern western eastern college baptist pine monticello "
    "chattanooga martin ohio union wesleyan arlington commerce kingsville".split()
)


def find_school(name):
    """Index of a school from its name alone, or None if it isn't in FBS."""
    return _NAMES.get(plain(name))


def find_team(name):
    """Index of a school from a name that includes the mascot, or None."""
    p = plain(name)
    if p in _FULL:
        return _FULL[p]
    if "redskins" in p or "redhawks" in p:
        return INDEX["Miami (OH)"]
    for key, i in _LONGEST_FIRST:
        if p == key or (p.startswith(key + " ") and p[len(key) + 1:].split()[0] not in _OTHER_SCHOOL):
            return i
    return None
