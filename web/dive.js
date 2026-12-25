"use strict";

// Moving through the Blueprint view. From far off it is the stack of floors. Come closer to a floor and it turns to face
// you, with every one of its files laid out by folder; come closer still and each file opens into what it holds.

let opened = null, cam = null, aim = null, home = null, held = null, dragged = false, gliding = false;
const TILE = 300, GAP = 22, ROW = 36, MOST = 9;

const scaleNow = () => home.w / aim.w;

function look_(box) {
  $("layers").setAttribute("viewBox", `${box.x} ${box.y} ${box.w} ${box.h}`);
  const room = $("layers").getBoundingClientRect(), size = Math.min(room.width / box.w, room.height / box.h);
  $("layers").classList.toggle("far", size < .5);  // from far off a file is only its name
  $("layers").style.setProperty("--big", `${Math.min(34, Math.max(20, 10.5 / size))}px`);
  $("layers").style.setProperty("--where", `${Math.min(54, Math.max(17, 13 / size))}px`);
}

/** A new scene: remember where it rests, and start there. */
function settle_(box) {
  home = box; cam = { ...box }; aim = { ...box };
  look_(cam);
}

/** Move the camera softly to where it is aimed. */
function glideOn() {
  if (gliding) return;
  gliding = true;
  const stride = () => {
    let far = 0;
    for (const key of ["x", "y", "w", "h"]) { const left = aim[key] - cam[key]; cam[key] += calm ? left : left * .2; far = Math.max(far, Math.abs(left)); }
    look_(cam);
    if (far > .5) requestAnimationFrame(stride); else gliding = false;
  };
  requestAnimationFrame(stride);
}

/** A point of the window, as a point of the drawing. */
function inside(x, y) {
  return new DOMPoint(x, y).matrixTransform($("layers").getScreenCTM().inverse());
}

/** Come closer (`much` below 1) or go back, keeping the point under the pointer still. */
function zoomBy(much, x, y) {
  const room = $("layers").getBoundingClientRect();
  const at_ = inside(x ?? room.x + room.width / 2, y ?? room.y + room.height / 2);
  const w = Math.min(home.w * 1.7, Math.max(Math.min(420, home.w / 2), aim.w * much)), by = w / aim.w;
  aim = { x: at_.x - (at_.x - aim.x) * by, y: at_.y - (at_.y - aim.y) * by, w, h: aim.h * by };
  glideOn();
  if (opened !== null && much > 1 && scaleNow() < .72) shut();
}

/** Open a floor: all its files, grouped by folder. */
function dive(floor, part) {
  action = null;
  opened = floor;
  cam = null;
  stack();
  if (part !== undefined) {
    const tile = $("layers").querySelector(`.tile[data-part="${part}"]`);
    if (tile) flyTo(tile);
  }
}

/** Fly to one file, close enough to read what it holds. */
function flyTo(tile) {
  const x = +tile.dataset.x, y = +tile.dataset.y, tall = +tile.dataset.h;
  const w = Math.max(TILE * 3.2, (tall + 120) * home.w / home.h), h = w * home.h / home.w;
  aim = { x: x + TILE / 2 - w / 2, y: y + tall / 2 - h / 2, w, h };
  glideOn();
}

function shut() {
  opened = null; cam = null;
  $("layers").project = null;  // the floors rise again
  stack();
}

/** What a file holds, as short rows: its functions and classes, or a table's columns. */
function holds(p) {
  if (p.kind === "table") return [...p.says.matchAll(/`([^`]+)`/g)].map((m) => ({ name: m[1], says: "", part: p.i }));
  const kids = p.kids.filter((k) => !["variable", "outside"].includes(k.kind));
  return kids.map((k) => ({ name: k.name, says: first(k.says).replaceAll("`", ""), part: k.i, many: k.kids.length }));
}

const cut = (text, most) => (text.length > most ? text.slice(0, most - 1) + "…" : text);

