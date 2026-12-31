"""Write the figures behind each school's score for the site's details box -> js/details.js

Called by score.py.
"""
import json
from collections import defaultdict

import numpy as np

from common import BY_ID, RAW, ROOT, SCHOOLS, TEAMS, find_school, read_csv
from measures import AUDIENCE, in_points, scale

# Part of the score: (label in the table, title of its pop-up, how it's calculated)
PARTS = {
    "football_value": ("Football value", "Football program value",
        "The Athletic's 2026 estimate of what the football program is worth. It covers 68 schools. The rest "
        "count as its lowest value, shown with a ≤. CNBC values athletic departments by a different method, "
        "so the two dollar figures can't be compared."),
    "department_value": ("Athletics value", "Athletic department value",
        "CNBC's 2025 estimate of what the whole athletic department is worth. It covers 75 schools. The rest "
        "count as its lowest value, shown with a ≤. The Athletic values football by a different method, so "
        "this can come out lower than football alone."),
    "polls": ("Top 25 finishes", "Final top 25 finishes",
        "Seasons finished in TipTop25's top 25, 1901–2025. For the score, a finish earns 1 ÷ (rank + 2), so a "
        "title is worth a third more than #2 and nine times as much as #25. Tied teams split the points for the "
        "places they cover. A season's points halve in value every 25 years."),
    "fans": ("Estimated fans", "Estimated number of fans",
        "A model, not a survey. It takes each county's population and local interest in college football "
        "(from Google Trends), then splits those fans between teams by strength, distance and home state."),
    "attendance": ("Avg. attendance", "Average home attendance",
        "Average crowd at regular-season home games since 2002, leaving out 2020 and neutral sites. A "
        "season's weight halves every 10 years. Source: ESPN."),
    "tv": ("On major TV", "Television draw",
        "The figure is the share of regular-season games since 2016 on ABC, CBS, NBC, Fox or ESPN. The score "
        "uses an assumed audience for every network and splits the credit with the opponent. A season's "
        "weight halves every 5 years."),
    "sagarin": ("Sagarin rating", "Sagarin rating",
        "Average of Jeff Sagarin's computer ratings, 1998–2025, which measure how strong a team was each "
        "season. A season's weight halves every 10 years."),
    "score_rating": ("Game rating", "Rating from game scores",
        "Roughly how many points better or worse than an average FBS team, on a neutral field. It's our own "
        "rating from the score of every game on record back to 1869, adjusted for opponent and home field, with "
        "blowouts counting a little less. A season's weight halves every 25 years. "
        "Source: CollegeFootballData."),
    "draft": ("NFL draft picks", "NFL draft picks",
        "Players drafted since 1970, including supplemental drafts. For the score, early picks are worth more, and a draft's weight halves "
        "every 25 years. Source: Pro Football Reference."),
    "awards": ("All-Americans", "All-Americans and Heismans",
        "The figure is consensus All-Americans, 1889–2025. For the score, each earns a point and a Heisman Trophy "
        "earns 3 more. A season's points halve in value every 25 years. Sources: Sports Reference, NCAA, Wikipedia."),
    "academics": ("Academic rank", "Academic ranking",
        "A blend of up to five rankings, on the scale of US News national ranks: half US News national, half "
        "the average of four global rankings. US News counts for more when a school is on fewer than three "
        "global lists."),
    "research": ("Research spending", "Research spending",
        "Average yearly research and development spending, 2010–2025. A year's weight halves every 10 years. "
        "A dash means the National Science Foundation doesn't list the school, so it gets the lowest score."),
}


def money(dollars):
    return f"${dollars / 1e9:.2f}B" if dollars >= 999.5e6 else f"${dollars / 1e6:.0f}M"


def count(teams):
    totals = np.zeros(len(SCHOOLS), int)
    for i in teams:
        if i is not None:
            totals[i] += 1
    return totals


def figures(measures, estimated, fans):
    """The readable figure for every part, as one list of strings per part."""
    value = lambda part: [("≤" if guess else "") + money(v ** 2 * 1e6)
                          for v, guess in zip(measures[part], estimated[part + "_estimated"])]
    games = [g for g in read_csv(RAW / "games.csv") if g["season_type"] == "regular" and int(g["season"]) >= 2016]
    major = [g for g in games if any(AUDIENCE.get(n, 0) >= 2 for n in g["networks"].split("|"))]
    played, shown = (count(BY_ID.get(g[side]) for g in some for side in ("home_id", "away_id")) for some in (games, major))
    funded = {r["school"] for r in read_csv(RAW / "research_spending.csv")}
    return {
        "football_value": value("football_value"),
        "department_value": value("department_value"),
        "polls": [str(n) for n in count(find_school(r["team"]) for r in read_csv(RAW / "polls.csv"))],
        "fans": [f"{fans[s] / 1e6:.1f}M" if fans[s] >= 999_500 else f"{fans[s] / 1e3:.0f}K" for s in SCHOOLS],
        "attendance": [f"{v:,.0f}" for v in measures["attendance"]],
        "tv": [f"{100 * a / b:.0f}%" for a, b in zip(shown, played)],
        "sagarin": [f"{v:.1f}" for v in measures["sagarin"]],
        "score_rating": [in_points(v) for v in measures["score_rating"]],
        "draft": [str(n) for n in count(
            find_school(r["college"]) for r in read_csv(RAW / "draft_picks.csv"))],
        "awards": [str(n) for n in count(find_school(r["school"]) for r in read_csv(RAW / "all_americans.csv"))],
        "academics": [f"#{np.exp(-v):.0f}" for v in measures["academics"]],
        "research": [money(np.exp(v) * 1e3) if s in funded else "–" for s, v in zip(SCHOOLS, measures["research"])],
    }


