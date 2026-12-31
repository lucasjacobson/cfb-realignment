"use strict";

const STORAGE_KEY = "cfb-realignment:v1";
const MAX_CONFERENCES = 40;
const MAX_UNDO = 100;

const $ = (id) => document.getElementById(id);
const board = $("board");
const pool = $("pool");
// TEAMS are in FBS today and ranked. OTHER_TEAMS are the FCS schools, plus former FBS schools that are
// in neither division now. They're scored on the same scale but not ranked.
const teamById = new Map([...TEAMS, ...OTHER_TEAMS].map((t) => [t.id, t]));
const scoreOf = (id) => SCORES[id] ?? OTHER_SCORES[id];
const scoreText = (score) => score.toFixed(1).replace("-", "−");
const bestFirst = (teams) => [...teams].sort((a, b) => scoreOf(b.id) - scoreOf(a.id));
const ranked = bestFirst(teamById.values());
const rankOf = new Map(bestFirst(TEAMS).map((t, i) => [t.id, i + 1]));

/** Average score, or null for no teams. */
function averageScore(teamIds) {
  return teamIds.length ? teamIds.reduce((sum, id) => sum + scoreOf(id), 0) / teamIds.length : null;
}

// Names too long for one line of a tile. The full name still shows on hover and works in search.
const SHORT_NAMES = {
  "Abilene Christian": "Abilene Chr.",
  "Arkansas State": "Arkansas St.",
  "Arkansas-Pine Bluff": "UAPB",
  "Bethune-Cookman": "Bethune-Cook.",
  "Cal State Fullerton": "CS Fullerton",
  "Central Arkansas": "C. Arkansas",
  "Central Connecticut": "Central Conn.",
  "Central Michigan": "C. Michigan",
  "Charleston Southern": "Charleston So.",
  "Coastal Carolina": "Coastal Caro.",
  "Delaware State": "Delaware St.",
  "East Tennessee State": "ETSU",
  "East Texas A&M": "E. Texas A&M",
  "Eastern Illinois": "E. Illinois",
  "Eastern Kentucky": "E. Kentucky",
  "Eastern Michigan": "E. Michigan",
  "Eastern Washington": "E. Washington",
  "Florida Atlantic": "FAU",
  "Florida International": "FIU",
  "Gardner-Webb": "Gardner Webb",
  "Georgia Southern": "Ga. Southern",
  "Houston Christian": "Houston Chr.",
  "Illinois State": "Illinois St.",
  "Incarnate Word": "Inc. Word",
  "Indiana State": "Indiana St.",
  "Jacksonville State": "Jax State",
  "James Madison": "JMU",
  "Kennesaw State": "Kennesaw St.",
  "Long Beach State": "Long Beach",
  "Long Island University": "LIU",
  "Louisiana Tech": "La. Tech",
  "Massachusetts": "UMass",
  "Middle Tennessee": "Middle Tenn.",
  "Mississippi State": "Miss. State",
  "Mississippi Valley State": "Miss. Valley",
  "Montana State": "Montana St.",
  "Morehead State": "Morehead St.",
  "New Hampshire": "N. Hampshire",
  "New Mexico State": "NM State",
  "North Alabama": "N. Alabama",
  "North Carolina A&T": "NC A&T",
  "North Carolina Central": "NC Central",
  "North Dakota State": "N. Dakota St.",
  "Northern Arizona": "N. Arizona",
  "Northern Colorado": "N. Colorado",
  "Northern Illinois": "N. Illinois",
  "Northern Iowa": "N. Iowa",
  "Northwestern State": "NW State",
  "Oklahoma State": "Oklahoma St.",
  "Portland State": "Portland St.",
  "Prairie View A&M": "Prairie View",
  "Sacramento State": "Sac State",
  "San Diego State": "San Diego St.",
  "San José State": "San José St.",
  "South Alabama": "S. Alabama",
  "South Carolina State": "SC State",
  "South Dakota State": "S. Dakota St.",
  "Southeast Missouri State": "SE Missouri",
  "Southern Illinois": "S. Illinois",
  "Southern Utah": "S. Utah",
  "St. Thomas (MN)": "St. Thomas",
  "Stephen F. Austin": "S.F. Austin",
  "Tarleton State": "Tarleton St.",
  "Tennessee State": "Tenn. State",
  "Tennessee Tech": "Tenn. Tech",
  "Texas Southern": "Texas So.",
  "Texas-Arlington": "UT Arlington",
  "UT Rio Grande Valley": "UTRGV",
  "Washington State": "Wash. State",
  "Western Carolina": "W. Carolina",
  "Western Illinois": "W. Illinois",
  "Western Kentucky": "W. Kentucky",
  "Western Michigan": "W. Michigan",
  "Wichita State": "Wichita St.",
  "William & Mary": "Wm. & Mary",
  "Youngstown State": "Youngstown",
};
const shortName = (t) => SHORT_NAMES[t.school] ?? t.school;

// ---------- Conference scores ----------
// Both run from 0 to 100 and look at every pair of teams in a conference.

// The grid views: what each cell shows for a pair of teams, how strongly to color it from 0 to 1, and the
// values to show in the legend. Color marks a good fit: many games, or few miles.
const GRIDS = {
  games: {
    title: "Games on record",
    value: (a, b) => meetings(a, b),
    shade: (games) => Math.min(games / 120, 1),
    whiteText: 0.71, // the shade from which white text is easier to read than dark
    steps: ["0", "30", "60", "90", "120+"],
  },
  miles: {
    title: "Miles between campuses",
    value: (a, b) => Math.round(miles(a, b)),
    // Halves every 400 miles, because most pairs are close and an even fade would make them look alike
    shade: (distance) => 0.5 ** (distance / 400),
    whiteText: 0.77,
    steps: ["0", "200", "400", "800", "1600"],
  },
};
/** Color a cell or legend sample for a value, with white text where the color is dark. */
function shadeCell(node, grid, value) {
  node.style.setProperty("--shade", `${grid.shade(value) * 100}%`);
  node.classList.toggle("dark", grid.shade(value) >= grid.whiteText);
}
const HISTORY_HALF = 25; // average meetings per pair that score 50; each further 25 halves the gap to 100
const COMPACT_HALF = 750; // average miles between campuses that score 50; each further 750 halves the score