/** Where every file of a floor stands: tiles in columns inside their folder, folders side by side in rows. */
function plan(cards) {
  const folders = new Map();
  for (const p of cards) {
    const folder = (p.file || p).path.split("/").slice(0, -1).join("/") || P.name;
    (folders.get(folder) || folders.set(folder, []).get(folder)).push(p);
  }
  const blocks = [...folders].map(([name, files]) => {
    const tiles = files.map((p) => {
      const rows = holds(p), shown = rows.slice(0, MOST);
      return { p, rows: shown, more: rows.length - shown.length, h: 72 + shown.length * ROW + (rows.length > shown.length ? 24 : 0) };
    }).sort((a, b) => b.h - a.h);
    const columns = Array(Math.min(tiles.length, Math.max(1, Math.round(Math.sqrt(tiles.length * 1.3))))).fill(76);
    for (const t of tiles) {
      const n = columns.indexOf(Math.min(...columns));
      Object.assign(t, { x: GAP + n * (TILE + GAP), y: columns[n] });
      columns[n] += t.h + GAP;
    }
    return { name, tiles, pages: files.some((p) => /\.(html?|jinja2?|j2|vue|svelte)$/i.test(p.name)), w: columns.length * (TILE + GAP) + GAP, h: Math.max(...columns) };
  }).sort((a, b) => b.pages - a.pages || b.h - a.h);  // the pages people see first
  const room = $("layers").getBoundingClientRect(), area = blocks.reduce((sum, b) => sum + (b.w + 40) * (b.h + 40), 0);
  const most = Math.max(...blocks.map((b) => b.w), Math.sqrt(area * (room.width / room.height || 1.4)));
  let x = 0, y = 0, tall = 0, wide = 0;
  for (const b of blocks) {
    if (x && x + b.w > most) { x = 0; y += tall + 40; tall = 0; }
    Object.assign(b, { x, y });
    x += b.w + 40; tall = Math.max(tall, b.h); wide = Math.max(wide, x - 40);
  }
  return { blocks, w: wide, h: y + tall };
}

/** Draw the open floor. */
function board(levels) {
  const svg = $("layers"), level = levels[opened], tint = TINTS[opened], { blocks, w, h } = plan(level.cards);
  const fresh = !cam;
  const out = blocks.map((b) => `<g transform="translate(${b.x} ${b.y})"><rect class="folder" width="${b.w}" height="${b.h}" rx="26"/>` +
    `<text class="where" x="${GAP}" y="52">${esc(cut(b.name, Math.max(12, Math.round(b.w / 24))))}</text>` + b.tiles.map((t) => {
      const p = t.p, note = fact(p);
      return `<g class="tile${within(p, at.i) && at.parent >= 0 ? " on" : ""}" data-part="${p.i}" data-x="${b.x + t.x}" data-y="${b.y + t.y}" data-h="${t.h}" tabindex="0" role="button" aria-label="${esc(p.name)}" transform="translate(${t.x} ${t.y})">` +
        `<rect class="face" width="${TILE}" height="${t.h}" rx="18"/><rect class="edge" x="18" width="${TILE - 36}" height="3" rx="1.5"/>` +
        `<text class="name" x="18" y="34">${esc(cut(p.name, 26))}</text><text class="fact" x="18" y="55">${esc(note || (p.kind === "table" ? "table" : p.end ? many(p.end, "line") : "file"))}</text>` +
        `<g class="rows">` + t.rows.map((r, n) => `<g class="row${r.part === at.i ? " on" : ""}" data-part="${r.part}" transform="translate(10 ${70 + n * ROW})"><rect width="${TILE - 20}" height="${ROW - 4}" rx="9"/>` +
          `<circle cx="13" cy="${ROW / 2 - 2}" r="3.5"/><text x="26" y="${r.says ? 14 : 21}">${esc(cut(r.name, 30))}${r.many ? ` · ${r.many}` : ""}</text>` +
          (r.says ? `<text class="says" x="26" y="27">${esc(cut(r.says, 44))}</text>` : "") + `</g>`).join("") +
        (t.more > 0 ? `<text class="more" x="18" y="${t.h - 12}">+${t.more} more</text>` : "") + `</g>` +
        `<text class="big" x="${TILE / 2}" y="${t.h / 2 + 10}">${esc(cut(p.name, 15))}</text></g>`;
    }).join("") + `</g>`).join("");
  svg.style.setProperty("--tint", tint);
  svg.innerHTML = `<g id="board">${out}</g>`;
  svg.classList.add("board");
  if (fresh) {  // the files arrive one after another
    svg.querySelectorAll(".tile").forEach((tile, n) => tile.style.setProperty("--wait", `${.25 + Math.min(n * .025, 1.1)}s`));
    svg.classList.add("arrive");
    setTimeout(() => svg.classList.remove("arrive"), 2400);
  }
  if (fresh) {
    const pad = 40;
    const wide = Math.max(w, 900) + pad * 2, tall = Math.max(h, 600) + pad * 2, top = tall * .11;  // room for the title
    settle_({ x: -pad, y: -pad - top, w: wide, h: tall + top });
    turn($("board"), w / 2, h / 2);
  } else look_(cam);
  $("follow").innerHTML = `<span class="bar"><button type="button" class="back">‹ All layers</button><span><b>${level.name}</b> · ${many(level.cards.length, level.cards[0].kind === "table" ? "table" : "file")}</span></span>`;
}

