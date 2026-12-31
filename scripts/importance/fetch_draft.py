"""Download every NFL draft pick since 1970 from Wikipedia -> data/raw/draft_picks.csv"""
import html
import re
from concurrent.futures import ThreadPoolExecutor

from common import LATEST, RAW, fetch, write_csv


def draft(year):
    page = fetch(f"https://en.wikipedia.org/wiki/{year}_NFL_draft")
    table = next(t for t in re.findall(r"(?s)<table[^>]*wikitable[^>]*>.*?</table>", page) if t.count("<tr") >= 100)
    rows = []
    for row in re.findall(r"(?s)<tr.*?</tr>", table):
        cells = [re.sub(r"(?s)<sup.*?</sup>|<[^>]+>|\D", "", c) for c in re.findall(r"(?s)<th[^>]*>(.*?)</th>", row)]
        numbers = [int(c) for c in cells if c]
        team = (re.search(r'title="\d{4} ([^"]*?) football team"', row)
                or re.search(r'title="([^"]*?) football"', row))
        if len(numbers) >= 2:  # round, overall pick
            rows.append([year, numbers[1], html.unescape(team[1]) if team else ""])
    return rows


with ThreadPoolExecutor(4) as pool:
    picks = [r for rows in pool.map(draft, range(1970, LATEST + 1)) for r in rows]
write_csv(RAW / "draft_picks.csv", ["year", "pick", "college_team"], picks)
