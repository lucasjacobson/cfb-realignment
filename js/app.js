"use strict";

const STORAGE_KEY = "cfb-realignment:v1";
const MAX_CONFERENCES = 40;
const MAX_UNDO = 100;

const $ = (id) => document.getElementById(id);
const board = $("board");
const pool = $("pool");
// TEAMS are in FBS today and have scores. FORMER_TEAMS have left it, have no score, and only
// appear after resetting to a season they were in FBS.
const teamById = new Map([...TEAMS, ...FORMER_TEAMS].map((t) => [t.id, t]));
const isFormer = (id) => !(id in SCORES);
const scoreOf = (id) => SCORES[id];
const ranked = [...TEAMS].sort((a, b) => scoreOf(b.id) - scoreOf(a.id));
const rankOf = new Map(ranked.map((t, i) => [t.id, i + 1]));

/** Average score of the teams that have one, or null if none do. */
function averageScore(teamIds) {
  const scores = teamIds.filter((id) => !isFormer(id)).map(scoreOf);
  return scores.length ? scores.reduce((sum, x) => sum + x, 0) / scores.length : null;
}

// Names too long for one line of a tile. The full name still shows on hover and works in search.
const SHORT_NAMES = {
  "Arkansas State": "Arkansas St.",
  "Cal State Fullerton": "CS Fullerton",
  "Central Michigan": "C. Michigan",
  "Coastal Carolina": "Coastal Caro.",
  "Eastern Michigan": "E. Michigan",
  "Florida Atlantic": "FAU",
  "Florida International": "FIU",
  "Georgia Southern": "Ga. Southern",
  "Illinois State": "Illinois St.",
  "Indiana State": "Indiana St.",
  "Jacksonville State": "Jax State",
  "James Madison": "JMU",
  "Kennesaw State": "Kennesaw St.",
  "Long Beach State": "Long Beach St.",
  "Louisiana Tech": "La. Tech",
  "Massachusetts": "UMass",
  "Middle Tennessee": "Middle Tenn.",
  "Mississippi State": "Miss. State",
  "New Mexico State": "NM State",
  "North Dakota State": "N. Dakota St.",
  "Northern Illinois": "N. Illinois",
  "Oklahoma State": "Oklahoma St.",
  "Sacramento State": "Sac State",
  "San Diego State": "San Diego St.",
  "San José State": "San José St.",
  "South Alabama": "S. Alabama",
  "Southern Illinois": "S. Illinois",
  "Tennessee State": "Tenn. State",
  "Texas-Arlington": "UT Arlington",
  "Washington State": "Wash. State",
  "Western Carolina": "W. Carolina",
  "Western Kentucky": "W. Kentucky",
  "Western Michigan": "W. Michigan",
  "Wichita State": "Wichita St.",
  "William & Mary": "Wm. & Mary",
};
const shortName = (t) => SHORT_NAMES[t.school] ?? t.school;

// ---------- Conference scores ----------
// Both run from 0 to 100 and look at every pair of teams in a conference.

const HISTORY_HALF = 25; // average meetings per pair that score 50; each further 25 halves the gap to 100
const COMPACT_HALF = 750; // average miles between campuses that score 50; each further 750 halves the score

const meetings = (a, b) => MEETINGS[a]?.[b] ?? MEETINGS[b]?.[a] ?? 0;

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
// placement:   { teamId: conferenceId }; a team with no entry has no conference
// former:      [teamId] of the former FBS teams on the board

let state = load() ?? defaultState();
const undoStack = [];
const selected = new Set();
let viewed = null; // id of the team in the details box

/** The real conferences of a season, strongest first. */
function defaultState(season = SEASON) {
  const placement = {};
  let former = [];
  let conferences;
  if (season === SEASON) {
    conferences = DEFAULT_CONFERENCES.map((c) => ({ ...c }));
    for (const t of TEAMS) if (t.conference) placement[t.id] = t.conference;
  } else {
    former = Object.values(PAST_SEASONS[season]).flat().filter(isFormer);
    conferences = Object.entries(PAST_SEASONS[season]).filter(([name]) => name).map(([name, teamIds]) => {
      const id = `${season} ${name}`;
      for (const team of teamIds) placement[team] = id;
      return { id, name };
    });
  }
  const start = { conferences, placement, former };
  sortByAverage(start);
  return start;
}

