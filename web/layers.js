"use strict";

// The Blueprint view: the same project as floors stacked on top of each other. What lands on which floor, and every line
// between two cards, comes from the code.

let flat = false;  // the Blueprint view is showing; otherwise the Universe
let action = null, step = 0;  // the action being followed, and how far
const LEAN = 26 * Math.PI / 180, ALONG = Math.cos(LEAN), DOWN = Math.sin(LEAN);
const PLATE = { u: 560, v: 390, gap: 310 }, CARD = { u: 156, v: 108 };
const PLACES = [[95, 130], [280, 130], [465, 130], [95, 282], [280, 282], [465, 282]];  // where cards stand on a floor
const TINTS = ["26,160,255", "222,234,248", "255,170,28"];  // the three floors of the logo
const ICONS = {
  screen: "M2 4h20v14H2zM2 8h20M8 22h8M12 18v4",
  code: "M8 6l-6 6 6 6M16 6l6 6-6 6M14 4l-4 16",
  data: "M4 6c0-4 16-4 16 0s-16 4-16 0v12c0 4 16 4 16 0V6M4 12c0 4 16 4 16 0",
};

/** A point on a floor, as a point of the picture. `u` runs up to the right, `v` down to the right. */
const onto = (floor, u, v) => [(u + v) * ALONG, (v - u) * DOWN + floor * PLATE.gap];
const lie = (floor, u, v) => `matrix(${ALONG} ${-DOWN} ${ALONG} ${DOWN} ${onto(floor, u, v).join(" ")})`;

/** Which files and tables stand on which floor, and what joins them. */
function floors(project) {
  const own = (p) => !p.test && !p.aside && !p.path.startsWith("outside:");
  const files = project.parts.filter((p) => p.kind === "file" && own(p));
  const tables = project.parts.filter((p) => p.kind === "table" && own(p));
  const isScreen = (p) => /\.(html?|jinja2?|j2|vue|svelte|jsx|tsx|css|scss)$/i.test(p.name) || /\.[mc]?[jt]s$/i.test(p.name) && /(^|\/)(static|public|templates|components|pages)\//.test(p.path);
  const isCodeFile = (p) => /\.(py|[mc]?[jt]sx?|go|rs|java|kt|cs|c|h|cc|cpp|hpp|rb|php|swift|scala|exs?|dart|lua)$/i.test(p.name);
  const home = (i) => {  // the file or table that a part belongs to
    for (let p = project.parts[i]; p; p = project.parts[p.parent]) if (p.kind === "table" || p.kind === "file") return p;
    return null;
  };
  const joins = new Map(), rank = { confirmed: 0, inferred: 1, possible: 2 };
  for (const l of project.links) {
    const a = home(l.a), b = home(l.b);
    if (!a || !b || a === b || !own(a) || !own(b)) continue;
    const key = `${a.i} ${b.i}`, join = joins.get(key) || joins.set(key, { a, b, n: 0, sure: l.sure }).get(key);
    join.n++;
    if (rank[l.sure] < rank[join.sure]) join.sure = l.sure;
  }
  const all = [...joins.values()];
  // Counted once: looking through every connection each time two cards were compared made large apps stall.
  const tally = { a: new Map(), b: new Map() };
  for (const j of all) for (const end of ["a", "b"]) tally[end].set(j[end], (tally[end].get(j[end]) || 0) + 1);
  const count = (p, end) => tally[end].get(p) || 0;
  const isApp = tables.length > 0 || all.some((j) => isScreen(j.a) !== isScreen(j.b) && (isCodeFile(j.a) || isCodeFile(j.b)));
  let levels;
  if (isApp) {
    levels = [
      { name: "Screens", says: "what people see", icon: "screen", cards: files.filter(isScreen) },
      { name: "Server", says: "the code that answers", icon: "code", cards: files.filter((p) => !isScreen(p) && isCodeFile(p)) },
      { name: "Data", says: "what is kept", icon: "data", cards: tables.length ? tables : files.filter((p) => /\.sql$/i.test(p.name)) },
    ];
    // Scripts that a page loads run in the browser. With no tables and no addresses, there is no server to speak of.
    const pages = files.filter((p) => /\.html?$/i.test(p.name)).map((p) => project.text[p.i] || "").join("\n");
    const loaded = levels[1].cards.filter((p) => pages.includes(`${p.name}"`) || pages.includes(`${p.name}'`)).length;
    if (!tables.length && loaded && levels[1].cards.filter((p) => /\.[mc]?[jt]sx?$/i.test(p.name)).length > levels[1].cards.length * .9 && !project.parts.some((p) => p.kind === "route" && own(p)))
      Object.assign(levels[1], { name: "Logic", says: "the code that runs in the browser" });
  } else {  // no screens or tables to tell floors apart: go by who leans on whom
    const linked = files.filter((p) => isCodeFile(p) && (count(p, "a") || count(p, "b")));
    const leaned = (p) => count(p, "b") / (count(p, "a") + count(p, "b"));
    levels = [
      { name: "Front", says: "mostly uses other files", icon: "code", cards: linked.filter((p) => leaned(p) < .34) },
      { name: "Middle", says: "uses and is used", icon: "code", cards: linked.filter((p) => leaned(p) >= .34 && leaned(p) <= .66) },
      { name: "Foundations", says: "mostly used by others", icon: "code", cards: linked.filter((p) => leaned(p) > .66) },
    ];
    if (!linked.length) levels = [{ name: "Code", says: "no connections found between files", icon: "code", cards: files.filter(isCodeFile) }];
  }
  levels = levels.filter((level) => level.cards.length);
  const page = (p) => (/\.(html?|jinja2?|j2|vue|svelte|jsx|tsx)$/i.test(p.name) ? 1 : 0);
  for (const level of levels) level.cards.sort((x, y) => count(y, "a") + count(y, "b") - count(x, "a") - count(x, "b") || y.used - x.used);
  for (const level of levels) if (level.name === "Screens") level.cards.sort((x, y) => page(y) - page(x));
  return { levels, joins: all, actions: actions(project, levels, home), home };
}