/** Team a's [wins, losses, ties] against team b. */
function record(a, b) {
  if (RECORDS[a]?.[b]) return RECORDS[a][b].slice(0, 3);
  const [losses, wins, ties] = RECORDS[b]?.[a] ?? [0, 0, 0];
  return [wins, losses, ties];
}

const meetings = (a, b) => record(a, b).reduce((sum, n) => sum + n);

const dayFormat = new Intl.DateTimeFormat("en-US", { month: "short", day: "numeric", year: "numeric", timeZone: "UTC" });

/** For example "123 games on record" and when they were played, a line each. Only for teams that have met. */
function gameDates(a, b) {
  const [first, last] = (RECORDS[a]?.[b] ?? RECORDS[b][a]).slice(3).map((day) => dayFormat.format(Date.UTC(1869, 0, 1 + day)));
  const games = meetings(a, b);
  return games === 1 ? `1 game on record\n${first}` : `${games} games on record\nFirst: ${first}\nLast: ${last}`;
}

/** For example "Alabama leads 47–39–3". */
function series(a, b) {
  const [wins, losses, ties] = record(a, b);
  const score = [Math.max(wins, losses), Math.min(wins, losses), ...(ties ? [ties] : [])].join("–");
  return wins === losses ? `Series even at ${score}` : `${teamById.get(wins > losses ? a : b).school} leads ${score}`;
}

/** Straight-line miles between two campuses. */
function miles(a, b) {
  const [lat1, lon1, lat2, lon2] = [...CAMPUSES[a], ...CAMPUSES[b]].map((x) => (x * Math.PI) / 180);
  const h = Math.sin((lat2 - lat1) / 2) ** 2 + Math.cos(lat1) * Math.cos(lat2) * Math.sin((lon2 - lon1) / 2) ** 2;
  return 2 * 3959 * Math.asin(Math.sqrt(h));
}

/** Shared history and compactness of a group of teams, or null with fewer than two. */
function pairScores(teamIds) {
  let pairs = 0, games = 0, distance = 0, never = 0;
  let mostPlayed = { games: -1 }, farthest = { miles: -1 };
  teamIds.forEach((a, i) => {
    for (const b of teamIds.slice(i + 1)) {
      const met = meetings(a, b);
      const apart = miles(a, b);
      pairs++;
      games += met;
      distance += apart;
      if (!met) never++;
      if (met > mostPlayed.games) mostPlayed = { a, b, games: met };
      if (apart > farthest.miles) farthest = { a, b, miles: apart };
    }
  });
  if (!pairs) return null;
  const averageGames = games / pairs, averageMiles = distance / pairs;
  return {
    history: 100 * (1 - 0.5 ** (averageGames / HISTORY_HALF)),
    compactness: 100 * 0.5 ** (averageMiles / COMPACT_HALF),
    averageGames, averageMiles, pairs, never, mostPlayed, farthest,
  };
}

// ---------- State ----------
// conferences: [{ id, name }], in board order
// placement:   { teamId: id of a conference or of one of the GROUPS }; a team with no entry is an FBS independent

const GROUPS = { fcs: "FCS", "no-football": "No D-I football" }; // the sidebar's other lists, by element id
const groupToday = (id) => ({ FCS: "fcs", "Division II": "no-football", "No football": "no-football" })[teamById.get(id).status];

/** Take a team out of its conference: FBS teams become independent, others go back to their group. */
function release(s, id) {
  if (groupToday(id)) s.placement[id] = groupToday(id);
  else delete s.placement[id];
}

let state = load() ?? defaultState();
const undoStack = [];
const selected = new Set();
let boardView = "tiles"; // or "bars", or one of the GRIDS
let viewed = null; // id of the team in the details box

/** The real conferences of a season, strongest first. */
function defaultState(season = SEASON) {
  const placement = {};
  let conferences;
  if (season === SEASON) {
    conferences = DEFAULT_CONFERENCES.map((c) => ({ ...c }));
    for (const t of TEAMS) if (t.conference) placement[t.id] = t.conference;
    for (const t of OTHER_TEAMS) placement[t.id] = groupToday(t.id);
  } else {
    const inFbs = new Set(Object.values(PAST_SEASONS[season]).flat());
    const inFcs = new Set(PAST_FCS[season]);
    for (const id of teamById.keys()) if (!inFbs.has(id)) placement[id] = inFcs.has(id) ? "fcs" : "no-football";
    conferences = Object.entries(PAST_SEASONS[season]).filter(([name]) => name).map(([name, teamIds]) => {
      const id = `${season} ${name}`;
      for (const team of teamIds) placement[team] = id;
      return { id, name };
    });
  }
  const start = { conferences, placement, allTeams: true };
  sortByAverage(start);
  return start;
}

/** Order conferences from highest to lowest average score, with empty ones last. */
/** This season's FBS teams in two boxes: major conferences plus Notre Dame, and everyone else. */
function splitState() {
  const split = defaultState();
  split.conferences = [{ id: "major", name: "Power 4" }, { id: "minor", name: "Group of 6" }];
  const major = new Set(["SEC", "Big Ten", "Big 12", "ACC"]);
  const isMajor = (t) => t.school === "Notre Dame" || major.has(DEFAULT_CONFERENCES.find((c) => c.id === t.conference)?.name);
  for (const t of TEAMS) split.placement[t.id] = isMajor(t) ? "major" : "minor";
  return split;
}

