"""Import NFL draft picks since 1970 from Pro Football Reference -> data/raw/draft_picks.csv

Usage: python import_draft.py nfl_afl_draft_complete_1936_2026.csv

The file combines the site's yearly draft pages (pro-football-reference.com/years/2026/draft.htm).
data/draft_exceptions.csv lists the picks where another college is used, and why.

Supplemental drafts number their picks from 1, so those picks are placed in the middle of the same round of that
year's regular draft. The 1984 one, for players signed by the USFL and CFL, keeps its own numbers, 1 to 84.
"""
import csv
import statistics
import sys
from collections import defaultdict

from common import DATA, RAW, read_csv, write_csv

key = lambda r: (r["year"], r["pick"], r["player"])
exceptions = {key(r): r for r in read_csv(DATA / "draft_exceptions.csv")}
with open(sys.argv[1], encoding="utf-8-sig") as file:
    rows = [r for r in csv.DictReader(file) if int(r["year"]) >= 1970]

rounds = defaultdict(list)
for r in rows:
    if r["draft_type"] == "regular":
        rounds[r["year"], r["round"]].append(int(r["pick"]))
for year in sorted({y for y, _ in rounds}):
    numbers = sorted(n for (y, _), picks in rounds.items() if y == year for n in picks)
    if numbers != list(range(1, len(numbers) + 1)):
        print(year, "has missing or repeated picks")

supplemental = {(r["year"], r["player"], r["college"]) for r in rows if r["draft_type"] == "supplemental"}
picks = []
for r in rows:
    pick, college, extra = int(r["pick"]), r["college"], ""
    if exception := exceptions.pop(key(r), None):
        if college == exception["pfr_college"]:
            college = exception["college"]
        else:
            print("Exception no longer matches:", *key(r), college)
    if r["draft_type"] == "supplemental":
        extra = "yes"
        if r["year"] != "1984":
            pick = round(statistics.median(rounds[r["year"], r["round"]]))
    elif (r["year"], r["player"], r["college"]) in supplemental:
        print("Skipped a voided pick:", *key(r))  # drafted again in that year's supplemental draft
        continue
    picks.append([int(r["year"]), pick, r["player"].removesuffix(" HOF"), college, extra])
if exceptions:
    print("Exceptions not found:", list(exceptions))
write_csv(RAW / "draft_picks.csv", ["year", "pick", "player", "college", "supplemental"], sorted(picks))