/** What can be followed: a function, who on a screen calls it, and what it reaches, in the order of its code. */
function actions(project, levels, home) {
  const floor = new Map();
  levels.forEach((level, n) => level.cards.forEach((p) => floor.set(p.i, n)));
  const screen = (p) => levels[floor.get(p.i)]?.name === "Screens";
  const found = [];
  // The connections by where they start and end, so each function looks only at its own.
  const from = new Map(), to = new Map();
  project.links.forEach((l, n) => { for (const [map, i] of [[from, l.a], [to, l.b]]) (map.get(i) || map.set(i, []).get(i)).push(n); });
  const touching = (map, f) => {
    const found = [];
    for (let i = f.i; i <= f.last; i++) found.push(...(map.get(i) || []));
    return found.sort((x, y) => x - y).map((n) => project.links[n]);
  };
  for (const f of project.parts) {
    const file = ["function", "method", "route"].includes(f.kind) && !f.test && !f.aside && home(f.i);
    if (!file || !floor.has(file.i) || screen(file)) continue;
    const out = touching(from, f), reached = new Set(out.map((l) => home(l.b)));
    const callers = touching(to, f).filter((l) => screen(home(l.a) || f));
    const caller = callers.find((l) => reached.has(home(l.a))) || callers[0];
    const steps = [], seen = new Set();
    if (caller) steps.push({ part: home(caller.a), card: home(caller.a), how: "from", sure: caller.sure });
    steps.push({ part: f, card: file, how: "answers", sure: "confirmed" });
    for (const l of out.filter((l) => !within(f, l.b)).sort((x, y) => x.line - y.line)) {
      const card = home(l.b), part = project.parts[l.b];
      if (!card || card === file || !floor.has(card.i) || seen.has(part.i) || steps.length > 6) continue;
      seen.add(part.i);
      steps.push({ part, card, how: card.kind === "table" ? "keeps" : screen(card) ? "shows" : "uses", sure: l.sure });
    }
    const floors = new Set(steps.map((s) => floor.get(s.card.i))).size;
    if (steps.length > 1) found.push({ f, file, steps, score: (caller ? 100 : 0) + floors * 10 + steps.length });
  }
  return found.sort((a, b) => b.score - a.score).slice(0, 40);
}