function sortByAverage(s) {
  const average = new Map(s.conferences.map((c) => {
    const members = Object.keys(s.placement).filter((id) => s.placement[id] === c.id);
    return [c.id, averageScore(members) ?? -1];
  }));
  s.conferences.sort((a, b) => average.get(b.id) - average.get(a.id));
}

function load() {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY));
    const conferences = saved.conferences
      .slice(0, MAX_CONFERENCES)
      .map((c) => ({ id: String(c.id), name: String(c.name) }));
    if (!conferences.length) return null;
    const ids = new Set(conferences.map((c) => c.id));
    const placement = {};
    for (const [team, conf] of Object.entries(saved.placement)) {
      if (teamById.has(team) && (ids.has(conf) || conf in GROUPS)) placement[team] = conf;
    }
    // Boards saved before every FCS school was included don't mention most of OTHER_TEAMS
    if (!saved.allTeams) {
      const independent = new Set(saved.former);
      for (const t of OTHER_TEAMS) if (!placement[t.id] && !independent.has(t.id)) placement[t.id] = groupToday(t.id);
    }
    return { conferences, placement, allTeams: true };
  } catch {
    return null; // nothing saved, or unreadable
  }
}

function save() {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
  } catch {
    // Storage unavailable (e.g. private browsing): the board still works.
  }
}

/** Apply a change to the state, making it undoable. */
function change(mutate, message) {
  const before = JSON.stringify(state);
  mutate(state);
  if (JSON.stringify(state) === before) return;
  undoStack.push(before);
  if (undoStack.length > MAX_UNDO) undoStack.shift();
  save();
  render();
  if (message) $("status").textContent = message;
}

function undo() {
  if (!undoStack.length) return;
  state = JSON.parse(undoStack.pop());
  save();
  render();
  $("status").textContent = "Undone";
}

// ---------- Actions ----------

const conferenceName = (id) => GROUPS[id] ?? state.conferences.find((c) => c.id === id)?.name ?? "FBS Independents";

function moveTeams(teamIds, confId) {
  const target = conferenceName(confId);
  const label = teamIds.length === 1 ? teamById.get(teamIds[0]).school : `${teamIds.length} teams`;
  selected.clear();
  change((s) => {
    for (const id of teamIds) {
      if (confId) s.placement[id] = confId;
      else delete s.placement[id];
    }
  }, `${label} moved to ${target}`);
  renderSelection();
}

function dropConferences(s, removed) {
  const ids = new Set(removed.map((c) => c.id));
  s.conferences = s.conferences.filter((c) => !ids.has(c.id));
  for (const [team, conf] of Object.entries(s.placement)) {
    if (ids.has(conf)) release(s, team);
  }
}

function newConference(s) {
  const names = new Set(s.conferences.map((c) => c.name));
  let n = s.conferences.length + 1;
  while (names.has(`Conference ${n}`)) n++;
  const ids = new Set(s.conferences.map((c) => c.id));
  let i = 1;
  while (ids.has(`new-${i}`)) i++;
  return { id: `new-${i}`, name: `Conference ${n}` };
}

function setCount(value) {
  const n = Math.min(MAX_CONFERENCES, Math.max(1, Math.round(value)));
  if (Number.isFinite(n)) {
    change((s) => {
      while (s.conferences.length < n) s.conferences.push(newConference(s));
      dropConferences(s, s.conferences.slice(n));
    }, `${n} conferences`);
  }
  $("count").value = state.conferences.length;
}

// ---------- Rendering ----------

function el(tag, props = {}, ...children) {
  const node = Object.assign(document.createElement(tag), props);
  node.append(...children);
  return node;
}

// ESPN's image resizer; 128px stays sharp on high-density screens.
const logoUrl = (id) =>
  `https://a.espncdn.com/combiner/i?img=/i/teamlogos/ncaa/500/${teamById.get(id).logo ?? id}.png&w=128&h=128`;

/** Shade by score: red at 0, white at 50 (about the average power conference team), blue at 100. */
function tint(node, score) {
  const fromMiddle = (score - 50) / 50;
  node.style.setProperty("--tint", fromMiddle > 0 ? "var(--high)" : "var(--low)");
  node.style.setProperty("--strength", `${Math.min(Math.abs(fromMiddle), 1) * 100}%`);
  return node;
}

const explanations = new WeakMap(); // element -> what its pop-up says

// The Scores view ("bars" in the code) splits each score into groups of parts. Same order as --group-1 to --group-4 in the CSS.
const PART_GROUPS = ["Football", "Money", "Fans", "Academics"];
const groupColor = (group) => `var(--group-${PART_GROUPS.indexOf(group) + 1})`;

/** Points each group of parts gives a team. They add up to its score plus BASE. */
function groupPoints(id) {
  return PART_GROUPS.map((group) => [group, PARTS.reduce((sum, part, i) => sum + (part.group === group ? (DETAILS[id][i][1] * part.worth) / 100 : 0), 0)]);
}

function scoreBar(id) {
  return el("span", { className: "parts" }, ...groupPoints(id).filter(([, points]) => points > 0).map(([group, points]) => {
    const segment = el("i");
    segment.style.width = `${(100 * points) / (100 + BASE)}%`;
    segment.style.background = groupColor(group);
    return segment;
  }));
}

// Team tiles are created once and moved between conferences, so logos never reload.
// Logos outside FBS wait until they are first scrolled into view.
// The conferences whose schools have colored names in the grids, with their members in 1990, before expansion.
// The Big East's first football season was 1991. Everyone else stays white.
// Listed in color wheel order for the legend.
const CLASSICS = [
  { name: "SEC", color: "#f2a099" },
  { name: "SWC", color: "#cfae88", source: "Southwest" },
  { name: "Big 8", color: "#fbec8c", source: "Big Eight" },
  { name: "Pac-10", color: "#b5e0b0" },
  { name: "Big Ten", color: "#b3d1f7" },
  { name: "ACC", color: "#d3bff0" },
  { name: "Big East", color: "#fccbe6", year: 1991 },
];
const classicColor = new Map(
  CLASSICS.flatMap(({ name, color, source = name, year = 1990 }) => PAST_SEASONS[year][source].map((id) => [id, color]))
);

