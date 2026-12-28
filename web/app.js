"use strict";

const $ = (id) => document.getElementById(id);
const esc = (text) => String(text).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const rich = (text) => esc(text).replace(/`([^`]+)`/g, "<code>$1</code>");
const first = (text) => text.split(/(?<=[.!?])\s+(?=[A-Z`"'(“])/)[0];
const many = (n, one, more = one + "s") => `${n.toLocaleString("en")} ${n === 1 ? one : more}`;
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
const { projects: DATA, words: WORDS } = window.BLUEPRINT;
const BONE = "214,226,242", USES = "245,158,11", USED = "96,165,250";
const SANS = 'Inter, -apple-system, "Segoe UI", system-ui, sans-serif', MONO = '"JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace';
const FROM = { authors: "In the words of its authors", name: "Worked out from its name", links: "Worked out from the code", custom: "From the package's own description", none: "" };
const SOURCES = Object.keys(FROM);
const SURE = { confirmed: "", inferred: "likely", possible: "only the name matches" };
const FACTS = ["Takes", "Gives back", "Stops with", "Changes", "Reaches out"];
const DASH = { confirmed: [], inferred: [7, 5], possible: [2, 5] };
const MEANS = {
  class: "Class: a plan for making objects that hold data and know how to do things.",
  type: "Type: describes the shape of some data, and what can be done with it.",
  function: "Function: a named set of steps that other code can run.",
  method: (p) => `Method: a function that belongs to \`${P.parts[p.parent].name}\`.`,
  variable: "Value: a name that holds something for other code to read.",
  test: "Check: runs the code and makes sure the result is right.",
  route: "Route: a web address, and the code that answers it.",
  table: "Table: rows of the same kind of data, kept in the database.",
  service: "Service: a program that runs next to the others.",
  package: "Package: code written by others and installed separately.",
  address: "Outside service: something this project talks to over the internet.",
  outside: "Everything the project needs from elsewhere",
};
const KEYWORDS = /^(?:def|class|return|if|elif|else|for|while|in|not|and|or|is|import|from|as|with|try|except|finally|raise|yield|lambda|async|await|pass|break|continue|global|None|True|False|self|function|const|let|var|new|this|typeof|throw|catch|switch|case|default|export|extends|null|undefined|true|false|func|type|struct|interface|package|range|defer|go|chan|map|nil|make|public|private|static|void|int|string|bool|fn|impl|use|mod|pub|match|enum|trait)$/;

// --- the project: one tree of parts, and the links between them ----------------------------------

function read(data) {
  const parts = data.parts.map(([parent, kind, name, line, end, says, from, test], i) => ({ i, parent, kind, name, line, end, says, from: SOURCES[from], test, kids: [], last: i, dx: 0, dy: 0, breath: 0, gap: 0, heat: 0, hot: 0 }));
  const ids = new Map();
  for (const p of parts) {
    const up = parts[p.parent];
    p.file = up && (up.kind === "file" ? up : up.file) || null;  // the file a part of the code lives in
    p.path = !up ? "" : up.kind === "outside" ? "outside:" + p.name : p.kind === "outside" ? "outside:" : up.path && !p.file ? `${up.path}/${p.name}` : p.name;
    p.id = !p.file ? p.path : `${up === p.file ? up.id + "::" : up.id + "."}${p.name}`;
    p.aside = /(^|\/)(docs?|examples?|samples|demos?|bench\w*)\//.test((p.file || p).path + "/") ? 1 : 0;
    if (ids.has(p.id)) p.id += `@${p.line}`;
    ids.set(p.id, p);
    up?.kids.push(p);
    p.depth = up ? up.depth + 1 : 0;
  }
  for (const p of [...parts].reverse()) if (p.parent >= 0) parts[p.parent].last = Math.max(parts[p.parent].last, p.last);
  const links = data.links.map(([a, b, line, rule]) => ({ a, b, line, kind: data.rules[rule][0], sure: data.rules[rule][1], why: data.rules[rule][2] }));
  const project = { ...data, parts, links, ids, root: parts[0], lines: new Map(), out: new Map() };
  for (const l of links) (project.out.get(l.a) || project.out.set(l.a, []).get(l.a)).push(l);
  for (const p of parts) p.used = 0;
  const seen = new Set();
  for (const { a, b } of links) {  // how many files use each part: this is what makes it glow
    const user = (parts[a].file || parts[a]).i;
    for (let p = parts[b]; p && !(p.i <= a && a <= p.last); p = parts[p.parent]) {
      if (!seen.has(p.i * 1e5 + user)) { seen.add(p.i * 1e5 + user); p.used++; }
    }
  }
  const outside = parts.find((p) => p.kind === "outside");
  if (outside) project.root.last = outside.i - 1;  // what lies outside belongs to the map, not to the project
  arrange(project.root);
  return project;
}

const isCode = (p) => !!p.file;
/** What the lines of a file do, in words. */
function wordsOf(p) {
  const file = p.file || p, [words, lines] = P.said;
  if (!file.told) { file.told = new Map(); const all = lines[file.i] || []; for (let i = 0; i < all.length; i += 2) file.told.set(all[i], words[all[i + 1]]); }
  return file.told;
}
const codeOf = (p) => (isCode(p) ? textOf(p).slice(p.line - 1, p.end) : textOf(p));
const within = (p, i) => p.i <= i && i <= p.last;
const textOf = (p) => {
  const file = p.file || p;
  if (!P.lines.has(file.i)) P.lines.set(file.i, P.text[file.i]?.split("\n") || []);
  return P.lines.get(file.i);
};
const leaf = (p) => !p.kids.length || ["function", "method", "route"].includes(p.kind) || p.kind === "test" && !p.kids.some((k) => k.kind === "test");

/** What a part uses, or what uses it. Code is matched to code, files to files, and big folders to folders. */
function around(p, way) {
  const [mine, other] = way === "uses" ? ["a", "b"] : ["b", "a"];
  const found = new Map();
  const collect = (unit) => {
    found.clear();
    for (const link of P.links) {
      if (!within(p, link[mine]) || within(p, link[other])) continue;
      const to = unit(P.parts[link[other]]);
      if (!to || within(to, p.i)) continue;
      const entry = found.get(to.i) || found.set(to.i, { p: to, links: [], line: link.line }).get(to.i);
      entry.links.push(link);
      entry.line = Math.min(entry.line, link.line);
    }
  };
  if (isCode(p)) collect((to) => to);
  else {
    collect((to) => to.file || to);
    if (["project", "folder", "file"].includes(p.kind) && [...found.values()].filter((e) => !e.p.test && e.p.kind === "file").length > 14) collect((to) => {  // too many files to follow: step back to their folders
      to = to.file || to;
      if (to.path.startsWith("outside:")) return to;
      while (to.parent > 0 && !within(P.parts[to.parent], p.i)) to = P.parts[to.parent];
      return to;
    });
  }
  const list = [...found.values()];
  const files = new Set(list.filter((e) => e.p.file).map((e) => e.p.file.i));
  const rank = { confirmed: 0, inferred: 1, possible: 2 };
  for (const e of list) e.sure = e.links.map((l) => l.sure).sort((x, y) => rank[x] - rank[y])[0];
  return list
    .filter((e) => !(isCode(p) && e.p.kind === "file" && files.has(e.p.i)))  // the part itself says more than its file
    .sort(way === "uses" && leaf(p) && isCode(p) ? (x, y) => x.line - y.line : (x, y) => x.p.test - y.p.test || x.p.aside - y.p.aside || y.links.length - x.links.length);
}

// --- arranging the map: circles inside circles, packed tight ---------------------------------------

function arrange(p) {
  const kids = p.kids.filter((k) => k.kind !== "outside");
  p.kids.forEach(arrange);
  const lines = Math.max(1, p.end - p.line + 1);
  if (!kids.length) { p.r = isCode(p) ? 2.5 + Math.sqrt(lines) * 0.9 : p.parent >= 0 && p.path.startsWith("outside:") ? 9 : 5 + Math.sqrt(Math.min(lines, 400)) * 0.35; return; }
  const pad = isCode(p) ? 1.2 : p.kind === "file" ? 2 : 5;
  const order = [...kids].sort((x, y) => y.r - x.r);
  for (const k of order) k.r += pad;
  pack(order);
  let x = 0, y = 0, r = 0;
  for (let i = 1; i < 400; i++) {  // walk to the middle of the smallest circle around them all
    const far = order.reduce((best, k) => { const d = Math.hypot(k.x - x, k.y - y) + k.r; return d > best.d ? { d, k } : best; }, { d: -1 });
    x += (far.k.x - x) / (i + 1); y += (far.k.y - y) / (i + 1);
  }
  for (const k of order) r = Math.max(r, Math.hypot(k.x - x, k.y - y) + k.r);
  for (const k of order) { k.x -= x; k.y -= y; k.r -= pad; k.gap = pad; }
  p.r = Math.max(r + pad, isCode(p) ? 2.5 + Math.sqrt(lines) * 0.9 : 0);
  if (p.parent < 0) {
    const out = p.kids.find((k) => k.kind === "outside");
    p.x = p.y = 0;
    if (out) { out.x = p.r + out.r + 60; out.y = 0; }
    const settle = (q) => { for (const k of q.kids) { k.x += q.x; k.y += q.y; settle(k); } };
    settle(p);
  }
}