/** One step of an action, in a sentence. */
function telling(s, f) {
  const name = `\`${s.part.name}\``;
  if (s.how === "from") return `It starts on the screen ${name}, which leads to \`${f.name}\`.`;
  if (s.how === "answers") return `${name} in \`${s.card.name}\` does the work. ${first(s.part.says)}`;
  if (s.how === "keeps") return (P.facts[f.i] || []).find(([label, words]) => label === 4 && words.includes(name))?.[1] || `It works with the ${name} table.`;
  if (s.how === "shows") return `It shows the screen ${name}.`;
  return `It uses ${name} from \`${s.card.name}\`. ${first(s.part.says)}`;
}

/** The list of actions, and the step that is showing. */
function follow() {
  const { actions: all } = P.floors, box = $("follow");
  if (!all.length) { box.innerHTML = ""; return; }
  const chosen = all.indexOf(action), s = action?.steps[step];
  box.innerHTML = `<select aria-label="Follow an action"><option value="-1">Follow an action…</option>` +
    all.map((a, n) => `<option value="${n}"${n === chosen ? " selected" : ""}>${esc(a.f.name)} · ${esc(a.file.name)}</option>`).join("") + `</select>` +
    (s ? `<div><small>Step ${step + 1} of ${action.steps.length}${SURE[s.sure] ? ` · ${SURE[s.sure]}` : ""}</small><p>${rich(telling(s, action.f))}</p>` +
      `<button type="button" data-step="${step - 1}"${step ? "" : " disabled"}>Back</button>` +
      `<button type="button" data-step="${step + 1 < action.steps.length ? step + 1 : -1}">${step + 1 < action.steps.length ? "Next" : "Finish"}</button></div>` : "");
}

/** Show a step of the action: the panel opens the part it is about. */
function walk(n) {
  if (n < 0) { action = null; stack(); return; }
  step = n;
  const part = action.steps[n].part;
  if (part === at) stack(); else go(part);
}