/** The floor swings round from lying down to facing you. */
function turn(group, x, y) {
  if (calm) return;
  const start = performance.now(), lean = [ALONG, -DOWN, ALONG, DOWN], flat_ = [1, 0, 0, 1];
  const step_ = (now) => {
    const t = Math.min(1, (now - start) / 750), e = 1 - (1 - t) ** 3, size = .72 + .28 * e;
    const [a, b, c, d] = lean.map((v, n) => (v + (flat_[n] - v) * e) * size);
    group.setAttribute("transform", `translate(${x} ${y}) matrix(${a} ${b} ${c} ${d} 0 0) translate(${-x} ${-y})`);
    group.style.opacity = Math.min(1, t * 2);
    if (t < 1) requestAnimationFrame(step_); else group.removeAttribute("transform");
  };
  step_(start);
}

// --- the pointer and the keys ----------------------------------------------------------------------

document.getElementById("layers").addEventListener("wheel", (e) => {
  e.preventDefault();
  zoomBy(Math.exp(Math.max(-60, Math.min(60, e.deltaY)) * (e.ctrlKey ? .018 : .0045)), e.clientX, e.clientY);
  // Coming close to a floor of the stack opens it.
  const floor = e.target.closest("[data-floor]");
  if (opened === null && floor && e.deltaY < 0 && scaleNow() > 1.35) dive(+floor.dataset.floor, e.target.closest(".card")?.dataset.part);
}, { passive: false });
document.getElementById("layers").addEventListener("pointerdown", (e) => { held = { x: e.clientX, y: e.clientY, from: { ...aim }, size: $("layers").getScreenCTM().a }; dragged = false; });
addEventListener("pointermove", (e) => {
  if (!held) return;
  const dx = e.clientX - held.x, dy = e.clientY - held.y;
  if (!dragged && Math.hypot(dx, dy) < 5) return;
  dragged = true;
  $("hint").hidden = true;
  aim = { ...held.from, x: held.from.x - dx / held.size, y: held.from.y - dy / held.size };
  cam = { ...aim }; look_(cam);
});
addEventListener("pointerup", () => { held = null; });

document.addEventListener("click", (e) => {
  if (!flat) return;
  if (dragged && e.target.closest("#layers")) { dragged = false; e.stopImmediatePropagation(); return; }  // that was a drag
  const zoom = e.target.closest("#foot [data-zoom]");
  if (zoom) return zoomBy(+zoom.dataset.zoom > 0 ? .7 : 1.4);
  if (e.target.closest("#foot [data-go]")) { if (opened !== null) shut(); else { aim = { ...home }; glideOn(); } return; }
  if (e.target.closest("#follow .back")) return shut();
  const part = e.target.closest("#layers .row, #layers .tile"), floor = e.target.closest("#layers .floor");
  if (part) {
    const p = P.parts[part.dataset.part];
    if (part.classList.contains("tile")) flyTo(part);
    if (p === at) stack(); else go(p);
  }
  else if (floor) dive(+floor.dataset.floor);
});
document.addEventListener("dblclick", (e) => {
  const card = flat && e.target.closest("#layers .card");
  if (card) dive(+card.closest("[data-floor]").dataset.floor, card.dataset.part);
});
addEventListener("keydown", (e) => {  // ahead of the other view's keys
  if (!flat || e.target === $("search") || e.metaKey || e.ctrlKey || e.altKey) return;
  const move = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
  const tile = e.target.closest?.("#layers .tile, #layers .floor");
  if (e.key === "Escape" && opened !== null) shut();
  else if (e.key === "+" || e.key === "=") zoomBy(.75);
  else if (e.key === "-") zoomBy(1.33);
  else if (move && !e.target.closest("#panel, select")) { aim = { ...aim, x: aim.x + move[0] * aim.w / 8, y: aim.y + move[1] * aim.h / 8 }; glideOn(); }
  else if (tile && (e.key === "Enter" || e.key === " ")) { if (tile.dataset.floor) dive(+tile.dataset.floor); else go(P.parts[tile.dataset.part]); }
  else return;
  e.preventDefault(); e.stopImmediatePropagation();
}, true);
