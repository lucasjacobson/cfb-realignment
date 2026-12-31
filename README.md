# CFB Realignment

Build your own college football conferences. Pick how many conferences there are, then drag team logos between them.

- **Move a team:** drag its logo. On a touch screen, press and hold first.
- **See a school's data:** click it. The box at the left shows every figure behind its score, how it compares on a 0–100 bar, its weight, and its national rank for each. Hover over a row (or tap it) to see how it's calculated. On a phone the box opens at the bottom.
- **Move several at once:** Ctrl-click or Shift-click teams to select them (on a touch screen, press, hold and let go), then drag any one of them or press **Move here** on a conference.
- **Scores:** the bold number on each team is its importance score, from 0 to 100, and the other number is its national rank. Each conference shows its average, which updates as teams move, shaded like the teams: blue is high, white is 50 and red is low. **Sort by score** puts the strongest conferences first.
- **Tiles, Scores, Games or Distance:** the Scores view lists each conference's teams from top to bottom, with a bar showing how much of each score comes from football results, money, fans and academics. Hover over a team for the points. The Games view shows how many times each pair of teams in a conference has played, and hovering over a cell shows the series record and the first and last games. The Distance view shows how far apart their campuses are. Both put teams that have played often, or are close together, side by side, and color schools by the major conference they were in around 1990.
- **Shared history and compactness:** each conference also gets a 0–100 score for how often its teams have played each other, and one for how close together their campuses are. Hover over either (or tap it) for the details.
- **Conferences:** set the number at the top, click a name to rename it, or press × to remove one. Teams from removed conferences go to **FBS Independents**, or back to their own list if they aren't an FBS school.
- **Other schools:** the list at the left also has every FCS school, and a **No D-I football** list for schools with no team or a lower-division one that season. They can be moved like any other team. They're scored on the same scale, where a score below 0 means below every current FBS school.
- **Season…** restores the real conferences of any season since 1978. Schools that have since left FBS, like Idaho, come back for the seasons they were in it. **2026: Power 4 and Group of 6** puts every FBS team in one of two boxes: the SEC, Big Ten, Big 12, ACC and Notre Dame, or everyone else. Undo brings your board back.

The board is saved in your browser.

## Run locally

It's a static site with no build step: open `index.html`, or run `python -m http.server` and visit http://localhost:8000.

## Publish with GitHub Pages

In the repository, go to **Settings → Pages**, choose **Deploy from a branch**, and select `main` and `/ (root)`.

After changing anything in `js/` or `css/`, run `python scripts/stamp.py` before committing. It updates the version tags in `index.html`, so browsers don't mix old and new files.

## Team data

`js/teams.js` holds the 138 FBS teams and their 2026 conferences. To regenerate it from ESPN:

    python scripts/build_teams.py 2026

## Importance score

`data/importance.csv` rates every team from 0 to 100 on how much it matters to conference realignment. The site shows each team's score and the average for each conference. See [data/README.md](data/README.md) for the formula, the sources and how to rebuild it. `data/fcs_importance.csv` rates the other schools on the same scale.

## Credits

Logos load from ESPN's servers and are trademarks of their schools. This project is not affiliated with ESPN, the NCAA, or any school or conference.
