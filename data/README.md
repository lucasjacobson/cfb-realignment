# Importance score data

`importance.csv` has a 0–100 importance score for each FBS team, with the 0–100 value of every part. The formula and weights are in `scripts/importance/score.py`.

| Part | Weight | Measured by |
|---|---|---|
| Polls | 15% | TipTop25 season-ending top 25s, 1901–2025. Each finish earns 1 / (rank + 2), split between tied teams |
| Strength | 15% | Sagarin ratings since 1998 (10%) and a rating from every game score on record back to 1869 (5%) |
| NFL draft | 5% | Picks since 1970, early picks worth more |
| Awards | 5% | Consensus All-Americans since 1889, plus 3 points for each Heisman Trophy |
| Football program value | 15% | The Athletic's 2026 estimates |
| Athletic department value | 10% | CNBC's 2025 estimates |
| Fans | 10% | Modeled, see below |
| Attendance | 10% | Average home crowd since 2002, excluding 2020 |
| TV | 5% | Networks a team's games were on since 2016, credit shared with the opponent |
| Academics | 5% | US News national rank blended with four global rankings |
| Research | 5% | Total R&D spending, 2010–2025 |

Each part is divided by its spread (standard deviation) among power conference schools and Notre Dame before weighting. Otherwise a part where those schools barely differ would count for less than its weight says. The columns in `importance.csv` show each part on a 0–100 scale before that step.

Older seasons count less. A season's weight halves every 25 years for polls, the draft, awards and the game-score rating, every 10 for attendance, Sagarin and research, and every 5 for TV.

These half-lives were chosen by judgment, then checked. Against The Athletic's valuations, polls fit best at about 25 years, the draft at about 15 and game scores at about 25, but nearby values do almost as well. For predicting future results alone, 3 to 5 years works best.

The game-score rating gives each team a number so that the difference between two teams, plus home field, matches the scoring margin as closely as possible. Blowouts are shrunk first: a margin m becomes ((1 + m)^p − 1) / p. `fit_margins.py` picks p for each season from the data. It drifts from about 0.7 in the 1910s to about 0.97 now, so modern blowouts count almost in full and early ones count less.

## FCS scores

`fcs_importance.csv` scores the 128 FCS schools of 2026, and six former FBS schools that are in neither division now, with the same formula, weights and scale. The FBS results are held fixed and the FCS schools are measured against them, so they can't change any FBS score. 0 is the lowest FBS school, so most of these scores are negative.

- **Valuations:** neither list covers any FCS school, so they all get the lowest published value, as unlisted FBS schools do at most.
- **TV and game-score rating:** solved with every FBS team's value fixed.
- **Fans:** how many each school would have if it alone joined the FBS teams in the fan model.
- **Sagarin:** missing for Chicago State, West Florida and the six former FBS schools, so estimated from the game-score rating.
- **Attendance and TV:** Pacific, Wichita State, Long Beach State, Cal State Fullerton and UT Arlington have no football team, so their attendance is 0 and they get the lowest TV value of the rest. West Texas (now West Texas A&M, in Division II) gets the lowest of both.
- **Academics:** 54 schools are on none of the lists, so theirs is estimated from research spending, or set to the lowest value without any.

## Conference scores

The site also scores each conference from 0 to 100 on two things, using every pair of its teams. Neither is part of the importance score.

- **Shared history:** 100 × (1 − 0.5^(g / 25)), where g is the average number of games each pair has on record.
- **Compactness:** 100 × 0.5^(d / 750), where d is the average straight-line distance in miles between each pair of campuses.

The 25 games and 750 miles are where each score reaches 50. They were chosen by judgment, to spread out today's conferences. `matchups.py` prepares the data, and the formulas are in `js/app.js`.

## Best team seasons

`season_ratings.py` applies the game-score rating to each season on its own, with no recency weighting, and lists the best team seasons. Ratings are points against that year's average team, so they compare teams with their own era. `season_ratings.py 1989 Houston` breaks one season down by game. It isn't part of the importance score.

## How Sagarin's ratings work

`sagarin_rebuild.py` rebuilds Jeff Sagarin's ratings from game scores. It isn't part of the importance score. Its settings were tuned on odd seasons and tested on the others, where an FBS team is typically off by about 1 point and 2 to 5 places.

- **Overall rating:** each component becomes a win probability against an average team, those are averaged, and the result is turned back into points. The weights have changed almost every year since 2013. The script uses equal ones.
- **ELO:** only wins and losses count, and a win counts as about 0.94 instead of 1.
- **Predictor:** the full margin counts, with mismatches counting a little less.
- **Golden Mean and Recent:** close wins count for more than their margin and blowouts for less. Recent also gives later games more weight.
- **Schedule rating:** through 2008, the average opponent's rating adjusted for home field. From 2009 to 2012, the rating that would win half the games, on a normal curve with a spread of 15 or 16 points.

The overall blend, ELO and schedule rating are well established. The other components are approximations.

## Files