const tiles = new Map(
  [...teamById.values()].map((t) => {
    const rank = rankOf.get(t.id);
    const about = `Importance score ${scoreText(scoreOf(t.id))}, ` + (rank ? `ranked ${rank} of ${TEAMS.length}` : `${t.status} today`);
    const img = el("img", { alt: "", draggable: false, loading: rank ? "eager" : "lazy" });
    img.src = logoUrl(t.id);
    const tile = el(
      "button",
      { type: "button", className: "team" },
      img,
      el("span", { className: shortName(t).length > 12 ? "name long" : "name", textContent: shortName(t) }),
      el("span", { className: "score", textContent: scoreText(scoreOf(t.id)) }),
      el("span", { className: "rank", textContent: rank ? `#${rank}` : t.status === "FCS" ? "FCS" : "" }),
      scoreBar(t.id)
    );
    explanations.set(tile, {
      title: `${t.school} ${t.mascot}`,
      points: groupPoints(t.id),
      share: `${about}. The bar is ${BASE.toFixed(1)} points longer than the score, because 0 is set at the lowest FBS school's total.`,
    });
    tile.dataset.team = t.id;
    if (classicColor.has(t.id)) tile.style.setProperty("--classic", classicColor.get(t.id));
    tile.dataset.about = `${t.school} ${t.mascot}\n${about}`;
    tint(tile, scoreOf(t.id));
    return [t.id, tile];
  })
);

const CELL = 23; // narrowest width of a grid cell, in pixels
const HUGE = 24; // a conference with more teams than this gets a row to itself

/** Set how many conferences go in a row: a roughly square layout, but never so many that one gets cut off. */
function layOutBoard(sizes) {
  const shared = sizes.filter((size) => size <= HUGE);
  // Room for the biggest conference: in a grid, its team names and padding (113px) and a cell for each team
  const needed = boardView in GRIDS ? 113 + Math.max(0, ...shared) * CELL : 0;
  board.style.setProperty("--narrowest", `${Math.max(330, needed)}px`);
  board.style.setProperty("--columns", Math.max(1, Math.ceil(Math.sqrt(shared.length))));
  board.style.setProperty("--cell", `${CELL}px`);
}

function conferenceCard(conf, teamIds) {
  const name = el("input", { className: "conf-name", value: conf.name, maxLength: 40, spellcheck: false });
  name.setAttribute("aria-label", "Conference name");
  name.addEventListener("change", () => {
    const value = name.value.trim();
    if (!value) return void (name.value = conf.name);
    change((s) => (s.conferences.find((c) => c.id === conf.id).name = value));
  });
  name.addEventListener("keydown", (e) => e.key === "Enter" && name.blur());

  const move = el("button", { type: "button", className: "move-here", textContent: "Move here" });
  move.dataset.move = conf.id;
  move.setAttribute("aria-label", `Move selected teams to ${conf.name}`);

  const remove = el("button", { type: "button", className: "remove", textContent: "×", title: "Remove conference" });
  remove.setAttribute("aria-label", `Remove ${conf.name}`);
  remove.disabled = state.conferences.length === 1;
  remove.addEventListener("click", () => change((s) => dropConferences(s, [conf]), `${conf.name} removed`));

  const average = averageScore(teamIds);
  const stats = el(
    "div",
    { className: "stats" },
    el("span", {}, "Average score ", tint(el("b", { className: "average", textContent: average === null ? "–" : scoreText(average) }), average ?? 50)),
    pairStats(conf, teamIds)
  );
  const card = el(
    "section",
    { className: "conf" },
    el("div", { className: "conf-head" }, name, el("span", { className: "size", textContent: teamCount(teamIds.length) }), move, remove),
    stats,
    boardView in GRIDS ? pairGrid(GRIDS[boardView], teamIds) : el("div", { className: "teams" }, ...teamIds.map((id) => tiles.get(id)))
  );
  card.classList.toggle("huge", teamIds.length > HUGE);
  card.dataset.conf = conf.id;
  card.setAttribute("aria-label", conf.name);
  return card;
}

// Places over which a pair's pull on the order drops to about a third. With 3, a school at the edge of a big group
// could get crowded out of it: Houston ended up with Cincinnati instead of the other Texas schools.
const NEARBY = 6;

/**
 * Order teams so the darkest cells sit near the diagonal, which puts teams that fit together side by side.
 * It adds up each pair's shade, counted less the more places apart the two teams are, and looks for the highest
 * total. So only nearby places matter much, and a remote team stays with its neighbors. Trying every order would
 * take far too long: it starts from several sensible orders, moves or flips runs of teams until nothing helps, and
 * keeps the best result.
 */