/** Order conferences from highest to lowest average score, with empty ones last. */
function sortByAverage(s) {
  const average = new Map(s.conferences.map((c) => {
    const members = Object.keys(s.placement).filter((id) => s.placement[id] === c.id);
    return [c.id, averageScore(members) ?? (members.length ? -1 : -2)];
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
      if (teamById.has(team) && ids.has(conf)) placement[team] = conf;
    }
    const former = (saved.former ?? []).filter((id) => teamById.has(id) && isFormer(id));
    return { conferences, placement, former };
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

function moveTeams(teamIds, confId) {
  const target = state.conferences.find((c) => c.id === confId)?.name ?? "No conference";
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
    if (ids.has(conf)) delete s.placement[team];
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
  node.style.setProperty("--strength", `${Math.abs(fromMiddle) * 100}%`);
  return node;
}

const explanations = new WeakMap(); // element -> what its pop-up says

// Team tiles are created once and moved between conferences, so logos never reload.
// Former teams' logos wait until they are first shown.
const tiles = new Map(
  [...teamById.values()].map((t) => {
    const former = isFormer(t.id);
    const about = former ? "No longer in FBS, so not scored" : `Importance score ${scoreOf(t.id).toFixed(1)}, ranked ${rankOf.get(t.id)} of ${TEAMS.length}`;
    const img = el("img", { alt: "", draggable: false, loading: former ? "lazy" : "eager" });
    img.src = logoUrl(t.id);
    const tile = el(
      "button",
      { type: "button", className: "team", title: `${t.school} ${t.mascot}\n${about}` },
      img,
      el("span", { className: shortName(t).length > 12 ? "name long" : "name", textContent: shortName(t) }),
      el("span", { className: "score", textContent: former ? "–" : scoreOf(t.id).toFixed(1) }),
      el("span", { className: "rank", textContent: former ? "" : `#${rankOf.get(t.id)}` })
    );
    tile.dataset.team = t.id;
    tint(tile, scoreOf(t.id) ?? 50);
    return [t.id, tile];
  })
);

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
  const total = teamIds.reduce((sum, id) => sum + (scoreOf(id) ?? 0), 0);
  const stats = el(
    "div",
    { className: "stats" },
    el("span", { textContent: teamCount(teamIds.length) }),
    el("span", {}, "Average ", el("b", { textContent: average?.toFixed(1) ?? "–" })),
    el("span", {}, "Total ", el("b", { textContent: total.toFixed(1) })),
    pairStats(conf, teamIds)
  );
  const card = el(
    "section",
    { className: "conf" },
    el("div", { className: "conf-head" }, name, move, remove),
    stats,
    el("div", { className: "teams" }, ...teamIds.map((id) => tiles.get(id)))
  );
  card.dataset.conf = conf.id;
  card.setAttribute("aria-label", conf.name);
  return card;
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
      `How often these teams have played each other since 1869. An average of ${HISTORY_HALF} meetings for every pair of teams scores 50, and more brings it closer to 100. Source: CollegeFootballData, which is missing many games from schools' years in lower divisions.`,
      s && `Average: ${s.averageGames.toFixed(1)} meetings per pair. ` +
        (s.mostPlayed.games ? `Most: ${names(s.mostPlayed)}, ${s.mostPlayed.games}. ` : "") +
        `Pairs that have never met: ${s.never} of ${s.pairs}.`),
    stat("Compactness", s?.compactness,
      `How close together the campuses are, in a straight line. An average of ${COMPACT_HALF} miles between every pair of teams scores 50, and closer brings it nearer to 100.`,
      s && `Average: ${Math.round(s.averageMiles).toLocaleString("en-US")} miles apart. Farthest: ${names(s.farthest)}, ${Math.round(s.farthest.miles).toLocaleString("en-US")} miles.`)
  );
}

const teamCount = (n) => `${n} ${n === 1 ? "team" : "teams"}`;

function render() {
  const members = new Map(state.conferences.map((c) => [c.id, []]));
  const unplaced = [];
  // Going through teams best first leaves every group sorted by score, with former teams last.
  for (const t of [...ranked, ...FORMER_TEAMS.filter((f) => state.former.includes(f.id))]) (members.get(state.placement[t.id]) ?? unplaced).push(t.id);

  const scroll = board.scrollTop;
  $("pool-teams").replaceChildren(...unplaced.map((id) => tiles.get(id)));
  board.replaceChildren(...state.conferences.map((c) => conferenceCard(c, members.get(c.id))));
  board.scrollTop = scroll;

  $("pool-size").textContent = teamCount(unplaced.length);
  $("pool-empty").hidden = unplaced.length > 0;
  $("count").value = state.conferences.length;
  $("fewer").disabled = state.conferences.length <= 1;
  $("more").disabled = state.conferences.length >= MAX_CONFERENCES;
  $("undo").disabled = !undoStack.length;
  renderSelection();
  renderSearch();
  renderDetails();
}

function renderSelection() {
  for (const [id, tile] of tiles) tile.setAttribute("aria-pressed", selected.has(id));
  document.body.classList.toggle("has-selection", selected.size > 0);
}