| File | Source | Collected by |
|---|---|---|
| `schools.csv` | Names each source uses for our schools | By hand |
| `raw/games.csv` | ESPN, since 2002, with attendance and TV networks | `fetch_games.py` |
| `raw/game_history.csv` | [CollegeFootballData](https://collegefootballdata.com/), every score it has, back to 1869. Needs a free API key, see the script | `fetch_history.py` |
| `fcs_schools.csv` | FCS schools from CollegeFootballData, and six former FBS schools, with the names each source uses | By hand |
| `raw/fcs_games.csv` | ESPN, since 2002, games between FCS teams | `fetch_games.py --fcs` |
| `raw/fcs_academic_rankings.csv`, `raw/fcs_campus_locations.csv` | Wikipedia | `fetch_schools.py --fcs` |
| `raw/draft_picks.csv` | [Pro Football Reference](https://www.pro-football-reference.com/years/2026/draft.htm), every regular and supplemental draft since 1970, from a compiled file. Supplemental picks are placed in the middle of their round | `import_draft.py` |
| `raw/all_americans.csv`, `raw/heisman.csv` | [Sports Reference](https://www.sports-reference.com/cfb/awards/), from a compiled file completed with the [NCAA's list](https://s3.amazonaws.com/fs.ncaa.org/Docs/stats/football_records/Awards.pdf), and [Wikipedia](https://en.wikipedia.org/wiki/List_of_Heisman_Trophy_winners) for the Heisman | `import_awards.py` |
| `draft_exceptions.csv` | Picks where Pro Football Reference lists a college the player left before being drafted, or the wrong one, and the college used instead. Found by comparing with Wikipedia | By hand |
| `raw/academic_rankings.csv`, `raw/campus_locations.csv` | Wikipedia | `fetch_schools.py` |
| `raw/counties.csv` | [US Census Bureau](https://www2.census.gov/geo/docs/reference/cenpop2020/county/CenPop2020_Mean_CO.txt), 2020 | `fetch_counties.py` |
| `raw/research_spending.csv`, `raw/fcs_research_spending.csv` | [NSF HERD survey](https://ncses.nsf.gov/surveys/higher-education-research-development), Table 13, FY 2025 | `import_research.py` |
| `raw/metro_interest.csv` | [Google Trends](https://trends.google.com/trends/explore?date=today%205-y&geo=US&q=college%20football), "college football", US, past 5 years, by metro; collected 30 December 2026. City coordinates from Wikipedia | By hand |
| `raw/silver_2011_fans.csv` | Fan counts quoted in [Nate Silver's 2011 article](https://archive.nytimes.com/thequad.blogs.nytimes.com/2011/09/19/the-geography-of-college-football-fans-and-realignment-chaos/) | By hand |
| `raw/polls.csv` | TipTop25: [1936 on](https://www.tiptop25.com/fixedpolls.html), [1901–1935](https://www.tiptop25.com/top25s_1901_1935.html) | By hand |
| `raw/valuations.csv` | $ millions. [The Athletic, via On3](https://www.on3.com/news/the-athletic-ranks-most-valuable-college-football-programs-top-10-conference-breakdown-entering-2026-season/); [CNBC](https://www.cnbc.com/2025/12/19/cnbc-official-college-sports-valuations-2025-top-75-athletic-programs.html) | By hand |
| `raw/sagarin.csv` | Jeff Sagarin's ratings, 1998–2025, from a compiled workbook | `import_sagarin.py` |
| `raw/sagarin_components.csv`, `raw/sagarin_home_edges.csv` | Every rating and home edge on his season-ending pages, 1997–2025, saved from the Wayback Machine. Not used in the score | `import_sagarin_pages.py` |
| `raw/pageviews.csv` | Wikipedia page views, 2016–2026. Not used in the score: they didn't improve the fan estimate | `fetch_pageviews.py` |
| `raw/conferences.csv`, `raw/fcs_seasons.csv` | [CollegeFootballData](https://collegefootballdata.com/), FBS conference lineups and FCS members since 1978, when Division I-A (now FBS) began. Same API key | `fetch_conferences.py` |
| `js/seasons.js` for the site | From `raw/conferences.csv` and `raw/fcs_seasons.csv` | `seasons.py` |
| `js/matchups.js` for the site | Counted from `raw/game_history.csv` and `raw/campus_locations.csv` | `matchups.py` |
| `js/aliases.js` for the site's search | From `fcs_schools.csv` and the lists in `scripts/importance/common.py` | `aliases.py` |
| `margin_curve.csv` | Fitted from the game scores | `fit_margins.py` |
| `fans.csv`, `fans_by_metro.csv` | Modeled | `fans.py` |
| `importance.csv`, and `js/scores.js` and `js/details.js` for the site | | `score.py` |
| `fcs_importance.csv`, and `js/fcs.js` for the site | | `fcs.py` |

## Rebuild

    python -m venv .venv
    .venv\Scripts\activate
    pip install -r scripts/importance/requirements.txt
    python scripts/importance/fans.py
    python scripts/importance/score.py
    python scripts/importance/fcs.py

On Mac or Linux, activate with `source .venv/bin/activate`.

If `raw/game_history.csv` changes, run `fit_margins.py` before the others. Run `fans.py` before `score.py`: `score.py` reads its output. Add `--test` to either to check how reliable the results are. To refresh the raw data, run the `fetch_` and `import_` scripts first. ESPN, Wikipedia and Google Trends change over time, so new downloads won't match these files exactly.

## Known limits

- **Game history is thin for lower divisions.** Schools that joined FBS recently have many earlier games missing. It lists 9 meetings between Sam Houston and Texas State, for example, though they shared conferences for decades. Some early major-college games are missing too: its Alabama–Auburn series starts in 1902, not 1893. Records are as played on the field, and canceled games it lists as 0–0 are left out.
- **Fans are modeled, not surveyed.** When a team Silver counted is hidden from the model, the prediction is typically off by about 1.7x. Team strength alone does slightly better on totals; the model's use is showing where fans are.
- **Valuations cover 68 football programs and 75 departments.** The rest are predicted and capped at the lowest published value. The `_estimated` columns mark them.
- **TV uses assumed audiences per network,** not ratings.
- **Service academies' academic rank is set to 50 by judgment.** US News ranks them with liberal arts colleges. Seven other schools without a usable rank are estimated.
- **NSF counts some medical schools with their university and others separately.** Jacksonville State isn't listed and gets the minimum.