function groupTeams(grid, teamIds) {
  const n = teamIds.length;
  if (n < 2) return teamIds;
  const shades = teamIds.map((a) => teamIds.map((b) => (a === b ? 0 : grid.shade(grid.value(a, b)))));
  const near = teamIds.map((_, places) => Math.exp(-places / NEARBY));
  const all = teamIds.map((_, i) => i);

  // Begin with one team, then keep adding the team closest to those already placed, recent ones most
  const chain = (first) => {
    const order = [first];
    const left = new Set(all.filter((i) => i !== first));
    const pull = shades[first].slice();
    while (left.size) {
      const next = [...left].reduce((best, i) => (pull[i] > pull[best] ? i : best));
      order.push(next);
      left.delete(next);
      for (const i of left) pull[i] = pull[i] / 2 + shades[next][i];
    }
    return order;
  };

  /** Swap the teams at places p and p + 1, and return how much that adds to the total. */
  const swap = (order, p) => {
    const a = shades[order[p]], b = shades[order[p + 1]];
    let gain = 0;
    for (let k = 0; k < p; k++) gain += (b[order[k]] - a[order[k]]) * (near[p - k] - near[p + 1 - k]);
    for (let k = p + 2; k < n; k++) gain += (a[order[k]] - b[order[k]]) * (near[k - p - 1] - near[k - p]);
    [order[p], order[p + 1]] = [order[p + 1], order[p]];
    return gain;
  };

  /** The best place for the run of teams that starts at a place, found by sliding it both ways. */
  const slide = (order, start, length) => {
    let best = { gain: 1e-9, order };
    for (const step of [-1, 1]) {
      const trial = order.slice();
      let gain = 0;
      for (let at = start; step < 0 ? at > 0 : at + length < n; at += step) {
        // The team being passed moves to the other side of the run, one swap at a time
        for (let i = 0; i < length; i++) gain += swap(trial, step < 0 ? at - 1 + i : at + length - 1 - i);
        if (gain > best.gain) best = { gain, order: trial.slice() };
      }
    }
    return best.order;
  };

  /** How much reversing the teams from one place to another adds to the total. */
  const flipGain = (order, from, to) => {
    let gain = 0;
    for (let p = from; p <= to; p++) {
      const row = shades[order[p]], flipped = from + to - p;
      for (let k = 0; k < from; k++) gain += row[order[k]] * (near[flipped - k] - near[p - k]);
      for (let k = to + 1; k < n; k++) gain += row[order[k]] * (near[k - flipped] - near[k - p]);
    }
    return gain;
  };

  const improve = (order) => {
    for (let improved = true; improved; ) {
      improved = false;
      for (let length = 1; length <= 3; length++) {
        for (let start = 0; start + length <= n; start++) {
          const moved = slide(order, start, length);
          if (moved !== order) improved = true;
          order = moved;
        }
      }
      for (let from = 0; from < n; from++) {
        for (let to = from + 1; to < n; to++) {
          if (flipGain(order, from, to) <= 1e-9) continue;
          order = [...order.slice(0, from), ...order.slice(from, to + 1).reverse(), ...order.slice(to + 1)];
          improved = true;
        }
      }
    }
    let total = 0;
    for (let i = 0; i < n; i++) for (let j = i + 1; j < n; j++) total += shades[order[i]][order[j]] * near[j - i];
    return { order, total };
  };

  const starts = [all, ...all.slice(0, n > 30 ? 3 : n).map(chain)];
  const { order } = starts.map(improve).reduce((best, next) => (next.total > best.total + 1e-9 ? next : best));
  const grouped = order.map((i) => teamIds[i]);
  // Either direction is equally good, so run from west to east: longitude should rise down the list
  const trend = grouped.reduce((sum, id, place) => sum + (place - (n - 1) / 2) * CAMPUSES[id][1], 0);
  return trend < 0 ? grouped.reverse() : grouped;
}

/** A row and a column for every team, with a number for each pair. */
function pairGrid(grid, teams) {
  const teamIds = groupTeams(grid, teams);
  const corner = el("span");
  const columns = teamIds.map((id) => {
    const { school } = teamById.get(id);
    return el("span", { className: "column", title: school }, el("img", { src: logoUrl(id), alt: school, draggable: false }));
  });
  const rows = teamIds.flatMap((a) => [
    tiles.get(a),
    ...teamIds.map((b) => {
      if (a === b) return el("span", { className: "cell self" });
      const shown = grid.value(a, b);
      const games = meetings(a, b);
      const cell = el("span", { className: shown ? "cell" : "cell zero", textContent: shown });
      shadeCell(cell, grid, shown);
      cell.classList.toggle("long", shown >= 1000);
      explanations.set(cell, {
        title: `${teamById.get(a).school} and ${teamById.get(b).school}`,
        about: games ? series(a, b) : "No games on record",
        note: games && gameDates(a, b),
        share: `${Math.round(miles(a, b)).toLocaleString("en-US")} miles apart`,
      });
      return cell;
    }),
  ]);
  const matrix = el("div", { className: "teams matrix" }, ...(teamIds.length ? [corner, ...columns, ...rows] : []));
  matrix.style.setProperty("--teams", teamIds.length);
  return matrix;
}

/** The two pair scores, each with a pop-up explaining it. */
function pairStats(conf, teamIds) {
  const s = pairScores(teamIds);
  const names = ({ a, b }) => `${teamById.get(a).school} and ${teamById.get(b).school}`;
  const stat = (label, value, about, note) => {
    const shown = s ? value.toFixed(1) : "–";
    const button = el("button", { type: "button", className: "pair-stat" }, `${label} `, el("b", { textContent: shown }));
    button.setAttribute("aria-describedby", "tip");
    explanations.set(button, { title: label, about, note, share: s ? `${conf.name} scores ${shown} out of 100.` : "Needs at least two teams." });
    return button;
  };
  return el(
    "div",
    { className: "pair-stats" },
    stat("Shared history", s?.history,
      `How often these teams have played each other, from the games on record. An average of ${HISTORY_HALF} meetings for every pair of teams scores 50, and more brings it closer to 100. Source: CollegeFootballData, which is missing some early games and many from schools' years in lower divisions.`,
      s && `Average: ${s.averageGames.toFixed(1)} meetings per pair. ` +
        (s.mostPlayed.games ? `Most: ${names(s.mostPlayed)}, ${s.mostPlayed.games}. ` : "") +
        `Pairs that have never met: ${s.never} of ${s.pairs}.`),
    stat("Compactness", s?.compactness,
      `How close together the campuses are, in a straight line. An average of ${COMPACT_HALF} miles between every pair of teams scores 50, and closer brings it nearer to 100.`,
      s && `Average: ${Math.round(s.averageMiles).toLocaleString("en-US")} miles apart. Farthest: ${names(s.farthest)}, ${Math.round(s.farthest.miles).toLocaleString("en-US")} miles.`)
  );
}