/** Front-chain packing (Wang and others, 2006): every new circle touches two that are already placed. */
function pack(c) {
  const put = (b, a, c) => {
    const dx = b.x - a.x, dy = b.y - a.y, d = dx * dx + dy * dy, a2 = (a.r + c.r) ** 2, b2 = (b.r + c.r) ** 2;
    if (!d) { c.x = a.x + c.r; c.y = a.y; return; }
    const [p, s, near, far] = a2 > b2 ? [b, -1, b2, a2] : [a, 1, a2, b2];
    const x = (d + near - far) / (2 * d), y = Math.sqrt(Math.max(0, near / d - x * x));
    c.x = p.x + s * x * dx - y * dy; c.y = p.y + s * x * dy + y * dx;
  };
  const hit = (a, b) => { const r = a.r + b.r - 1e-6; return r > 0 && r * r > (b.x - a.x) ** 2 + (b.y - a.y) ** 2; };
  const node = (o) => ({ o, next: null, prev: null });
  const score = ({ o: a, next: { o: b } }) => { const s = a.r + b.r; return ((a.x * b.r + b.x * a.r) / s) ** 2 + ((a.y * b.r + b.y * a.r) / s) ** 2; };
  c[0].x = c[0].y = 0;
  if (c.length === 1) return;
  c[0].x = -c[1].r; c[1].x = c[0].r; c[1].y = 0;
  if (c.length === 2) return;
  put(c[1], c[0], c[2]);
  let a = node(c[0]), b = node(c[1]), n = node(c[2]);
  a.next = n.prev = b; b.next = a.prev = n; n.next = b.prev = a;
  pack: for (let i = 3; i < c.length; i++) {
    put(a.o, b.o, c[i]);
    n = node(c[i]);
    let j = b.next, k = a.prev, sj = b.o.r, sk = a.o.r;
    do {
      if (sj <= sk) { if (hit(j.o, n.o)) { b = j; a.next = b; b.prev = a; i--; continue pack; } sj += j.o.r; j = j.next; }
      else { if (hit(k.o, n.o)) { a = k; a.next = b; b.prev = a; i--; continue pack; } sk += k.o.r; k = k.prev; }
    } while (j !== k.next);
    n.prev = a; n.next = b; a.next = b.prev = b = n;
    let best = score(a), walk = n;
    while ((walk = walk.next) !== b) { const s = score(walk); if (s < best) { a = walk; best = s; } }
    b = a.next;
  }
}

// --- the map -------------------------------------------------------------------------------------

const canvas = $("map"), ctx = canvas.getContext("2d");
const view = { x: 0, y: 0, k: 1, cx: 0, cy: 0 };
let P, at, W = 0, H = 0, docks = [], inner = [], steps = [], over = null, flight = null, grown = 1, ticking = false;
let free = true, drag = null, glide = null, zoom = null, moved = 0, focus = null;  // `free` until the tour starts: see `settle`

const sx = (x) => (x - view.x) * view.k + view.cx, sy = (y) => (y - view.y) * view.k + view.cy;
const spot = (p) => ({ x: sx(p.x + p.dx - anchor.x), y: sy(p.y + p.dy - anchor.y), r: (p.r + (p === at ? 0 : p.breath)) * view.k });

/** Too narrow for a list on each side of the map; the panel still gives both. */
const tight = () => W < 640;

/** Where the camera rests to look at a part, with room for its neighbours on both sides. */
function frame(p) {
  const left = !tight() && docks.some((d) => d.side < 0) ? 230 : 30, right = !tight() && docks.some((d) => d.side > 0) ? 230 : 30;
  const r = Math.min((W - left - right) / 2 - 40, H / 2 - 64, !leaf(p) ? 1e9 : textOf(p).length ? 190 : 110);
  return { x: p.x, y: p.y, k: Math.max(r, 60) / p.r, cx: left + (W - left - right) / 2, cy: H / 2 };
}

/** The smooth way to fly between two places: out, across and in (van Wijk and Nuij, 2003). */
function course(from, to) {
  const w0 = 1 / from.k, w1 = 1 / to.k, dx = to.x - from.x, dy = to.y - from.y, d = Math.hypot(dx, dy) / 700;
  const slide = (t, [x, y, w]) => ({ x, y, k: 1 / w, cx: from.cx + (to.cx - from.cx) * t, cy: from.cy + (to.cy - from.cy) * t });
  if (d < 1e-9 * w0) return { length: Math.abs(Math.log(w1 / w0)), at: (t) => slide(t, [from.x + dx * t, from.y + dy * t, w0 * (w1 / w0) ** t]) };
  const bend = (w, sign) => { const b = (w1 * w1 - w0 * w0 + sign * 4 * d * d) / (4 * w * d); return Math.log(Math.sqrt(b * b + 1) - b); };
  const r0 = bend(w0, 1), r1 = bend(w1, -1), S = (r1 - r0) / Math.SQRT2;
  return { length: Math.abs(S), at: (t) => {
    const s = Math.SQRT2 * t * S + r0, u = w0 / (2 * d) * (Math.cosh(r0) * Math.tanh(s) - Math.sinh(r0));
    return slide(t, [from.x + u * dx, from.y + u * dy, w0 * Math.cosh(r0) / Math.cosh(s)]);
  } };
}

/** Open a part. The camera flies there, or `jump`s, or stays `here` when someone moved the map there by hand. */
function look(p, jump, here) {
  const uses = around(p, "uses"), users = around(p, "used"), real = users.filter((e) => !e.p.test || p.test), checks = users.length - real.length;
  const dock = (list, side, most) => list.slice(0, most).map((e, i, all) => ({ ...e, side, n: i, of: all.length, x: 0, y: 0 }));
  steps = leaf(p) && isCode(p) ? uses : [];
  docks = [...dock(real, -1, 12), ...dock(uses, 1, 12)];
  inner = [];
  if (!leaf(p)) {  // how the parts inside work together
    const kid = (i) => p.kids.find((k) => within(k, i)), pairs = new Map();
    for (const link of P.links) {
      if (!within(p, link.a) || !within(p, link.b)) continue;
      const a = kid(link.a), b = kid(link.b);
      if (!a || !b || a === b || b.kind === "outside") continue;
      const key = a.i * 1e5 + b.i, pair = pairs.get(key) || pairs.set(key, { a, b, n: 0, sure: link.sure }).get(key);
      pair.n++;
      if (link.sure === "confirmed" || pair.sure === "possible") pair.sure = link.sure;
    }
    inner = [...pairs.values()].sort((x, y) => y.n - x.n).slice(0, 90);
  }
  $("left").textContent = real.length ? `Used by${real.length > 12 ? ` (12 of ${real.length})` : ""}` : checks ? `Used only by ${many(checks, "check")}` : "";
  $("right").textContent = uses.length ? `${p.i ? "Uses" : "Uses from outside"}${uses.length > 12 ? ` (12 of ${uses.length})` : ""}` : "";
  const to = frame(p);
  over = null; $("hint").hidden = true;
  enliven(p, jump);
  if (jump || calm || document.hidden) { if (!here) Object.assign(view, to); flight = null; grown = 1; draw(); tick(); return; }
  const path = here ? { at: () => null } : course({ ...view }, to);
  flight = { path, here, start: performance.now(), time: here ? 450 : Math.min(1100, 380 + path.length * 170) };
  scene = clock + flight.time + 250;
  tick();
}

function tick() {
  if (ticking) return;
  ticking = true;
  requestAnimationFrame((now) => {
    ticking = false;
    if (flight) {
      const t = Math.min(1, Math.max(0, (now - flight.start) / flight.time)), ease = t < .5 ? 4 * t ** 3 : 1 - (2 - 2 * t) ** 3 / 2;
      Object.assign(view, flight.path.at(ease));
      grown = ease;
      if (t === 1) flight = null;
    }
    const passed = Math.min(50, now - before);
    before = now;
    vigor += ((still ? 0 : 1) - vigor) * Math.min(1, passed / 260);
    if (still && vigor < .01) vigor = 0;
    clock += passed * vigor;
    if (zoom || glide) wander(passed);
    if (focus && (zoom ? diving() : !glide && !drag && now - moved > 140)) settle();
    if (flight || zoom || glide || !vigor || now - drawn > cost * 2) {  // drawing never takes more than about a third of the time, however big the project is
      const start = performance.now();
      draw();
      cost += (performance.now() - start - cost) * .1;
      drawn = now;
    }
    if (flight || vigor || focus) tick();
  });
}

// --- exploring freely -----------------------------------------------------------------------------

/** The map was moved by hand. From now on the explanation follows it. */
function roam(x = W / 2, y = H / 2) {
  if (flight && !flight.here) { flight = null; grown = 1; }
  moved = performance.now(); focus = { x, y };
  over = null; $("hint").hidden = true;
  tick();
}

/** The smallest part at a point of the screen, of those that `fits` lets through. */
function under(x, y, fits = () => true) {
  let p = P.root;
  const hit = (k) => { const s = spot(k); return (k.kind !== "outside" || at.i) && Math.hypot(x - s.x, y - s.y) < s.r && fits(k, s.r); };
  for (let k; !leaf(p) && (k = p.kids.find(hit));) p = k;
  return p;
}

/** The circle nearest to a point between circles, and how far away its edge is. */
const nearby = (p, x, y) => p.kids.filter((k) => k.kind !== "outside").map((k) => { const s = spot(k), far = Math.hypot(s.x - x, s.y - y); return { gap: far - s.r, x: (s.x - x) / far, y: (s.y - y) / far }; })
  .reduce((best, k) => (k.gap < best.gap ? k : best), { gap: 1e9 });