/** The figures behind the viewed team's score. Before a team is chosen, the same rows without figures. */
function renderDetails() {
  const team = teamById.get(viewed);
  const former = team && isFormer(viewed);
  const conference = state.conferences.find((c) => c.id === state.placement[viewed])?.name ?? "No conference";
  const close = el("button", { type: "button", className: "remove", textContent: "×", title: "Close" });
  close.setAttribute("aria-label", "Close school details");
  close.addEventListener("click", () => view(null));

  const head = el("div", { className: "details-head" });
  if (team) {
    head.append(
      el("img", { src: logoUrl(team.id), alt: "" }),
      el("div", {}, el("h2", { textContent: team.school }), el("p", { textContent: team.mascot }), el("p", { textContent: conference })),
      el("div", { className: "overall" }, el("b", { textContent: former ? "–" : scoreOf(team.id).toFixed(1) }), el("span", { textContent: former ? "Left FBS" : `#${rankOf.get(team.id)} of ${TEAMS.length}` })),
      close
    );
  } else {
    head.append(el("div", {}, el("h2", { textContent: "School details" }), el("p", { textContent: "Click a team to see its data." })));
  }

  const rows = PARTS.map((part, i) => {
    const [figure, value, rank, detail] = DETAILS[viewed]?.[i] ?? ["–", 0, null];
    const bar = el("i");
    bar.style.width = `${value}%`;
    const row = el(
      "tr",
      { tabIndex: 0 },
      el("th", { scope: "row", textContent: part.label }),
      el("td", { className: "weight", textContent: `${part.weight}%` }),
      el("td", { textContent: figure }),
      el("td", { className: "value" }, el("span", { className: "bar" }, bar)),
      el("td", { className: "place", textContent: rank ? `#${rank}` : "–" })
    );
    explanations.set(row, {
      title: part.title,
      about: part.about,
      note: detail && `${team.school}: ${detail}`,
      share: `${part.weight}% of the score.` + (former ? ` ${team.school} isn't scored because it has left FBS.` : team ? ` ${team.school} gets ${value} out of 100.` : ""),
    });
    row.setAttribute("aria-describedby", "tip");
    return row;
  });
  const headings = ["Part", "Weight", "Figure", "0–100", "Rank"].map((text) => el("th", { scope: "col", textContent: text }));
  $("details").replaceChildren(head, el("table", {}, el("thead", {}, el("tr", {}, ...headings)), el("tbody", {}, ...rows)));
  document.body.classList.toggle("viewing", Boolean(team));
  hideTip();
}

/** Pop up an element's explanation: beside a row of the details box if there's room, else above or below it. */
function showTip(target) {
  const { title, about, note, share } = explanations.get(target);
  const tip = $("tip");
  tip.replaceChildren(
    el("h3", { textContent: title }),
    el("p", { textContent: about }),
    ...(note ? [el("p", { className: "note", textContent: note })] : []),
    el("p", { className: "share", textContent: share })
  );
  tip.hidden = false;
  const box = target.getBoundingClientRect();
  const { offsetWidth: width, offsetHeight: height } = tip;
  const isRow = target.matches("tr");
  let left = isRow ? (innerWidth - width) / 2 : box.left;
  let top = isRow || box.bottom + 6 + height > innerHeight ? box.top - height - 6 : box.bottom + 6;
  if (isRow && box.right + 24 + width <= innerWidth) {
    left = box.right + 24;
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

const plain = (s) => s.normalize("NFD").replace(/[^\p{L}\p{N}& ]/gu, "").toLowerCase();

/** Hide non-matching teams in the pool; fade them on the board. */
function renderSearch() {
  const query = plain($("search").value.trim());
  for (const t of teamById.values()) {
    const miss = query !== "" && !plain(`${t.school} ${t.mascot} ${t.abbr} ${shortName(t)}`).includes(query);
    const tile = tiles.get(t.id);
    tile.hidden = miss && !state.placement[t.id];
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
$("clear").addEventListener("click", () => change((s) => (s.placement = {}), "All teams removed from conferences"));
// Picking a year resets the board right away, then the menu goes back to saying "Reset to…".
for (const year of [SEASON, ...Object.keys(PAST_SEASONS).map(Number).sort((a, b) => b - a)]) {
  $("reset").append(el("option", { value: year, textContent: year }));
}
$("reset").addEventListener("change", () => {
  const year = Number($("reset").value);
  $("reset").value = "";
  if (!year) return;
  change((s) => Object.assign(s, defaultState(year)), `Reset to ${year} conferences`);
  board.scrollTop = 0;
});
$("search").addEventListener("input", renderSearch);

// Hovering with a mouse, tabbing to an element or tapping it (which focuses it) shows its explanation.
const explained = (e) => {
  const target = e.target.closest("#details tbody tr, .pair-stat");
  return explanations.has(target) ? target : null;
};
for (const pane of [$("details"), board]) {
  pane.addEventListener("pointerover", (e) => {
    if (e.pointerType !== "mouse" || drag?.active) return;
    if (explained(e)) showTip(explained(e));
    else hideTip();
  });
  pane.addEventListener("pointerleave", (e) => e.pointerType === "mouse" && hideTip());
  pane.addEventListener("focusin", (e) => explained(e) && showTip(explained(e)));
  pane.addEventListener("focusout", hideTip);
  pane.addEventListener("scroll", hideTip);
}

render();