// Shown above the conferences, except in the Tiles view
const legend = el("div", { className: "legend" }, ...PART_GROUPS.map((group) => {
  const swatch = el("i");
  swatch.style.background = groupColor(group);
  const parts = PARTS.filter((p) => p.group === group);
  const weight = parts.reduce((sum, p) => sum + p.weight, 0);
  return el("span", { title: parts.map((p) => `${p.title} (${p.weight}%)`).join("\n") }, swatch, `${group} (${weight}%)`);
}));

function gridLegend(grid) {
  const steps = grid.steps.map((step) => {
    const sample = el("b", { className: "step", textContent: step });
    shadeCell(sample, grid, parseInt(step));
    return sample;
  });
  const classics = CLASSICS.map(({ name, color, year = 1990 }) => {
    const sample = el("b", { className: "classic", textContent: name, title: `${name} members in ${year}` });
    sample.style.setProperty("--classic", color);
    return sample;
  });
  return el(
    "div",
    { className: "legend" },
    el("span", { className: "key" }, grid.title, el("span", { className: "steps" }, ...steps)),
    el("span", { className: "key" }, "Classic conferences", el("span", { className: "classics" }, ...classics))
  );
}

const teamCount = (n) => `${n} ${n === 1 ? "team" : "teams"}`;

function render() {
  const members = new Map(state.conferences.map((c) => [c.id, []]));
  const unplaced = [];
  for (const group in GROUPS) members.set(group, []);
  // Going through teams best first leaves every group sorted by score.
  for (const t of ranked) (members.get(state.placement[t.id]) ?? unplaced).push(t.id);

  const scroll = board.scrollTop;
  $("pool-teams").replaceChildren(...unplaced.map((id) => tiles.get(id)));
  board.replaceChildren(boardView in GRIDS ? gridLegend(GRIDS[boardView]) : legend, ...state.conferences.map((c) => conferenceCard(c, members.get(c.id))));
  layOutBoard(state.conferences.map((c) => members.get(c.id).length));
  board.scrollTop = scroll;

  for (const group in GROUPS) {
    $(`${group}-teams`).replaceChildren(...members.get(group).map((id) => tiles.get(id)));
    $(`${group}-size`).textContent = teamCount(members.get(group).length);
  }
  $("pool-size").textContent = teamCount(unplaced.length);
  $("pool-empty").hidden = unplaced.length > 0;
  $("count").value = state.conferences.length;
  $("fewer").disabled = state.conferences.length <= 1;
  $("more").disabled = state.conferences.length >= MAX_CONFERENCES;
  $("undo").disabled = !undoStack.length;
  renderTitles();
  renderSelection();
  renderSearch();
  renderDetails();
}

/** The browser's own tooltip, except where the Scores view has a pop-up. */
function renderTitles() {
  for (const tile of tiles.values()) tile.title = boardView === "bars" && tile.closest(".conf") ? "" : tile.dataset.about;
}

function renderSelection() {
  for (const [id, tile] of tiles) tile.setAttribute("aria-pressed", selected.has(id));
  document.body.classList.toggle("has-selection", selected.size > 0);
}

/** The figures behind the viewed team's score. Before a team is chosen, the same rows without figures. */
function renderDetails() {
  const team = teamById.get(viewed);
  const conference = conferenceName(state.placement[viewed]);
  const close = el("button", { type: "button", className: "remove", textContent: "×", title: "Close" });
  close.setAttribute("aria-label", "Close school details");
  close.addEventListener("click", () => view(null));

  const head = el("div", { className: "details-head" });
  if (team) {
    head.append(
      el("img", { src: logoUrl(team.id), alt: "" }),
      el("div", {}, el("h2", { textContent: team.school }), el("p", { textContent: team.mascot }), el("p", { textContent: conference })),
      el("div", { className: "overall" }, el("b", { textContent: scoreText(scoreOf(team.id)) }), el("span", { textContent: rankOf.has(team.id) ? `#${rankOf.get(team.id)} of ${TEAMS.length}` : `${team.status} today` })),
      close
    );
  } else {
    head.append(el("div", {}, el("h2", { textContent: "School details" }), el("p", { textContent: "Click a team to see its data." })));
  }

  const rows = PARTS.map((part, i) => {
    const [figure, value, rank, detail] = DETAILS[viewed]?.[i] ?? ["–", 0, null];
    const bar = el("i");
    bar.style.setProperty("--part", groupColor(part.group));
    bar.style.width = `${Math.min(Math.max(value, 0), 100)}%`;
    const row = el(
      "tr",
      { tabIndex: 0 },
      el("th", { scope: "row" }, part.label, ...(part.source ? [el("small", { textContent: part.source })] : [])),
      el("td", { className: "weight", textContent: `${part.weight}%` }),
      el("td", { textContent: figure }),
      el("td", { className: "value" }, el("span", { className: "bar" }, bar)),
      el("td", { className: "place", textContent: rank ? `#${rank}` : "–" })
    );
    explanations.set(row, {
      title: part.title,
      about: part.about,
      note: detail && `${team.school}: ${detail}`,
      share: `${part.weight}% of the score.` + (!team ? ""
        : value < 0 ? ` ${team.school} gets ${String(value).replace("-", "−")}, which is below every FBS school.` : ` ${team.school} gets ${value} out of 100.`),
    });
    row.setAttribute("aria-describedby", "tip");
    return row;
  });
  const headings = ["Part", "Weight", "Figure", "0–100", "Rank"].map((text) => el("th", { scope: "col", textContent: text }));
  $("details").replaceChildren(head, el("table", {}, el("thead", {}, el("tr", {}, ...headings)), el("tbody", {}, ...rows)));
  document.body.classList.toggle("viewing", Boolean(team));
  hideTip();
}