/** The zoom at which the lines of a part stand far enough apart to read them, with their words in between. */
const closeUp = (p) => Math.max(H * .6, 38 * Math.max(19, (p.rows ||= codeOf(p).filter((t) => t.trim()).length) / 1.4)) / p.r;

/** How far a zoom can go before there is nothing left to see: a part fills the screen, or the nearest one leaves it. */
function closest(x, y) {
  const p = under(x, y);
  return leaf(p) ? closeUp(p) : view.k * H * .3 / Math.max(1e-3, nearby(p, x, y).gap);
}

/** The middle of the screen never leaves the project. */
function keep() {
  const { x, y, r } = spot(P.root), far = Math.hypot(x - W / 2, y - H / 2), over = 1 - Math.max(r, H * .42) / far;
  if (over > 0) { view.cx -= (x - W / 2) * over; view.cy -= (y - H / 2) * over; }
  if (!leaf(at)) return;
  const s = spot(at), page = sheetOf(at, s.x, s.y, s.r), pull = page.high ? Math.min(1, Math.max(0, page.high / 16 - .7)) : 0;
  if (pull) {  // code that is being read stays on the screen
    const room = Math.max(60, (W - Math.max(page.width, 620)) / 2);
    let left = Math.min(Math.max(page.left, Math.min(room, W - 60 - page.full)), room);
    if (zoom?.left > 0) left += (room - left) * .25;  // coming closer ends at the start of the lines
    view.cx += (left - page.left) * pull;
    view.cy += (Math.min(page.top, H * .4) - page.top + Math.max(page.bottom, H * .6) - page.bottom) * pull;
  }
}

/** One step of a zoom or a glide, both of which slow down softly. The project never leaves the screen. */
function wander(passed) {
  if (zoom) {
    const part = calm || Math.abs(zoom.left) < .004 ? zoom.left : zoom.left * (1 - Math.exp(-passed / 60));
    const least = Math.min(view.k, 110 / P.root.r), most = part > 0 ? Math.max(view.k, closest(zoom.x, zoom.y)) : 1e9;
    const k = Math.min(most, Math.max(least, view.k * Math.exp(part)));
    view.cx = zoom.x - (zoom.x - view.cx) * k / view.k; view.cy = zoom.y - (zoom.y - view.cy) * k / view.k; view.k = k;
    zoom.left -= part;
    if (!zoom.left) zoom = null;
  }
  if (glide) {
    view.cx += glide.x * passed; view.cy += glide.y * passed;
    const slow = Math.exp(-passed / 190);
    glide.x *= slow; glide.y *= slow;
    if (calm || Math.hypot(glide.x, glide.y) < .015) glide = null;
  }
  keep();
}

/** Going fast into something small: open it on the way, so that its code is there on arrival. */
const diving = () => { const p = zoom.left > 0 && under(focus.x, focus.y); return p && p !== at && leaf(p) && spot(p).r > 170; };

/** The map came to rest: open the smallest part that is large on the screen there, without moving the camera. */
function settle() {
  const p = under(focus.x, focus.y, (k, r) => r > (leaf(k) ? 100 : Math.min(W, H) * .25) * (within(k, at.i) ? .75 : 1));
  focus = null;
  const alone = under(W / 2, H / 2), near = !leaf(alone) && nearby(alone, W / 2, H / 2), pull = near ? near.gap - H * .33 : 0;
  if (pull > 0) {  // nothing in sight: drift to the nearest circle
    if (calm) { view.cx -= near.x * pull; view.cy -= near.y * pull; } else glide = { x: -near.x * pull / 190, y: -near.y * pull / 190 };
    focus = { x: W / 2, y: H / 2 };
  }
  if (p === at) return;
  at = p;
  history.replaceState(null, "", address(p));
  open(false, true);
}

/** End a flight at once, so a click never lands on something still moving. */
function land() {
  if (!flight) return;
  Object.assign(view, flight.path.at(1));
  flight = null; grown = 1;
  draw();
}

function circle(x, y, r, fill, stroke, width = 1) {
  ctx.beginPath(); ctx.arc(x, y, r, 0, 7);
  if (fill) { ctx.fillStyle = fill; ctx.fill(); }
  if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = width; ctx.stroke(); }
}

/** A curve is eight numbers: where it starts, the two points that pull on it, and where it ends. */
const sway = (x0, y0, x1, y1) => [x0, y0, (x0 + x1) / 2, y0, (x0 + x1) / 2, y1, x1, y1];

/** The curve between two circles on the map, from edge to edge. */
function arc(from, to) {
  const angle = Math.atan2(to.y - from.y, to.x - from.x), c = Math.cos(angle), s = Math.sin(angle);
  const x0 = from.x + c * from.r * .5, y0 = from.y + s * from.r * .5, x1 = to.x - c * to.r * .5, y1 = to.y - s * to.r * .5;
  const mx = (from.x + to.x) / 2 - (to.y - from.y) * .16, my = (from.y + to.y) / 2 + (to.x - from.x) * .16;
  return [x0, y0, x0 + (mx - x0) * 2 / 3, y0 + (my - y0) * 2 / 3, x1 + (mx - x1) * 2 / 3, y1 + (my - y1) * 2 / 3, x1, y1];
}

function wire(path, color, alpha, sure, width = 1.4) {
  ctx.setLineDash(DASH[sure]);
  ctx.strokeStyle = `rgba(${color},${alpha})`; ctx.lineWidth = width;
  ctx.beginPath(); ctx.moveTo(path[0], path[1]); ctx.bezierCurveTo(...path.slice(2)); ctx.stroke();
  ctx.setLineDash([]);
}

// --- life: every movement stands for something real in the code -------------------------------------
//
// Circles drift inside the room the packing left them, so they never touch. A light that travels goes along a connection
// that exists, from the part that uses to the part it uses, and then on along one of that part's own connections. In an
// open function the reading light goes down its lines, and each step fires when the light gets there.

const anchor = { x: 0, y: 0 }, hold = { x: 0, y: 0 }, lamp = { x: 0, y: 0, tx: 0, ty: 0, a: 0, on: 0 };
let clock = 0, before = 0, drawn = 0, cost = 4, vigor = calm ? 0 : 1, still = calm, birth = -1, scene = 0;
let sparks = [], traffic = [], nextSpark = 0, firing = null;

/** Get a newly opened part ready: which connections carry light here. */
function enliven(p, jump) {
  Object.assign(hold, jump ? { x: p.dx, y: p.dy } : anchor);
  sparks = []; nextSpark = clock + 900; scene = clock + 500; firing = null;
  traffic = leaf(p) ? [] : P.links.filter((l) => within(p, l.a) && within(p, l.b));
  birth = jump && !calm && !leaf(p) ? clock : -1;
}

function live() {
  if (!calm) for (const p of P.parts) {
    const up = P.parts[p.parent];
    if (!up) continue;
    const s = clock * (.00032 + p.i % 7 * .00004);
    p.dx = up.dx + p.gap * .17 * Math.sin(s + p.i * 2.4);
    p.dy = up.dy + p.gap * .17 * Math.sin(s * .83 + p.i * 4.1);
    p.breath = p.gap * .06 * Math.sin(s * 1.9 + p.i);
  }
  const g = flight ? grown : 1;  // the open part stays put, and everything else moves around it
  anchor.x = hold.x + (at.dx - hold.x) * g; anchor.y = hold.y + (at.dy - hold.y) * g;
  lamp.x += (lamp.tx - lamp.x) * .16; lamp.y += (lamp.ty - lamp.y) * .16; lamp.a += (lamp.on - lamp.a) * .08;
  if (birth >= 0 && clock - birth > 3200) birth = -1;
}

/** Circles fade in from the outside in: folders, then files, then what is inside them. */
const rise = (p) => 1 - (1 - Math.min(1, Math.max(0, (clock - birth - p.depth * 140) / 900))) ** 3;

const heat = (p, much = 1) => { p.hot = clock; p.heat = much; if (p.file) { p.file.hot = clock; p.file.heat = Math.max(.4 * much, 0); } };
const FADE = 1100;
const warmth = (p) => (p.heat ? p.heat * Math.min(1, (clock - p.hot) / 260) * Math.exp((p.hot - clock) / FADE) : 0);

const glows = Object.fromEntries([BONE, USES, USED].map((color) => {
  const c = document.createElement("canvas"), g = c.getContext("2d");
  c.width = c.height = 96;
  const shade = g.createRadialGradient(48, 48, 0, 48, 48, 48);
  shade.addColorStop(0, `rgba(${color},.9)`); shade.addColorStop(.25, `rgba(${color},.34)`); shade.addColorStop(.6, `rgba(${color},.08)`); shade.addColorStop(1, `rgba(${color},0)`);
  g.fillStyle = shade; g.fillRect(0, 0, 96, 96);
  return [color, c];
}));
function bloom(x, y, r, color, alpha) {
  if (alpha < .01) return;
  ctx.globalCompositeOperation = "lighter"; ctx.globalAlpha = Math.min(1, alpha);
  ctx.drawImage(glows[color], x - r, y - r, r * 2, r * 2);
  ctx.globalAlpha = 1; ctx.globalCompositeOperation = "source-over";
}

