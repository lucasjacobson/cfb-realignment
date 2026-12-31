"""Extract every rating from saved Sagarin pages -> data/raw/sagarin_components.csv, data/raw/sagarin_home_edges.csv

Usage: python import_sagarin_pages.py <folder with 1997.htm, 1998.htm, ...>

The importance score doesn't use these. They are for sagarin_rebuild.py, which works out how his ratings are made.
"""
import html
import re
import sys
from pathlib import Path

from common import DATA, RAW, TEAMS, find_school, plain, read_csv, write_csv

if len(sys.argv) != 2:
    sys.exit(__doc__)

# Teams changing divisions have labels such as A* and II
ROW = re.compile(r"^\s*(\d+)\s+(\S.*?)\s+([Aa]{1,3}\*?|II|\*\*|[Aa]{0,2} ?\?{1,2})\s*=\s*(-?[\d.]+)\s+(\d+)\s+(\d+)\s+(-?[\d.]+)\(\s*\d+\)(.*)$")
COMPONENTS = ["elo", "predictor", "golden_mean", "recent", "strong_recent", "dimin_curve"]


def layout(season):
    """The component columns on a season's page, in order. His ELO rating has had four names."""
    if season < 2001:
        return []
    if season < 2013:
        return ["elo", "predictor"]
    if season == 2013:
        return ["dimin_curve", "predictor", "elo"]
    if season == 2014:
        return ["golden_mean", "predictor", "elo"]
    return ["predictor", "golden_mean", "recent"] + ["strong_recent"] * (season >= 2024)


# Names that differ from ours and from CollegeFootballData's
NAMES = {
    "No. Carolina St.": "NC State", "NE Louisiana": "UL Monroe", "ULM": "UL Monroe", "LouisianaMonroe(ULM)": "UL Monroe",
    "SW Louisiana": "Louisiana", "NW Louisiana": "Northwestern State", "Cal Poly SLO": "Cal Poly", "Cal Poly-SLO": "Cal Poly",
    "Southern U.": "Southern", "Southern University": "Southern", "SW Texas St.": "Texas State",
    "So. Carolina St.": "South Carolina State", "So. Carolina State": "South Carolina State", "SC State": "South Carolina State",
    "SW Missouri St.": "Missouri State", "SMS(SW Missouri St.)": "Missouri State", "No. Carolina A&T": "North Carolina A&T",
    "N.C. A&T": "North Carolina A&T", "NC A&T": "North Carolina A&T", "NC Central": "North Carolina Central",
    "Monmouth-NJ": "Monmouth", "Tenn.-Martin": "UT Martin", "Central Conn. St.": "Central Connecticut",
    "Central Conn. State": "Central Connecticut", "St. Francis-Pa.": "Saint Francis", "Saint Francis-Pa.": "Saint Francis",
    "Ohio U.": "Ohio", "Ohio University": "Ohio", "Elon College": "Elon", "UCF(Central Florida)": "UCF",
    "Central Florida(UCF)": "UCF", "Fla. International": "Florida International", "Southern California": "USC",
    "Presbyterian College": "Presbyterian", "Houston Baptist": "Houston Christian", "Army West Point": "Army",
    "Dixie State": "Utah Tech", "Stonehill College": "Stonehill",
}
ids = {}
for g in read_csv(RAW / "game_history.csv"):
    if int(g["season"]) >= 1997:
        for side in ("home", "away"):
            ids.setdefault(plain(g[side]), g[side + "_id"])
for s in read_csv(DATA / "fcs_schools.csv"):
    for name in filter(None, (s["school"], *s["other_names"].split(";"))):
        ids[plain(name)] = s["espn_id"]


def team_id(name):
    name = NAMES.get(name, name)
    i = find_school(name)
    return TEAMS[i]["id"] if i is not None else ids.get(plain(name)) or ids.get(plain(re.sub(r"\bSt\.?$", "State", name)), "")


rows, edges, unmatched = [], [], set()
for page in sorted(Path(sys.argv[1]).glob("[12]*.htm")):
    season, columns, edge, seen = int(page.stem), layout(int(page.stem)), None, set()
    text = html.unescape(re.sub(r"<[^>]+>", "", page.read_text("cp1252", "replace"))).replace("\xa0", " ")
    for line in text.split("\n"):
        if "HOME ADVANTAGE=" in line and edge is None:
            # One for each rating from 2011 on, before that one for all
            edge = re.findall(r"\[\s*(-?[\d.]+)\]", line) or re.findall(r"=\s*([\d.]+)", line)[:1]
        m = ROW.match(line)
        # The page repeats teams, in top 10 blocks and by conference
        if not m or m[2] in seen or m[2].startswith("*"):  # ***UNRATED*** is a placeholder
            continue
        seen.add(m[2])
        name = m[2].replace("&M;", "&M").replace("&T;", "&T").strip()
        found = re.findall(r"\|\s*(-?\d*\.\d+)\s+\d+", m[8])
        values = dict(zip(columns, found)) if len(found) == len(columns) else {}
        if not team_id(name):
            unmatched.add(name)
        rows.append([season, name, team_id(name), m[3], m[4], m[5], m[6], m[7], *(values.get(c, "") for c in COMPONENTS)])
    each = dict(zip(columns, edge[1:])) if len(edge) > 1 else {c: edge[0] for c in columns}
    edges.append([season, edge[0], *(each.get(c, "") for c in COMPONENTS)])

write_csv(RAW / "sagarin_components.csv", ["season", "team", "espn_id", "division", "rating", "wins", "losses", "schedule", *COMPONENTS], rows)
write_csv(RAW / "sagarin_home_edges.csv", ["season", "rating", *COMPONENTS], edges)
print(len(rows), "team seasons. Not in our game data:", ", ".join(sorted(unmatched)) or "none")