/** Pop up an element's explanation: beside a table row or a team's bar if there's room, else above or below it. */
function showTip(target) {
  const { title, about, points, note, share } = explanations.get(target);
  const tip = $("tip");
  tip.replaceChildren(
    el("h3", { textContent: title }),
    ...(about ? [el("p", { textContent: about })] : []),
    ...(points ? [el("ul", {}, ...points.map(([group, value]) => {
      const swatch = el("i");
      swatch.style.background = groupColor(group);
      return el("li", {}, swatch, group, el("b", { textContent: scoreText(value) }));
    }))] : []),
    ...(note ? [el("p", { className: "note", textContent: note })] : []),
    el("p", { className: "share", textContent: share })
  );
  tip.hidden = false;
  const box = target.getBoundingClientRect();
  const { offsetWidth: width, offsetHeight: height } = tip;
  const isRow = target.matches("tr, .team");
  let left = isRow ? (innerWidth - width) / 2 : box.left;
  let top = isRow || box.bottom + 6 + height > innerHeight ? box.top - height - 6 : box.bottom + 6;
  if (isRow && box.right + 24 + width <= innerWidth) {
    left = box.right + 24;
    top = box.top + box.height / 2 - height / 2;
  } else if (isRow && box.left - 24 - width >= 0) {
    left = box.left - 24 - width;
    top = box.top + box.height / 2 - height / 2;
  }
  tip.style.left = `${Math.max(8, Math.min(left, innerWidth - width - 8))}px`;
  tip.style.top = `${Math.max(8, Math.min(top, innerHeight - height - 8))}px`;
}

function hideTip() {
  $("tip").hidden = true;
}

function view(id) {
  viewed = id;
  renderDetails();
  $("details").scrollTop = 0;
}

const plain = (s) => s.normalize("NFD").replace(/[-–]/g, " ").replace(/[^\p{L}\p{N}& ]/gu, "").toLowerCase();

// Everything each team can be found by, including names from js/aliases.js
const searchNames = new Map(
  [...teamById.values()].map((t) => [t.id, [`${t.school} ${t.mascot} ${t.abbr} ${shortName(t)}`, ...(ALIASES[t.id] ?? [])].map(plain)])
);

/** Hide non-matching teams in the pool; fade them on the board. */
function renderSearch() {
  const query = plain($("search").value.trim());
  for (const t of teamById.values()) {
    const miss = query !== "" && !searchNames.get(t.id).some((name) => name.includes(query));
    const tile = tiles.get(t.id);
    tile.hidden = miss && (!state.placement[t.id] || state.placement[t.id] in GROUPS);
    tile.classList.toggle("miss", miss);
  }
}

// ---------- Drag and drop ----------
// Pointer events rather than HTML5 drag and drop, which doesn't work on touch screens.
// Mouse: drag starts after a few pixels. Touch: after a short hold, so swiping still scrolls.

const MOUSE_THRESHOLD = 4;
const TOUCH_TOLERANCE = 10;
const HOLD_MS = 200;
const EDGE = 60; // px from a pane's edge where auto-scroll begins

let drag = null;
let suppressClick = false;

function startDrag() {
  clearTimeout(drag.timer);
  drag.active = true;
  hideTip();
  suppressClick = true;
  // Dragging a selected team brings the whole selection along.
  drag.teams = selected.has(drag.team) ? [...selected] : [drag.team];
  drag.ghost = el("div", { className: "ghost" }, tiles.get(drag.team).querySelector("img").cloneNode());
  if (drag.teams.length > 1) drag.ghost.append(el("b", { textContent: drag.teams.length }));
  document.body.append(drag.ghost);
  document.body.classList.add("dragging");
  for (const id of drag.teams) tiles.get(id).classList.add("lifted");
  updateDrag();
  drag.frame = requestAnimationFrame(autoScroll);
}

function updateDrag() {
  drag.ghost.style.transform = `translate(${drag.x - 32}px, ${drag.y - 32}px)`;
  const zone = document.elementFromPoint(drag.x, drag.y)?.closest("[data-conf]") ?? null;
  if (zone === drag.zone) return;
  drag.zone?.classList.remove("drop");
  zone?.classList.add("drop");
  drag.zone = zone;
}

function autoScroll() {
  if (!drag?.active) return;
  const under = document.elementFromPoint(drag.x, drag.y);
  const pane = under?.closest(".scroll");
  if (pane) {
    const { top, bottom } = pane.getBoundingClientRect();
    const up = Math.max(0, top + EDGE - drag.y);
    const down = Math.max(0, drag.y - (bottom - EDGE));
    if (up || down) {
      pane.scrollTop += (down - up) / 4;
      updateDrag();
    }
  }
  drag.frame = requestAnimationFrame(autoScroll);
}

function endDrag(drop) {
  if (!drag) return;
  const { active, team, teams, zone, ghost, timer, frame, touch, moved } = drag;
  clearTimeout(timer);
  drag = null;
  if (!active) return;
  cancelAnimationFrame(frame);
  // The browser fires any click for this gesture right away; later ones are real.
  setTimeout(() => (suppressClick = false));
  ghost.remove();
  zone?.classList.remove("drop");
  document.body.classList.remove("dragging");
  for (const id of teams) tiles.get(id).classList.remove("lifted");
  if (drop && touch && !moved) toggleSelected(team); // held without dragging
  else if (drop && zone) moveTeams(teams, zone.dataset.conf);
}

document.addEventListener("pointerdown", (e) => {
  if (!e.isPrimary) return;
  suppressClick = false;
  const tile = e.target.closest(".team");
  if (!tile || e.button !== 0) return;
  endDrag(false);
  drag = { team: tile.dataset.team, x: e.clientX, y: e.clientY, startX: e.clientX, startY: e.clientY, touch: e.pointerType === "touch", zone: null };
  if (drag.touch) {
    drag.timer = setTimeout(startDrag, HOLD_MS);
  }
});

