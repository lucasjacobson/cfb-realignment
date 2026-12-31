"""Import consensus All-Americans and Heisman Trophy winners -> data/raw/all_americans.csv, data/raw/heisman.csv

Usage: python import_awards.py cfb_consensus_all_americans_1889_2025.csv

The All-Americans come from Sports Reference (sports-reference.com/cfb/awards), checked against the NCAA's list of
award winners (s3.amazonaws.com/fs.ncaa.org/Docs/stats/football_records/Awards.pdf). Heisman winners are from Wikipedia.
"""
import csv
import html
import re
import sys

from common import LATEST, RAW, fetch, write_csv

# On the NCAA's list but not in the file
MISSING = [
    (2012, "David Yankey", "Stanford"), (2012, "Eric Reid", "LSU"), (2019, "Micah Parsons", "Penn State"),
    (2019, "Zack Baun", "Wisconsin"), (2020, "Aaron Banks", "Notre Dame"), (2022, "Isaiah Foskey", "Notre Dame"),
    (2023, "Beanie Bishop Jr.", "West Virginia"), (2023, "Kool-Aid McKinstry", "Alabama"),
]
BLANK_SCHOOLS = {("2016", "Budda Baker"): "Washington"}

with open(sys.argv[1], encoding="utf-8-sig") as file:
    players = [(int(r["year"]), r["player"], r["school"] or BLANK_SCHOOLS[r["year"], r["player"]])
               for r in csv.DictReader(file)]
for player in MISSING:
    if player[:2] in {p[:2] for p in players}:
        print("Already in the file:", *player)
    else:
        players.append(player)
write_csv(RAW / "all_americans.csv", ["year", "player", "school"], sorted(players))


def text(cell):
    cell = re.sub(r"<sup.*?</sup>|<style.*?</style>|<[^>]+>", "", cell, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(cell)).strip()


winners = {}
for row in re.findall(r"(?s)<tr.*?</tr>", fetch("https://en.wikipedia.org/wiki/List_of_Heisman_Trophy_winners")):
    cells = [text(c) for c in re.findall(r"(?s)<t[hd]\b[^>]*>(.*?)</t[hd]>", row)]
    if cells and re.fullmatch(r"(19|20)\d\d", cells[0][:4]) and int(cells[0][:4]) not in winners:
        year = int(cells[0][:4])
        if len(cells) > 8:
            # The number after a school counts its winners so far
            winners[year] = re.sub(r"[*†‡^]", "", cells[2]).strip(), re.sub(r" ?\([\d, ]+\)$", "", cells[3])
        elif year - 1 in winners:  # one cell covers both of Archie Griffin's years
            winners[year] = winners[year - 1]
missing = set(range(1935, max(winners) + 1)) - set(winners)
if missing or max(winners) < LATEST - 1:
    print("Heisman years missing:", sorted(missing), "latest:", max(winners))
write_csv(RAW / "heisman.csv", ["year", "player", "school"], [(y, *winners[y]) for y in sorted(winners)])