/** The fact a card shows about itself: a screen's or a file's web address, or what a table keeps. */
function fact(p) {
  const named = [...p.says.matchAll(/`([^`]+)`/g)].map((m) => m[1]);
  const found = p.kind === "table" ? named : named.filter((n) => n.startsWith("/"));
  if (!found.length) return "";
  let said = found[0], n = 1;
  while (p.kind === "table" && n < found.length && `${said} · ${found[n]}`.length <= 19) said += ` · ${found[n++]}`;
  if (said.length > 20) said = said.slice(0, 19) + "…";
  return found.length > n ? `${said} +${found.length - n}` : said;
}

/** One floor as a panel like the logo's: a thin edge, a tinted face that fills toward the front, and a bright rim. */
function pane(floor, tint) {
  const slab = (drop, more) => `<g transform="translate(0 ${drop})"><rect transform="${lie(floor, 0, 0)}" width="${PLATE.u}" height="${PLATE.v}" rx="40" ${more}/></g>`;
  return slab(6, `fill="rgba(${tint},.18)" stroke="rgba(${tint},.45)"`) +
    slab(0, `fill="url(#panel${floor})"`) +
    slab(0, `class="rim" pathLength="1" stroke="rgb(${tint})" style="--tint:${tint}"`) +
    slab(0, `class="shine" pathLength="1" style="animation-delay:${2 + floor * 1.4}s"`);  // a light that runs round the rim
}

/** The colour of each panel: faint at the back, full at the front. */
function paints(floors) {
  return TINTS.slice(0, floors).map((t, n) => `<linearGradient id="panel${n}" x1="1" y1="0" x2="0" y2="1">` +
    [[0, .09], [.55, .15], [1, .42]].map(([at, much]) => `<stop offset="${at}" stop-color="rgb(${t})" stop-opacity="${much}"/>`).join("") + `</linearGradient>`).join("");
}

/** Draw the floors of the project that is open. */
function stack() {
  if (!flat) return;
  const svg = $("layers"), { levels, joins } = P.floors ||= floors(P);
  if (action && !P.floors.actions.includes(action)) action = null;  // another project is open
  const needed = new Set(action?.steps.map((s) => s.card));
  if (svg.drawn !== P.name) { svg.drawn = P.name; opened = null; cam = null; svg.project = null; }  // another app: start from the whole stack
  if (opened !== null) return board(levels);
  svg.classList.remove("board", "far");
  if (svg.project !== P.name) { svg.project = P.name; svg.classList.add("enter"); setTimeout(() => svg.classList.remove("enter"), 2600); }  // the floors build themselves once
  const shownOn = levels.map((level) => [...level.cards.filter((p) => needed.has(p)), ...level.cards.filter((p) => !needed.has(p))].slice(0, PLACES.length));
  const spots = new Map();
  levels.forEach((level, floor) => shownOn[floor].forEach((p, n) => {
    const [u, v] = PLACES[n], [x, y] = onto(floor, u, v);
    spots.set(p.i, { x, y, floor, p, level });
  }));
  const here = [...spots.values()].find((s) => within(s.p, at.i))?.p.i;
  const out = [];

  for (let floor = levels.length - 1; floor >= 0; floor--) {
    const level = levels[floor], tint = TINTS[floor], name = level.cards.length > PLACES.length ? `${PLACES.length} of ${level.cards.length}` : `${level.cards.length}`;
    out.push(`<g class="floor" data-floor="${floor}" tabindex="0" role="button" aria-label="Open the ${level.name} layer" style="animation-delay:${(levels.length - 1 - floor) * .22}s">` +
      pane(floor, tint) +
      `<text transform="${lie(floor, 30, 42)}" class="title">${level.name}<tspan dx="12">${level.says} · ${name} · open ↗</tspan></text></g>`);
  }

  // At rest, one beam between two floors says how much they have to do with each other. Single lines show on request.
  const floorOf = new Map(levels.flatMap((level, n) => level.cards.map((p) => [p.i, n])));
  for (let floor = 0; !action && floor < levels.length - 1; floor++) {
    const n = joins.filter((j) => [floorOf.get(j.a.i), floorOf.get(j.b.i)].sort().join() === `${floor},${floor + 1}`).length;
    if (!n) continue;
    const [x, y] = onto(floor, 470, PLATE.v), end = y + PLATE.gap - 30, mid = (y + end) / 2 + 8;
    out.push(`<g class="beam"><path id="beam${floor}" pathLength="1" d="M${x} ${y + 6} V${end}"/>` +
      `<circle r="8" cx="${x}" cy="${y + 6}" fill="rgb(${TINTS[floor]})"/><circle r="8" cx="${x}" cy="${end}" fill="rgb(${TINTS[floor + 1]})"/>` +
      (calm ? "" : `<circle r="3" fill="#fff"><animateMotion dur="3.6s" repeatCount="indefinite"><mpath href="#beam${floor}"/></animateMotion></circle>`) +
      `<rect x="${x - 46}" y="${mid - 15}" width="92" height="28" rx="14"/><text x="${x}" y="${mid + 4}" data-count="${n}">${many(n, "link")}</text></g>`);
  }

  const route = [];  // the followed action, as lines from one card to the next
  action?.steps.forEach((s, n) => {
    if (!n) return;
    const before = action.steps[n - 1], from = before.how === "from" ? before.card : action.file;
    if (from !== s.card) route.push({ a: from, b: s.card, sure: s.sure, on: n <= step, now: n === step });
  });
  const shown = action ? route : joins.filter((j) => spots.has(j.a.i) && spots.has(j.b.i)).sort((x, y) => y.n - x.n).slice(0, 40);
  const middle = PLATE.u * ALONG * .9;
  shown.forEach((j, n) => {
    const a = spots.get(j.a.i), b = spots.get(j.b.i);
    const dx = b.x - a.x, dy = b.y - a.y, length = Math.hypot(dx, dy) || 1;
    const bow = a.floor === b.floor ? [-dy / length * 34, dx / length * 34] : [((a.x + b.x) / 2 < middle ? -1 : 1) * (60 + n % 4 * 16), 0];
    const start = [a.x + dx / length * 50, a.y + dy / length * 50], end = [b.x - dx / length * 62, b.y - dy / length * 62];
    const path = `M${start} Q${[(a.x + b.x) / 2 + bow[0], (a.y + b.y) / 2 + bow[1]]} ${end}`;
    const moving = action && j.now;
    out.push(`<g class="join${action ? (j.on ? " lit" : " dim") : ""}" data-a="${j.a.i}" data-b="${j.b.i}"><path id="join${n}" d="${path}" stroke-dasharray="${DASH[j.sure].join(" ")}" marker-end="url(#head)"/>` +
      (!calm && moving ? `<circle r="3.4"><animateMotion dur="3.5s" repeatCount="indefinite"><mpath href="#join${n}"/></animateMotion></circle>` : "") + `</g>`);
  });

  for (const { p, floor, level } of spots.values()) {
    const [u, v] = PLACES[shownOn[floor].indexOf(p)], tint = TINTS[floor], inside = p.kids.length;
    const name = p.name.length > 17 ? p.name.slice(0, 16) + "…" : p.name;
    const note = fact(p) || (p.kind === "table" ? "table" : inside ? many(inside, "part") : p.end ? many(p.end, "line") : "file");
    const numbers = action ? action.steps.flatMap((s, n) => (s.card === p ? [n + 1] : [])) : [];
    const state = !action ? (p.i === here ? " on" : "") : action.steps[step].card === p ? " on" : numbers.length ? "" : " dim";
    out.push(`<g class="card${state}" data-floor="${floor}" data-part="${p.i}" tabindex="0" role="button" aria-label="${esc(p.name)}" style="--tint:${tint};animation-delay:${.5 + (levels.length - 1 - floor) * .22 + shownOn[floor].indexOf(p) * .07}s">` +
      `<g class="rise">` +
      `<g transform="${lie(floor, u - CARD.u / 2, v - CARD.v / 2)}"><rect class="face" width="${CARD.u}" height="${CARD.v}" rx="18"/>` +
      `<path transform="translate(${CARD.u / 2 - 17} 14) scale(1.4)" d="${ICONS[p.kind === "table" ? "data" : level.icon]}"/>` +
      `<text x="${CARD.u / 2}" y="73">${esc(name)}</text><text x="${CARD.u / 2}" y="92" class="note">${esc(note)}</text>` +
      (numbers.length ? `<rect class="badge" x="4" y="4" width="${17 + String(numbers).length * 8}" height="25" rx="12"/><text x="${12.5 + String(numbers).length * 4}" y="21" class="number">${numbers.join(",")}</text>` : "") + `</g></g></g>`);
  }

  const low = (levels.length - 1) * PLATE.gap, wide = (PLATE.u + PLATE.v) * ALONG;
  svg.innerHTML = `<defs><marker id="head" viewBox="0 0 8 8" refX="6" refY="4" markerWidth="7" markerHeight="7" orient="auto"><path d="M1 1l6 3-6 3z"/></marker>${paints(levels.length)}</defs>` + out.join("");
  if (!cam) settle_({ x: -30, y: -PLATE.u * DOWN - 20, w: wide + 60, h: low + (PLATE.u + PLATE.v) * DOWN + 40 }); else look_(cam);
  if (still) svg.pauseAnimations(); else svg.unpauseAnimations();
  if (!calm && svg.classList.contains("enter")) svg.querySelectorAll("[data-count]").forEach(countUp);
  $("layers").classList.toggle("focus", !!action);
  if (!action) lift(here);
  follow();
}

/** A number of links that runs up to its value as the floors arrive. */
function countUp(text) {
  const to = +text.dataset.count, start = performance.now() + 700;
  const tick_ = (now) => {
    const t = Math.max(0, Math.min(1, (now - start) / 900));
    text.textContent = many(Math.round(to * (1 - (1 - t) ** 3)), "link");
    if (t < 1 && text.isConnected) requestAnimationFrame(tick_);
  };
  tick_(performance.now());
}

/** Bring out what one card is connected to, and let the rest step back. */
function lift(i) {
  if (action) return;  // the followed action stays lit
  const near = new Set([i]);
  $("layers").classList.toggle("focus", i !== undefined);
  for (const g of $("layers").querySelectorAll(".join")) {
    const mine = +g.dataset.a === i || +g.dataset.b === i;
    if (mine) { near.add(+g.dataset.a); near.add(+g.dataset.b); }
    g.classList.toggle("lit", mine);
    g.classList.toggle("dim", i !== undefined && !mine);
  }
  for (const g of $("layers").querySelectorAll(".card")) g.classList.toggle("dim", i !== undefined && !near.has(+g.dataset.part));
}

function showView(name) {
  flat = name === "blueprint";
  $("film").classList.toggle("flat", flat);
  $("layers").toggleAttribute("hidden", !flat);
  $("follow").hidden = !flat;
  $("overview").hidden = name !== "overview";
  overview();
  if (flat) { $("layers").project = null; opened = null; cam = null; }
  document.querySelectorAll("#views button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.view === name));
  $("hint").hidden = true;
  if (flat) stack(); else { over = null; draw(); tick(); }
}

document.addEventListener("click", (e) => {
  const view = e.target.closest("[data-view]"), card = e.target.closest("#layers .card");
  const turn = e.target.closest("[data-step]");
  if (turn) walk(+turn.dataset.step);
  else if (view) showView(view.dataset.view);
  else if (card) { action = null; $("hint").hidden = true; const part = P.parts[card.dataset.part]; if (part === at) stack(); else go(part); }
  else if (e.target.id === "still" && flat) { $("film").classList.toggle("halt", still); if (still) $("layers").pauseAnimations(); else $("layers").unpauseAnimations(); }
});
document.addEventListener("change", (e) => {
  if (!e.target.closest("#follow")) return;
  action = P.floors.actions[e.target.value] || null;
  cam = null;
  if (action) walk(0); else stack();
});
document.addEventListener("keydown", (e) => {
  const card = e.target.closest?.("#layers .card");
  if (card && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); go(P.parts[card.dataset.part]); }
});
document.addEventListener("pointerover", (e) => {
  const card = flat && e.target.closest("#layers .card");
  if (!card) return;
  const p = P.parts[card.dataset.part], box = $("hint"), room = $("film").getBoundingClientRect(), spot = card.getBoundingClientRect();
  lift(p.i);
  box.innerHTML = `<b>${esc(p.name)}</b>${rich(first(p.says))}`;
  box.hidden = false;
  box.style.left = Math.max(8, Math.min(spot.right - room.left, room.width - box.offsetWidth - 8)) + "px";
  box.style.top = Math.max(8, Math.min(spot.bottom - room.top, room.height - box.offsetHeight - 40)) + "px";
});
document.addEventListener("pointerout", (e) => {
  const card = flat && e.target.closest("#layers .card");
  if (!card || card.contains(e.relatedTarget)) return;
  $("hint").hidden = true;
  lift(+$("layers").querySelector(".card.on")?.dataset.part || undefined);
});