document.addEventListener("pointermove", (e) => {
  if (!drag || !e.isPrimary) return;
  drag.x = e.clientX;
  drag.y = e.clientY;
  const distance = Math.hypot(e.clientX - drag.startX, e.clientY - drag.startY);
  if (distance > TOUCH_TOLERANCE) drag.moved = true;
  if (!drag.active) {
    if (drag.touch) {
      if (distance > TOUCH_TOLERANCE) endDrag(false); // it's a scroll
      return;
    }
    if (distance < MOUSE_THRESHOLD) return;
    startDrag();
  }
  updateDrag();
});

document.addEventListener("pointerup", (e) => e.isPrimary && endDrag(true));
document.addEventListener("pointercancel", (e) => e.isPrimary && endDrag(false));
window.addEventListener("blur", () => endDrag(false));
// Keep the page from scrolling under an active touch drag.
document.addEventListener("touchmove", (e) => drag?.active && e.preventDefault(), { passive: false });
document.addEventListener("contextmenu", (e) => drag?.touch && e.preventDefault());

// ---------- Clicks and keyboard ----------
// Click (or tap, or Enter) shows a team's details and selects it. Ctrl, Cmd or Shift with a click,
// or a press and hold on a touch screen, selects several. "Move here" then places them all.

function toggleSelected(id) {
  if (!selected.delete(id)) selected.add(id);
  renderSelection();
}

document.addEventListener("click", (e) => {
  const tile = e.target.closest(".team");
  if (tile) {
    if (suppressClick) return;
    const id = tile.dataset.team;
    const several = e.ctrlKey || e.metaKey || e.shiftKey;
    if (!several && !(selected.size === 1 && selected.has(id))) selected.clear();
    toggleSelected(id);
    view(id);
    return;
  }
  const move = e.target.closest("[data-move]");
  if (move && selected.size) {
    const teams = [...selected];
    moveTeams(teams, move.dataset.move);
    tiles.get(teams[0]).focus({ preventScroll: true });
  }
});

document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") {
    if (drag) return endDrag(false);
    hideTip();
    selected.clear();
    renderSelection();
  } else if ((e.ctrlKey || e.metaKey) && !e.shiftKey && e.key.toLowerCase() === "z" && !e.target.closest("input")) {
    e.preventDefault();
    endDrag(false);
    undo();
  }
});

$("fewer").addEventListener("click", () => setCount(state.conferences.length - 1));
$("more").addEventListener("click", () => {
  setCount(state.conferences.length + 1);
  board.lastElementChild.scrollIntoView({ block: "nearest" });
});
$("count").addEventListener("change", (e) => setCount(e.target.value === "" ? NaN : Number(e.target.value)));
$("undo").addEventListener("click", undo);
$("sort").addEventListener("click", () => {
  change(sortByAverage, "Conferences sorted by average score");
  board.scrollTop = 0;
});
$("clear").addEventListener("click", () => change((s) => {
  for (const [team, conf] of Object.entries(s.placement)) if (!(conf in GROUPS)) release(s, team);
}, "All teams removed from conferences"));
// Picking a layout resets the board right away, then the menu goes back to saying "Season…".
for (const year of [SEASON, ...Object.keys(PAST_SEASONS).map(Number).sort((a, b) => b - a)]) {
  $("reset").append(el("option", { value: year, textContent: year }));
  if (year === SEASON) $("reset").append(el("option", { value: "split", textContent: `${year}: Power 4 and Group of 6` }));
}
$("reset").addEventListener("change", () => {
  const choice = $("reset").value;
  $("reset").value = "";
  if (!choice) return;
  if (choice === "split") change((s) => Object.assign(s, splitState()), "Split the teams into Power 4 and Group of 6");
  else change((s) => Object.assign(s, defaultState(Number(choice))), `Loaded the ${choice} conferences`);
  board.scrollTop = 0;
});
$("search").addEventListener("input", renderSearch);
$("search").value = ""; // some browsers restore it on refresh

// Hovering with a mouse, tabbing to an element or tapping it (which focuses it) shows its explanation.
const explained = (e) => {
  const target = e.target.closest("#details tbody tr, .pair-stat, .bars .conf .team, .cell:not(.self)");
  return explanations.has(target) ? target : null;
};
for (const pane of [$("details"), board]) {
  pane.addEventListener("pointerover", (e) => {
    if (e.pointerType !== "mouse" || drag?.active) return;
    if (explained(e)) showTip(explained(e));
    else hideTip();
  });
  pane.addEventListener("pointerleave", (e) => e.pointerType === "mouse" && hideTip());
  pane.addEventListener("focusin", (e) => explained(e) && !e.target.matches(".team") && showTip(explained(e)));
  pane.addEventListener("focusout", hideTip);
  pane.addEventListener("scroll", hideTip);
}

const VIEW_KEY = "cfb-realignment:view";

function setView(name) {
  boardView = name;
  for (const view of ["bars", ...Object.keys(GRIDS)]) document.body.classList.toggle(view, name === view);
  document.body.classList.toggle("grid", name in GRIDS);
  for (const button of document.querySelectorAll("[data-view]")) button.setAttribute("aria-pressed", button.dataset.view === name);
  render();
  hideTip();
}
for (const button of document.querySelectorAll("[data-view]")) {
  button.addEventListener("click", () => {
    setView(button.dataset.view);
    board.scrollTop = 0;
    try {
      localStorage.setItem(VIEW_KEY, button.dataset.view);
    } catch {} // not remembered, but still works
  });
}
let savedView = null;
try {
  savedView = localStorage.getItem(VIEW_KEY);
} catch {}
setView(savedView === "bars" || Object.hasOwn(GRIDS, savedView ?? "") ? savedView : "tiles");