def academic_notes(prefix=""):
    """The rankings behind each school's blended academic rank, or how it was set without them."""
    lists = {"usnwr_nu": "US News national", "qs_w": "QS", "thes_w": "Times Higher Education", "arwu_w": "ARWU",
             "usnwr_w": "US News Global"}
    funded = {r["school"] for r in read_csv(RAW / f"{prefix}research_spending.csv")}
    notes = {}
    for r in read_csv(RAW / f"{prefix}academic_rankings.csv"):
        # A half means the middle of a band such as 301-400
        found = [f"{name} {'about ' if float(r[k]) % 1 else ''}#{np.ceil(float(r[k])):.0f}"
                 for k, name in lists.items() if r[k]]
        if r["school"] in ("Army", "Navy", "Air Force"):
            note = "Set to #50 by judgment: US News ranks the service academies with liberal arts colleges."
        elif found:
            note = ", ".join(found) + "."
        elif r["forbes"] or r["the_wsj"] or r["wamo_nu"]:
            note = "On none of the five, so estimated from Forbes, Wall Street Journal or Washington Monthly."
        elif r["school"] in funded:
            note = "On none of the five, so estimated from research spending."
        else:
            note = "On none of the five and no research figures, so it gets the lowest score."
        notes[r["school"]] = note
    return notes


def award_notes(find):
    """The years each school's players won the Heisman Trophy, by the school's index."""
    years = defaultdict(list)
    for r in read_csv(RAW / "heisman.csv"):
        years[find(r["school"])].append(r["year"])
    return {i: f"{len(y)} Heisman {'winner' if len(y) == 1 else 'winners'} ({', '.join(y)})." for i, y in years.items()}


# Named in the table because the two values come from different methods
SOURCES = {"football_value": "The Athletic", "department_value": "CNBC"}
GROUPS = {"Football": ("polls", "sagarin", "score_rating", "draft", "awards"), "Money": ("football_value", "department_value"),
          "Fans": ("fans", "attendance", "tv"), "Academics": ("academics", "research")}


def write_details(measures, estimated, fans, weights, worth, base):
    """worth: score points a 100 in each part adds. base: points the lowest school has, where the score's 0 is set."""
    shown = figures(measures, estimated, fans)
    points = {k: scale(measures[k]) for k in weights}
    rank = {k: [1 + int((v > x + 1e-9).sum()) for x in v] for k, v in points.items()}
    parts = [{"label": PARTS[k][0], **({"source": SOURCES[k]} if k in SOURCES else {}), "title": PARTS[k][1], "about": PARTS[k][2], "weight": 100 * w / sum(weights.values()),
              "group": next(g for g, ks in GROUPS.items() if k in ks), "worth": round(float(worth[k]), 4)}
             for k, w in weights.items()]
    notes, heismans = academic_notes(), award_notes(find_school)
    note = lambda k, i: {"academics": notes[SCHOOLS[i]], "awards": heismans.get(i)}.get(k)
    text = lambda x: json.dumps(x, ensure_ascii=False)
    lines = "".join(
        f'  "{t["id"]}": {text([[shown[k][i], round(float(points[k][i]), 1), rank[k][i]]
                                    + ([note(k, i)] if note(k, i) else []) for k in weights])},'
        f' // {t["school"]}\n' for i, t in enumerate(TEAMS))
    (ROOT / "js" / "details.js").write_text(
        "// Generated by scripts/importance/score.py. Do not edit by hand.\n"
        "// The parts of the importance score, and each team's [figure, 0-100 value, rank, optional note] for every part\n"
        f"const PARTS = {json.dumps(parts, ensure_ascii=False, indent=2)};\n"
        "// A 100 in a part is worth that many points. A score is all the points minus BASE, which the lowest FBS team has.\n"
        f"const BASE = {base:.4f};\nconst DETAILS = {{\n{lines}}};\n",
        "utf8", newline="\n")