const along = (c, t) => { const u = 1 - t, a = u * u * u, b = 3 * u * u * t, d = 3 * u * t * t, e = t * t * t; return [a * c[0] + b * c[2] + d * c[4] + e * c[6], a * c[1] + b * c[3] + d * c[5] + e * c[7]]; };

/** A light on its way along a curve, with a tail that fades behind it. */
function comet(path, t, color, alpha = 1) {
  const go = t < .5 ? 2 * t * t : 1 - 2 * (1 - t) ** 2, tail = .26 * Math.sin(Math.PI * t) + .02;
  alpha *= .6 * Math.sin(Math.PI * t) ** .6;
  let [x, y] = along(path, Math.max(0, go - tail));
  ctx.lineCap = "round";
  for (let n = 1; n <= 10; n++) {
    const [nx, ny] = along(path, Math.max(0, go - tail * (1 - n / 10)));
    ctx.strokeStyle = `rgba(${color},${alpha * (n / 10) ** 2 * .9})`; ctx.lineWidth = .8 + n * .07;
    ctx.beginPath(); ctx.moveTo(x, y); ctx.lineTo(nx, ny); ctx.stroke();
    x = nx; y = ny;
  }
  ctx.lineCap = "butt";
  bloom(x, y, 9, color, alpha * .6);
}

/** The smallest circle around a part that is big enough to see. */
const eye = (i) => { let p = P.parts[i]; while (p !== at && p.r * view.k < 2.4 && p.parent >= 0) p = P.parts[p.parent]; return p; };
function fire(link, hops, wait = 0) {
  const a = eye(link.a), b = eye(link.b);
  if (a !== b && !within(a, b.i) && !within(b, a.i)) sparks.push({ a, b, to: link.b, sure: link.sure, hops, color: USES, start: clock + wait });
}

function lights(shown) {
  if (!still && !over && !flight && clock > nextSpark && traffic.length) {
    nextSpark = clock + 1300 + Math.random() * 1700;
    let link = traffic[Math.floor(Math.random() * traffic.length)];
    if (P.parts[link.a].test && Math.random() < .7) link = traffic[Math.floor(Math.random() * traffic.length)];
    const dock = docks.length && Math.random() < .3 && docks[Math.floor(Math.random() * docks.length)];
    if (dock) sparks.push({ dock, k: nearest(dock.links[0][dock.side > 0 ? "a" : "b"]), color: dock.side > 0 ? USES : USED, start: clock });
    else fire(link, 2);
  }
  sparks = sparks.filter((s) => {
    if (clock < s.start) return true;
    let path;
    if (s.dock) {
      const k = spot(s.k), edge = k.x + k.r * s.dock.side;
      path = s.dock.side > 0 ? sway(edge, k.y, s.dock.x - 8, s.dock.y) : sway(s.dock.x + 8, s.dock.y, edge, k.y);
    } else path = arc(spot(s.a), spot(s.b));
    s.time ||= Math.min(3400, 1500 + Math.hypot(path[6] - path[0], path[7] - path[1]) * 3);
    const t = (clock - s.start) / s.time, soft = (over && s.hops ? .25 : 1) * shown;
    if (t < 1) {
      if (!s.dock) wire(path, s.color, .13 * Math.sin(Math.PI * t) * soft, s.sure, 1);
      comet(path, t, s.color, soft);
      return true;
    }
    if (s.dock) { if (s.dock.side > 0) s.dock.hot = clock; else heat(s.k); return false; }
    heat(s.b);
    const on = s.hops && P.out.get(s.to)?.filter((l) => within(at, l.b) && l.b !== s.to);
    if (on?.length) fire(on[Math.floor(Math.random() * on.length)], s.hops - 1, 260);
    return false;
  });
}

/** Where the reading light is in an open part: first someone calls it, then it goes down the lines. */
function reading(sheet) {
  if (calm || flight || clock < scene || !sheet.bars.length) return null;
  const users = docks.filter((d) => d.side < 0), lead = users.length ? 1700 : 0, down = Math.min(12000, Math.max(3200, sheet.bars.length * 190));
  const total = lead + down + 4200, t = (clock - scene) % total;
  return { t, lead, down, user: users[Math.floor((clock - scene) / total) % (users.length || 1)], y: sheet.top + (t - lead) / down * (sheet.bottom - sheet.top) };
}

/** An outline that is never quite a perfect circle. */
function skin(p, x, y, r, fill, stroke, width = 1) {
  const w = calm ? 0 : Math.min(r * .007, Math.max(p.gap, p === at && !leaf(p) ? 5 : 0) * view.k * .12, 1.6);
  if (r < 12 || w < .25) return circle(x, y, r, fill, stroke, width);
  const n = Math.min(180, Math.round(26 + r / 3)), s = clock * .0005;
  ctx.beginPath();
  for (let i = 0; i < n; i++) {
    const q = i / n * 2 * Math.PI, rr = r + w * (.6 * Math.sin(3 * q + s + p.i) + .4 * Math.sin(5 * q - s * 1.3 + p.i * 2));
    ctx.lineTo(x + Math.cos(q) * rr, y + Math.sin(q) * rr);
  }
  ctx.closePath();
  if (fill) { ctx.fillStyle = fill; ctx.fill(); }
  if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = width; ctx.stroke(); }
}

/** What is around the open part is dimmer. It changes softly. */
const shade = (k, to) => (k.shade = k.shade === undefined || !vigor ? to : k.shade + (to - k.shade) * .09);

function paint(p, fade) {
  const up = birth >= 0 ? rise(p) : 1, { x, y, r: full } = spot(p);
  let r = full * (.94 + .06 * up);
  if (up <= 0 || x + r < -20 || x - r > W + 20 || y + r < -20 || y - r > H + 20) return;
  const mine = within(at, p.i), glow = Math.min(1, Math.log2(1 + p.used) / 5), warm = warmth(p), simple = !p.kids.length || leaf(p);
  const near = lamp.a > .01 && simple ? lamp.a * Math.max(0, 1 - Math.hypot(x - lamp.x, y - lamp.y) / 170) ** 2 : 0;
  const a = up * fade * (p.test ? .55 : 1) * (1 + near * .5) + warm * .16;
  if (r < 1.6) { circle(x, y, Math.max(r, .6) + warm, `rgba(${BONE},${a * (.25 + glow * .5)})`); return; }
  if (warm > .03) bloom(x, y, r * 1.4 + 10, USES, warm * .16);
  if (p !== at && within(p, at.i)) skin(p, x, y, r, "", `rgba(${BONE},.22)`);  // the parts around the open one are only outlines
  else if (p.kind === "project" || p.kind === "folder" || p.kind === "outside") skin(p, x, y, r, `rgba(${BONE},${a * .022})`, `rgba(${BONE},${a * .2})`);
  else if (p.kind === "file") skin(p, x, y, r, `rgba(${BONE},${a * (.04 + glow * .13)})`, `rgba(${BONE},${a * (.25 + glow * .5)})`);
  else if (p.kids.length) skin(p, x, y, r, `rgba(${BONE},${a * (.05 + glow * .1)})`, `rgba(${BONE},${a * (.4 + glow * .5)})`);
  else if (["package", "address", "service"].includes(p.kind)) skin(p, x, y, r, `rgba(${USES},${a * .16})`, `rgba(${USES},${a * .6})`);
  else if (p !== at) {
    skin(p, x, y, r, `rgba(${BONE},${a * (.13 + glow * .5)})`, `rgba(${BONE},${a * (p.kind === "class" || p.kind === "type" ? .8 : .3 + glow * .3)})`);
    if (r > 6) circle(x + r * .1 * Math.sin(clock * .0004 + p.i), y + r * .1 * Math.cos(clock * .00035 + p.i * 3), r * .3, `rgba(${BONE},${a * (.07 + glow * .3)})`);
  }
  if (p === at && leaf(p)) return;
  if (r > 3) for (const k of p.kids) if (k.kind !== "outside") paint(k, shade(k, within(k, at.i) || mine || p === at ? 1 : free ? .5 : leaf(at) ? .2 : .3));
}

let kept = { key: "" }, aside = 1;  // `aside`: how much the names on both sides show. They make room for code that is being read
/** The lines of the open part as bars, and where each step starts. Kept until the picture changes size or place. */
function sheetOf(p, x, y, r) {
  const key = `${P.name} ${p.i} ${x} ${y} ${r}`;
  if (kept.key === key) return kept;
  const code = codeOf(p), rows = new Map(), bars = [];
  kept = { key, rows, bars, top: y, bottom: y, empty: !code.length };
  if (r < 40 || !code.length) return kept;
  const lit = new Map(steps.map((s, i) => [s.line - p.line, i]).reverse());
  const show = code.map((_, i) => i).filter((i) => code[i].trim());
  const high = Math.min(Math.max(10, r / 19), r * 1.4 / show.length), top = y - high * show.length / 2;
  const indent = Math.min(...show.map((i) => code[i].match(/^\s*/)[0].replace(/\t/g, "    ").length));
  const longest = Math.max(...show.map((i) => code[i].replace(/\t/g, "    ").length)) - indent, wide = Math.max(24, Math.min(100, longest));
  const unit = Math.min(r * 1.4 / wide, high * .5, 8.13), width = unit * wide, left = x - width / 2, told = wordsOf(p), from1 = isCode(p) ? p.line : 1;
  let note = false;  // inside a note of several lines
  show.forEach((i, row) => {
    const more = note;
    if ((code[i].match(/"""|'''/g) || []).length % 2) note = !note;
    const text = code[i].replace(/\t/g, "    "), start = text.search(/\S/) - indent, yy = top + row * high;
    const half = Math.sqrt(Math.max(0, r * r - (yy + high / 2 - y) ** 2)) - 8;  // stay inside the circle
    const from = Math.max(left + start * unit, x - half), to = Math.min(left + Math.min(text.length - indent, wide) * unit, x + half);
    const comment = more || /^\s*(#|\/\/|\*|\/\*|"""|''')/.test(text), on = lit.has(i);
    if (to > from) bars.push({ x: from, y: yy, w: to - from, h: Math.max(1, Math.min(high * .55, 5)), on, comment, text: text.trim(), said: told.get(from1 + i), step: steps[lit.get(i)] });
    if (on) rows.set(i, { x: Math.max(to, from) + 3, y: yy + Math.min(high * .28, 2.5) });
  });
  return Object.assign(kept, { top, bottom: top + high * show.length, high, left, width, full: unit * Math.max(wide, longest), size: unit / .602 });
}

/** The inside of the open part: one bar per line, lit where another part is used. */
function film(p, sheet, play) {
  const { x, y, r } = spot(p), called = play && play.t > play.lead && play.user ? Math.exp((play.lead - play.t) / 1100) : 0;
  skin({ i: p.i, gap: 1.4 }, x, y, r, "rgba(17,24,39,.96)", `rgba(${BONE},${.5 + called * .18})`, 1.2);
  if (r < 40) return;
  if (sheet.empty) { label(p.name, x, y, 15, 1, r * 1.7); return; }
  const lit = play && play.t > play.lead && play.y < sheet.bottom + 30 ? play.y : -1e4, reach = Math.max(16, sheet.high * 2.4);
  const text = Math.min(1, Math.max(0, (sheet.size - 8.4) / 1.6)), words = Math.min(1, Math.max(0, (sheet.high - 23) / 7));
  for (const b of sheet.bars) {
    if (b.y > H || b.y + sheet.high < 0) continue;
    const near = Math.exp(-(((b.y - lit) / reach) ** 2));
    if (text < 1) {
      ctx.fillStyle = b.on ? `rgba(${USES},${(.82 + near * .18) * (1 - text)})` : `rgba(${BONE},${((b.comment ? .13 : .3) + near * .2) * (1 - text)})`;
      ctx.fillRect(b.x, b.y, b.w, b.h);
    }
    if (text) write(b, sheet, text * (.86 + near * .14), words);
  }
}

/** From close by, a bar is the line of code itself, and above it is what it does. */
function write(b, sheet, alpha, words) {
  const y = b.y + sheet.high * (.5 + .2 * words), code = `${sheet.size}px ui-monospace, SFMono-Regular, Menlo, Consolas, monospace`;
  ctx.textAlign = "left"; ctx.textBaseline = "middle"; ctx.font = code;
  if (over && over === b.step) { ctx.fillStyle = `rgba(${USES},.1)`; ctx.fillRect(b.x - 6, y - sheet.size * .8, ctx.measureText(b.text).width + 12, sheet.size * 1.6); }
  ctx.fillStyle = `rgba(241,245,249,${alpha * (b.comment ? .5 : 1)})`; ctx.fillText(b.text, b.x, y);
  const name = b.step?.p.name, begin = name ? b.text.indexOf(name) : -1;
  if (begin >= 0) { ctx.fillStyle = `rgba(${USES},${alpha})`; ctx.fillText(name, b.x + ctx.measureText(b.text.slice(0, begin)).width, y); }
  if (!words || !b.said) return;
  let x = b.x;
  b.said.split("`").forEach((piece, i) => {  // every second piece is a name from the code
    ctx.font = i % 2 ? `11.5px ${MONO}` : `12.5px ${SANS}`;
    ctx.fillStyle = `rgba(${USED},${words * (i % 2 ? .95 : .8)})`;
    ctx.fillText(piece, x, b.y + sheet.high * .24);
    x += ctx.measureText(piece).width;
  });
}

function label(text, x, y, size, alpha, room, align = "center", weight = 600) {
  ctx.font = `${weight} ${size}px ${SANS}`;
  const asked = `${text} ${size} ${weight} ${room}`;
  if (room && !fits.has(asked)) { while (text.length > 4 && ctx.measureText(text).width > room) text = text.replace(/…$/, "").slice(0, -1) + "…"; fits.set(asked, text); }
  if (room) text = fits.get(asked);
  ctx.textAlign = align; ctx.textBaseline = "middle";
  ctx.lineWidth = 4; ctx.lineJoin = "round";
  ctx.strokeStyle = `rgba(11,15,23,${alpha * .85})`; ctx.strokeText(text, x, y);
  ctx.fillStyle = `rgba(241,245,249,${alpha})`; ctx.fillText(text, x, y);
}
const fits = new Map();  // names already cut to size

/** The map fades out where text stands: the two sides, the headings and the buttons. */
const SIDE = 236, veils = [[-1, SIDE, 0], [1, -SIDE, 0], [0, 0, 62], [0, 0, -62]].map(([side, dx, dy]) => ({ side, dx, dy }));
function veil() {
  for (const v of veils) {
    shade(v, !v.side ? 1 : docks.some((d) => d.side === v.side) ? aside : 0);
    if (v.shade < .01) continue;
    const x = v.dx < 0 ? W : 0, y = v.dy < 0 ? H : 0, fade = ctx.createLinearGradient(x, y, x + v.dx, y + v.dy);
    for (const [at, much] of [[0, .94], [.6, .84], [1, 0]]) fade.addColorStop(at, `rgba(11,15,23,${much * v.shade})`);
    ctx.fillStyle = fade;
    ctx.fillRect(Math.min(x, x + v.dx), Math.min(y, y + v.dy), Math.abs(v.dx) || W, Math.abs(v.dy) || H);
  }
}

function draw() {
  if (flat) return;  // the other view is showing
  ctx.setTransform(devicePixelRatio, 0, 0, devicePixelRatio, 0, 0);
  ctx.clearRect(0, 0, W, H);
  live();
  paint(P.root, 1);
  const outside = P.root.kids.find((k) => k.kind === "outside");
  if (outside && at.i) paint(outside, within(outside, at.i) ? 1 : .3);
  const here = spot(at), sheet = leaf(at) ? sheetOf(at, here.x, here.y, here.r) : null, rows = sheet?.rows, play = sheet && reading(sheet);
  const appeared = Math.max(0, grown * 2 - 1) * (birth >= 0 ? Math.min(1, Math.max(0, (clock - birth - 700) / 1100)) : 1);
  aside = tight() ? 0 : sheet ? Math.min(1, Math.max(0, 3 - here.r / (W / 2 - 230) * 2)) : 1;
  $("left").style.opacity = $("right").style.opacity = aside;
  if (sheet) film(at, sheet, play);
  const shown = appeared, touching = (p) => over && (over.p ? over.p === p : within(p, over.i));

  for (const { a, b, n, sure } of inner) {
    const lit = over && (touching(a) || touching(b));
    if (over && !lit) continue;
    wire(arc(spot(a), spot(b)), touching(b) ? USED : USES, (lit ? .9 : inner.length > 40 ? .13 : .24) * shown, sure, lit ? 1.8 : Math.min(2.2, .8 + Math.log2(n) * .3));
  }
  let now = null;
  veil();

  if (aside) for (const d of docks) {
    const step = Math.min(58, (H - 130) / d.of), home = spot(d.p), color = d.side > 0 ? USES : USED;
    const x = d.side > 0 ? W - 206 : 206, y = H / 2 + (d.n - (d.of - 1) / 2) * step;
    d.x = home.x + (x - home.x) * grown; d.y = home.y + (y - home.y) * grown;
    const lit = over === d || over && !over.side && d.links.some((l) => within(over, d.side > 0 ? l.a : l.b)), quiet = over && !lit;
    const shown = appeared * aside, alpha = (quiet ? .1 : lit ? .95 : .5) * shown;
    let warm = d.hot ? Math.exp((d.hot - clock) / FADE) : 0;
    if (rows) {
      const row = d.side > 0 && rows.get(d.line - at.line), from = row || { x: here.x + here.r, y: here.y };
      const path = d.side > 0 ? sway(from.x, from.y, d.x - 8, d.y) : sway(d.x + 8, d.y, here.x - here.r, here.y);
      wire(path, color, alpha, d.sure, lit ? 2 : 1.4);
      if (play) {  // someone calls, the light goes down the lines, and each step fires when the light gets there
        const begin = d.side < 0 ? (d === play.user ? 0 : 1e9) : play.lead + play.down * (row ? (row.y - sheet.top) / (sheet.bottom - sheet.top) : (d.n + .5) / d.of);
        const t = (play.t - begin) / (d.side < 0 ? play.lead : 1700);
        if (t > 0 && t < 1) comet(path, t, color, quiet ? .3 : 1);
        if (d.side > 0 && t > 0 && t < 1.3 && steps.length) now = d;
        if (d.side > 0 && t >= 1) warm = Math.exp((1 - t) * 1.5);
      }
    } else {
      if (d.size !== view.k) { d.size = view.k; d.ends = [...new Set(d.links.map((l) => nearest(d.side > 0 ? l.a : l.b)))].slice(0, 8); }
      for (const k of d.ends) {
        const to = spot(k), edge = k === at ? here.x + here.r * d.side : to.x + to.r * d.side;
        if (lit && !over.side && over !== k && !within(over, k.i)) continue;
        wire(d.side > 0 ? sway(edge, to.y, d.x - 8, d.y) : sway(d.x + 8, d.y, edge, to.y), color, alpha * .7, d.sure, 1);
      }
    }
    if (warm > .02) bloom(d.x, d.y, 17, color, warm * shown * .4);
    circle(d.x, d.y, 5, `rgba(${color},${(quiet ? .3 : 1) * (birth >= 0 ? shown : aside)})`);
    const tx = d.x + 14 * d.side, side = d.side > 0 ? "left" : "right", number = steps.length && d.side > 0 ? `${d.n + 1}  ` : "";
    label(number + d.p.name.replace(/^github\.com\//, ""), tx, d.y - (step > 30 ? 7 : 0), 13, (quiet ? .35 : 1) * shown, 182, side);
    if (step > 30) label(where(d.p), tx, d.y + 9, 11.5, (quiet ? .25 : .62) * shown, 182, side, 400);
  }

  if (now !== firing) {  // the same step lights up in the explanation
    document.querySelector(".steps .now")?.classList.remove("now");
    if (now) document.querySelector(`.steps [data-go="${now.p.i}"]`)?.classList.add("now");
    firing = now;
  }
  if (!leaf(at)) lights(shown);
  if (!leaf(at) || free) {
    const taken = [[0, 0, W, 34], [0, H - 34, W, H], ...veils.filter((v) => v.side && v.shade > .5).map((v) => (v.side < 0 ? [0, 0, SIDE - 40, H] : [W - SIDE + 40, 0, W, H]))];
    for (const k of (free ? roomy(P.root) : named()).sort((a, b) => (over === b) - (over === a) || b.r - a.r)) {
      const s = spot(k), size = s.r > 60 ? 15 : s.r > 26 ? 13 : 11.5;
      ctx.font = `600 ${size}px ${SANS}`;
      const wide = Math.min(ctx.measureText(k.name).width, 170), y = wideOpen(k) ? s.y - s.r + 12 : k.r * view.k > 15 ? s.y : s.y + s.r + 9;
      const rx = sx(k.x), ry = sy(k.y) + (y - s.y), box = [rx - wide / 2 - 3, ry - size * .6, rx + wide / 2 + 3, ry + size * .6];  // judged where it rests, so names don't blink
      if (over !== k && (s.r < 3 || taken.some((t) => box[0] < t[2] && t[0] < box[2] && box[1] < t[3] && t[1] < box[3]))) continue;
      taken.push(box);
      if (over === k) circle(s.x, s.y, s.r + 2, "", `rgba(${BONE},.95)`, 1.6);
      label(k.name, s.x, y, size, (over && over !== k ? .45 : k.test ? .7 : 1) * (free && !within(at, k.i) ? .55 : 1) * shown, 170);
    }
  }
}

/** The parts that get a label: what is directly inside, and what is inside those when they are drawn large. */
const wideOpen = (k) => !leaf(k) && (!k.test || at.test) && k.r * view.k > 130;
const nearest = (i) => {  // the labelled part that a link really starts from
  const k = at.kids.find((k) => within(k, i));
  return k ? wideOpen(k) && k.kids.find((q) => within(q, i)) || k : at;
};
const roomy = (p) => p.kids.flatMap((k) => {  // when exploring freely: everything on the screen that is large enough to read
  const s = spot(k);
  if (k.kind === "outside" && !at.i || s.r < 9 || s.x + s.r < 0 || s.x - s.r > W || s.y + s.r < 0 || s.y - s.r > H) return [];
  return [...(k === at || within(k, at.i) ? [] : [k]), ...(!leaf(k) && s.r > 130 ? roomy(k) : [])];
});
const named = () => at.kids.filter((k) => k.kind !== "outside").flatMap((k) => (wideOpen(k) ? [k, ...k.kids] : [k]));

/** A few words that place a part: its file, its folder, or what it is. */
function where(p) {
  if (p.file) {
    const file = /^(index\.|__init__|main\.|mod\.)/.test(p.file.name) ? p.file.path.split("/").slice(-2).join("/") : p.file.name;
    return p.kind === "method" ? `${P.parts[p.parent].name}, ${file}` : file;
  }
  if (["package", "address"].includes(p.kind)) return first(p.says).replaceAll("`", "");
  return P.parts[p.parent]?.path || "top folder";
}

// --- pointing, clicking, zooming -----------------------------------------------------------------

function find(x, y) {
  const dock = aside > .3 && docks.find((d) => Math.abs(y - d.y) < 17 && (d.side > 0 ? x > d.x - 12 && x < W : x < d.x + 12 && x > 0));
  if (dock) return dock;
  if (leaf(at) && kept.size > 9) {  // a line of code that leads somewhere
    const line = kept.bars.find((b) => y >= b.y && y < b.y + kept.high);
    if (line?.step && x > line.x - 8 && x < line.x + line.text.length * kept.size * .602 + 8) return line.step;
  }
  for (let p = at; p; p = P.parts[p.parent]) {  // inside the open part, or anything around it
    if (!(leaf(p) && p === at)) for (const k of p.kids) {
      const s = spot(k);
      if (within(k, at.i) || Math.hypot(x - s.x, y - s.y) > Math.max(s.r, 6)) continue;
      return p === at && wideOpen(k) && k.kids.find((q) => { const n = spot(q); return Math.hypot(x - n.x, y - n.y) < Math.max(n.r, 6); }) || k;
    }
    const s = spot(p);
    if (Math.hypot(x - s.x, y - s.y) < s.r) return p === at ? null : p;
  }
  return null;
}

canvas.addEventListener("pointermove", (e) => {
  const { offsetX: x, offsetY: y } = e;
  if (!lamp.on) { lamp.x = x; lamp.y = y; }
  lamp.tx = x; lamp.ty = y; lamp.on = calm ? 0 : 1;
  if (drag) {
    if (Math.hypot(x - drag.x0, y - drag.y0) > 4) { drag.moved = true; canvas.className = "drag"; }
    if (!drag.moved) return;
    const passed = Math.max(1, e.timeStamp - drag.time), dx = x - drag.x, dy = y - drag.y;
    drag.vx += (dx / passed - drag.vx) * .35; drag.vy += (dy / passed - drag.vy) * .35;
    view.cx += dx; view.cy += dy; Object.assign(drag, { x, y, time: e.timeStamp });
    keep(); roam(); return;
  }
  if (flight) return;
  const found = find(x, y);
  if (found !== over) {
    over = found; canvas.className = over ? "over" : "";
    const p = over?.p || over;
    document.querySelectorAll(".rows .lit").forEach((b) => b.classList.remove("lit"));
    if (p) document.querySelector(`.rows [data-go="${p.i}"]`)?.classList.add("lit");
    $("hint").hidden = !p;
    if (p) $("hint").innerHTML = `<b>${esc(p.name)}</b>${rich(first(p.says))}`;
    tick();
  }
  if (over) {
    const box = $("hint");
    box.style.left = Math.max(8, Math.min(x + 16, W - box.offsetWidth - 8)) + "px";
    box.style.top = (y + 20 + box.offsetHeight > H ? y - box.offsetHeight - 14 : y + 20) + "px";
  }
});
canvas.addEventListener("pointerdown", (e) => {
  glide = zoom = null;
  drag = { x: e.offsetX, y: e.offsetY, x0: e.offsetX, y0: e.offsetY, vx: 0, vy: 0, time: e.timeStamp };
  canvas.setPointerCapture(e.pointerId);
});
canvas.addEventListener("pointerup", (e) => {
  const last = drag;
  drag = null; canvas.className = "";
  if (last?.moved) {
    const fast = Math.min(1, 1.8 / Math.hypot(last.vx, last.vy));
    if (e.timeStamp - last.time < 60) glide = { x: last.vx * fast, y: last.vy * fast };
    roam(); return;
  }
  if (flight && performance.now() - flight.start < 300) return;  // the second half of a double click
  land();
  const found = find(e.offsetX, e.offsetY);
  if (found) go(found.p || found);
  else if (leaf(at) && Math.hypot(e.offsetX - spot(at).x, e.offsetY - spot(at).y) < spot(at).r) { if (view.k < closeUp(at) * .7) closer(Math.log(closeUp(at) / view.k), e.offsetX, e.offsetY); }
  else if (at.parent >= 0 && Math.hypot(e.offsetX - spot(at).x, e.offsetY - spot(at).y) > spot(at).r) go(P.parts[at.parent]);
});
canvas.addEventListener("pointerleave", () => { lamp.on = 0; if (over) { over = null; $("hint").hidden = true; tick(); } });
canvas.addEventListener("wheel", (e) => {
  e.preventDefault();
  closer(-Math.max(-60, Math.min(60, e.deltaY)) * (e.ctrlKey ? .02 : .006), e.offsetX, e.offsetY);  // a pinch arrives as small steps with ctrl
}, { passive: false });
function closer(much, x = W / 2, y = H / 2) {
  glide = null;
  zoom = { left: (zoom?.left || 0) + much, x, y };
  roam(x, y);
}

// --- the explanation ------------------------------------------------------------------------------

const row = (p, detail, tag = "") => `<li><button type="button" data-go="${p.i}"><b>${esc(p.name)}</b>${tag ? `<em>${esc(tag)}</em>` : ""}${detail}</button></li>`;
const plain = (p) => (p.says ? `<span>${rich(first(p.says))}</span>` : "");
const lineAt = (link) => { const t = textOf(P.parts[link.a])[link.line - 1]?.trim(); return t ? `<span class="line">${esc(t)}</span>` : ""; };
const list = (items, one, most = 12, kind = "rows") => `<ul class="${kind}">${items.slice(0, most).map(one).join("")}</ul>` +
  (items.length > most ? `<details><summary>Show ${items.length - most} more</summary><ul class="${kind}">${items.slice(most).map((x, i) => one(x, i + most)).join("")}</ul></details>` : "");
const section = (title, note, body, tone = "") => `<h3 class="${tone}">${title}<small>${note}</small></h3>${body}`;

function kindOf(p) {
  const files = P.parts.slice(p.i, p.last + 1).filter((q) => q.kind === "file").length;
  if (p.kind === "project" || p.kind === "folder") return `${p.kind === "project" ? "The whole project" : "Folder"}, ${many(files, "file")}`;
  if (p.kind === "file") return `File${p.end ? `, ${many(p.end, "line")}` : ""}${p.test ? ", part of the checks" : ""}`;
  const means = MEANS[p.kind];
  return rich(typeof means === "function" ? means(p) : means) + (p.kids.length || !p.end ? "" : ` ${many(p.end - p.line + 1, "line")}.`);
}

/** What another file or folder is needed for: the names of the parts it lends. */
function lends(entry, end) {
  const names = [...new Set(entry.links.map((l) => P.parts[l[end]]).filter((q) => q.file).map((q) => q.name))];
  return names.length ? `<span>${rich(names.slice(0, 4).map((n) => `\`${n}\``).join(", "))}${names.length > 4 ? ` and ${names.length - 4} more` : ""}</span>` : plain(entry.p);
}

function story(p) {
  const uses = around(p, "uses"), users = around(p, "used"), real = users.filter((e) => !e.p.test || p.test), checks = users.filter((e) => e.p.test && !p.test);
  const trail = [];
  for (let q = P.parts[p.parent]; q; q = P.parts[q.parent]) trail.unshift(`<button type="button" data-go="${q.i}">${esc(q.name)}</button>`);
  const words = Object.keys(WORDS).filter((w) => new RegExp(`(?<![\\w.\`-])${w.replace("/", "\\/")}(?![\\w\`(-]|\\.\\w)`, /^[A-Z]/.test(w) ? "" : "i").test(p.says) && w.toLowerCase() !== p.name.toLowerCase());
  const meanings = [...new Map(words.map((w) => [WORDS[w], w]).reverse()).entries()].reverse().slice(0, 4);
  const code = isCode(p), out = [];

  out.push(`<div class="trail">${trail.join("<span>›</span>")}</div><h2>${esc(p.name)}</h2><p class="kind">${kindOf(p)}</p>`);
  if (p.says) out.push(`<p class="says">${rich(p.says)}</p><p class="from">${FROM[p.from]}</p>`);
  if (meanings.length) out.push(`<dl class="words">${meanings.map(([means, w]) => `<dt>${esc(w[0].toUpperCase() + w.slice(1))}</dt><dd>${rich(means)}</dd>`).join("")}</dl>`);

  const part = p.i > 0 ? [...(usedBy().get(p.i) || [])] : [];
  if (part.length) out.push(`<h3>Used when someone<small>click to see the story</small></h3>${chips(part.slice(0, 12))}`);
  const facts = P.facts[p.i] || [], shown = P.examples[p.i] || [];
  if (facts.length) {
    const rows = facts.map(([label, words, line], i) => `<li><button type="button" data-line="${line}"><i>${label === facts[i - 1]?.[0] ? "" : p.kind === "class" || p.kind === "type" ? "To make one" : FACTS[label]}</i><span>${rich(words[0] === "`" ? words : words[0].toUpperCase() + words.slice(1))}</span></button></li>`);
    out.push(section("In and out", "click one to see its line", `<ul class="rows facts">${rows.slice(0, 12).join("")}</ul>` + (rows.length > 12 ? `<details><summary>Show ${rows.length - 12} more</summary><ul class="rows facts">${rows.slice(12).join("")}</ul></details>` : "")));
  }
  if (leaf(p) && code && uses.length) {
    out.push(section("How it works", "in the order of its code", list(uses, (e, i) =>
      `<li><button type="button" data-go="${e.p.i}"><i>${i + 1}</i><div>${lineAt(e.links[0])}<b>${esc(e.p.name)}</b>${SURE[e.sure] ? `<em title="${esc(e.links[0].why)}">${SURE[e.sure]}</em>` : ""}${plain(e.p)}</div></button></li>`, 14, "rows steps"), "uses"));
  }
  const kids = p.kids.filter((k) => k.kind !== "outside"), files = !code && p.kind !== "file";
  const text = textOf(p);
  const itself = [];
  if (text.length && (code || p.kind === "file")) {
    const file = p.file || p, link = P.online.includes(file.i) ? `<a href="${esc(P.url + file.path.split("/").map(encodeURIComponent).join("/"))}${code ? `#L${p.line}-L${p.end}` : ""}" target="_blank" rel="noopener">Open on GitHub</a>` : "";
    const cut = !code && P.parts[p.i].end > text.length ? `The first ${text.length} lines. ` : "";
    const told = [...wordsOf(p).keys()].some((n) => !code || n >= p.line && n <= p.end) ? `<button type="button" data-words>${plainCode ? "Explain each line" : "Only the code"}</button>` : "";
    itself.push(`<h3>${p.kind === "file" && !kids.length && !told ? "What it says" : told ? "Line by line" : "The code"}<small>${told}${link}</small></h3>${cut ? `<p>${cut}</p>` : ""}` +
      (code && p.end - p.line < 400 || !kids.length ? `<div id="code">${source(p)}</div>` : `<details data-code="${p.i}"><summary>Show all ${many(text.length, "line")}</summary></details>`));
  }
  if (leaf(p)) out.push(...itself);
  if (shown.length) {
    out.push(section("See it used", `real lines from the ${P.parts[shown[0][0]].test ? "checks" : "examples"}`, shown.map(([i, from, to, line, sure]) => {
      const who = P.parts[i];
      return `<div class="example"><button type="button" data-go="${i}"><b>${esc(who.name)}</b><em>${esc(who.file ? where(who) : who.path)}${SURE[sure] ? `, ${SURE[sure]}` : ""}</em></button>${source(who, from, to, line)}</div>`;
    }).join(""), "used"));
  }
  if (files) kids.sort((x, y) => x.test - y.test || x.aside - y.aside || !!y.kids.length - !!x.kids.length || y.used - x.used || y.r - x.r);
  if (kids.length) out.push(section("Inside", files && kids.length > 1 ? "most used first" : many(kids.length, "part"), list(kids, (k) => row(k, plain(k), k.kids.length && !["function", "method"].includes(k.kind) ? many(k.kids.length, "part") : ""), 80)));
  const outside = p.i ? null : p.kids.find((k) => k.kind === "outside");
  if (outside) out.push(section("What it relies on", many(outside.kids.length, "outside package"), list(outside.kids, (k) => row(k, plain(k), many(k.used, "file")), 8), "uses"));
  if (uses.length && !(leaf(p) && code) && p.i) out.push(section("Uses", many(uses.length, "connection"), list(uses, (e) => row(e.p, lends(e, "b"), SURE[e.sure] || (e.p.file ? where(e.p) : "")), 10), "uses"));
  const by = (e) => (code || ["package", "address"].includes(p.kind) ? row(e.p, lineAt(e.links[0]), SURE[e.sure] ? `${where(e.p)}, ${SURE[e.sure]}` : where(e.p)) : row(e.p, lends(e, "b"), SURE[e.sure] || ""));
  if (real.length) out.push(section("Used by", many(real.length, "place"), list(real, by, 10), "used"));
  if (checks.length) out.push(section("Checked by", many(checks.length, "check"), list(checks, by, 4), "used"));
  if (!users.length && p.i && !["folder", "outside"].includes(p.kind) && !p.test && code) out.push(`<p class="from" style="margin-top:22px">Nothing else in this project uses it by name. It may be meant for people who use the project, or be called in a way the code doesn't show.</p>`);

  if (!leaf(p)) out.push(...itself);
  $("story").innerHTML = out.join("");
  $("story").classList.toggle("plain", plainCode);
  $("story").scrollTop = 0;
}

let plainCode = false;  // the words above each line are switched off
/** The code itself, where every name that leads somewhere can be clicked. */
function source(p, from = isCode(p) ? p.line : 1, to = isCode(p) ? p.end : textOf(p).length, lit = 0) {
  const lines = textOf(p), told = wordsOf(p), ways = new Map(), margin = lit ? Math.min(...lines.slice(from - 1, to).filter((t) => t.trim()).map((t) => t.match(/^\s*/)[0].length)) : 0;
  const add = (line, name, i, own) => { if (line >= from && line <= to) (ways.get(line) || ways.set(line, new Map()).get(line)).set(name, { i, own }); };
  for (const q of P.parts.slice(p.i + 1, p.last + 1)) for (let l = q.line; l <= Math.min(q.end, q.line + 6); l++) if (lines[l - 1]?.includes(q.name)) { add(l, q.name, q.i, true); break; }
  for (const l of P.links) if (within(p, l.a) && !within(p, l.b)) add(l.line, P.parts[l.b].name, l.b);
  const mark = /\.(py|rb|sh|ya?ml|toml|cfg|ini|ex|exs)$/.test((p.file || p).name) ? "#.*" : /\.(md|rst|txt)$/.test((p.file || p).name) ? "(?!)" : "\\/\\/.*|\\/\\*.*|^\\s*\\*.*";
  const token = new RegExp(`(${mark})|("(?:\\\\.|[^"\\\\])*"|'(?:\\\\.|[^'\\\\])*'|\`(?:\\\\.|[^\`\\\\])*\`)|([A-Za-z_$][\\w$]*)`, "g");
  const prose = /\.(md|rst|txt)$/.test((p.file || p).name) || !/\.\w+$/.test((p.file || p).name);
  let note = false;
  return `<div class="source" tabindex="0" aria-label="Code">${lines.slice(from - 1, to).map((whole, n) => {
    const text = whole.slice(margin), here = from + n === lit ? ' class="here"' : "";
    const names = ways.get(from + n), marks = [...text.matchAll(/"""|'''/g)], more = note;  // a note of several lines
    if (marks.length % 2) note = !note;
    const ends = more ? 0 : marks.length ? marks[0].index : text.length;
    if (prose) return `<div data-n="${from + n}"${here}>${esc(text)}</div>`;
    let html = "", last = 0;
    for (const m of text.slice(0, ends).matchAll(token)) {
      html += esc(text.slice(last, m.index)); last = m.index + m[0].length;
      const way = m[3] && names?.get(m[3]);
      html += way ? `<button type="button" data-go="${way.i}"${way.own ? ' class="own"' : ""}>${esc(m[0])}</button>` : m[1] ? `<span class="c">${esc(m[0])}</span>` : m[2] ? `<span class="s">${esc(m[0])}</span>` : KEYWORDS.test(m[0]) ? `<span class="k">${esc(m[0])}</span>` : esc(m[0]);
    }
    const says = told.get(from + n);
    return `${says ? `<p style="padding-left:calc(58px + ${Math.min(14, text.match(/^\s*/)[0].replace(/\t/g, "    ").length) * 7.22}px)">${rich(says)}</p>` : ""}<div data-n="${from + n}"${here}>${html + esc(text.slice(last, ends))}${ends < text.length ? `<span class="s">${esc(text.slice(ends))}</span>` : ""}</div>`;
  }).join("")}</div>`;
}

function results(asked) {
  const q = asked.toLowerCase(), found = [];
  for (const p of P.parts) {
    const name = p.name.toLowerCase(), says = p.says.toLowerCase();
    const rank = name === q ? 0 : name.startsWith(q) ? 1 : name.includes(q) ? 2 : p.id.toLowerCase().includes(q) ? 3 : says.includes(q) ? 4 : -1;
    if (rank >= 0) found.push([rank + p.test * 5, -p.used, p]);
  }
  found.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  $("story").className = "";
  $("story").innerHTML = found.length ? section(`Found for “${esc(asked)}”`, many(found.length, "part"), list(found.slice(0, 60), ([, , p]) => row(p, plain(p), where(p)), 60))
    : `<h3>Nothing found for “${esc(asked)}”</h3><p>Try part of a name, or a word from an explanation.</p>`;
}

// --- moving around ----------------------------------------------------------------------------------

let stop = -1;
const address = (p) => `#${P.name}/${p.id.split("/").map(encodeURIComponent).join("/")}`;
const go = (p) => { if (location.hash === address(p)) arrive(); else location.hash = address(p); };

function guide() {
  const stops = P.tour, learning = lessonBar(), count = lessons().length;
  const learn = count ? `<button type="button" class="main" data-lesson="${Math.max(lesson, 0)}">${lesson >= 0 ? "Back to the lesson" : "Learn this app"}</button>` : "";
  $("tour").innerHTML = learning || (free ? `<p><small>Explore freely</small>Drag to move, scroll to go in or out, and click anything to open it. Go all the way into a function to read it line by line.</p>` +
      `<div>${learn}<button type="button" data-stop="${Math.max(stop, 0)}">${stop >= 0 ? "Back to the tour" : "Take the tour"}</button></div>`
    : `<p><small>Stop ${stop + 1} of ${stops.length}</small>${esc(stops[stop][1])}</p><div>${stop ? `<button type="button" data-stop="${stop - 1}">Back</button>` : ""}` +
      `<button type="button" class="main" data-stop="${stop + 1 < stops.length ? stop + 1 : -1}">${stop + 1 < stops.length ? "Next" : "End the tour"}</button></div>`);
}

function arrive(jump) {
  let [name, ...rest] = location.hash.slice(1).split("/");
  try { rest = decodeURIComponent(rest.join("/")); name = decodeURIComponent(name); } catch { rest = ""; }
  const data = DATA.find((d) => d.name === name) || DATA[0], fresh = P?.name !== data.name;
  if (fresh) { P = data.read ||= read(data); stop = -1; lesson = -1; }
  at = P.ids.get(rest) || P.root;
  focus = glide = zoom = null;
  open(jump === true || fresh);
}

/** Show the open part everywhere: in the title, the explanation and the map. */
function open(jump, here) {
  free = stop < 0 || P.tour[stop][0] !== at.i;
  document.title = `${at.name} in BluePrint`;
  document.querySelectorAll("#projects button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.project === P.name));
  $("search").value = "";
  $("story").className = "fresh";
  if (lesson >= 0 && lessons()[lesson].part === at) teach(); else story(at);
  guide(); look(at, jump, here);
  stack(); overview();
}

document.addEventListener("click", (e) => {
  const button = e.target.closest("button");
  if (!button) return;
  if (button.dataset.go) go(P.parts[button.dataset.go]);
  if (button.dataset.line) {
    document.querySelectorAll("#code .here").forEach((n) => n.classList.remove("here"));
    const line = document.querySelector(`#code [data-n="${button.dataset.line}"]`);
    if (line) { line.classList.add("here"); line.scrollIntoView({ block: "center", behavior: calm ? "auto" : "smooth" }); }
    else go(P.parts.find((q) => q.i > at.i && q.i <= at.last && q.line <= button.dataset.line && button.dataset.line <= q.end) || at);
  }
  if (button.dataset.words !== undefined) { plainCode = $("story").classList.toggle("plain"); button.textContent = plainCode ? "Explain each line" : "Only the code"; }
  if (button.dataset.zoom) closer(+button.dataset.zoom);
  if (button.dataset.project) location.hash = `#${encodeURIComponent(button.dataset.project)}/`;
  if (button.dataset.stop) {
    lesson = -1;
    stop = +button.dataset.stop;
    go(P.parts[stop < 0 ? 0 : P.tour[stop][0]]);
  }
});
$("story").addEventListener("toggle", (e) => {
  const box = e.target;
  if (box.dataset?.code && box.open && box.children.length === 1) box.insertAdjacentHTML("beforeend", source(P.parts[box.dataset.code]));
}, true);
$("story").addEventListener("pointerover", (e) => {
  const i = e.target.closest(".rows [data-go]")?.dataset.go;
  const found = i && (docks.find((d) => d.p.i === +i) || at.kids.find((k) => k.i === +i)) || null;
  if (found !== over && !flight) { over = found; tick(); }
});
$("story").addEventListener("pointerleave", () => { if (over) { over = null; tick(); } });
$("search").addEventListener("input", (e) => { const q = e.target.value.trim(); q.length > 1 ? results(q) : story(at); });
document.addEventListener("keydown", (e) => {
  const typing = e.target === $("search");
  if (e.key === "Enter" && typing) $("story").querySelector("[data-go]")?.click();
  else if (e.key === "Escape") { if (typing && $("search").value) { $("search").value = ""; story(at); } else if (at.parent >= 0) go(P.parts[at.parent]); }
  else if (typing || e.metaKey || e.ctrlKey || e.altKey) return;
  else if (e.key === "/") { e.preventDefault(); $("search").focus(); }
  else if (e.key === "+" || e.key === "=") closer(.5);
  else if (e.key === "-") closer(-.5);
  else if (/^Arrow/.test(e.key) && !e.target.closest("#panel")) {
    e.preventDefault();
    const [x, y] = { ArrowLeft: [1, 0], ArrowRight: [-1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] }[e.key];
    glide = { x: x * .8, y: y * .8 };
    roam();
  }
});

$("projects").innerHTML = DATA.length > 1 ? DATA.map((d) => `<button type="button" data-project="${esc(d.name)}">${esc(d.name)}</button>`).join("") : "";
new ResizeObserver(() => {
  ({ width: W, height: H } = $("film").getBoundingClientRect());
  canvas.width = W * devicePixelRatio; canvas.height = H * devicePixelRatio;
  if (at) { Object.assign(view, frame(at)); flight = null; grown = 1; draw(); }
}).observe($("film"));
({ width: W, height: H } = $("film").getBoundingClientRect());
canvas.width = W * devicePixelRatio; canvas.height = H * devicePixelRatio;
$("still").hidden = calm;
$("home").hidden = !location.pathname.startsWith("/pages/");  // only when the app is serving this page
$("still").addEventListener("click", () => { still = !still; $("still").textContent = still ? "Move again" : "Hold still"; tick(); });
addEventListener("hashchange", arrive);
arrive(true);
