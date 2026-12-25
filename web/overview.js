"use strict";

// "Features": the app's features in everyday words, and the same on one page to print. A feature is recognised where
// the code answers a web address, from what that code does with the database and, failing that, from its name. Nothing
// is added that the code doesn't show.

let summary = false;  // the one-page summary is showing instead of the stories

const SIGN_UP = /regist|sign[_-]?up/i, LOG_IN = /log[_-]?in(?![a-z])|sign[_-]?in(?![a-z])/i, LOG_OUT = /log[_-]?out|sign[_-]?out/i;
const KINDS = ["join", "see", "add", "edit", "remove", "upload", "search", "send", "page", "data"];  // the order they are listed in

const one = (word) => word.replace(/ies$/i, "y").replace(/(?<![su])s$/i, "");
const lot = (word) => (/s$/i.test(word) ? word : /[^aeiou]y$/i.test(word) ? `${word.slice(0, -1)}ies` : `${word}s`);
const a_ = (word) => `${/^[aeio]/i.test(word) ? "an" : "a"} ${word}`;
const listed = (all) => (all.length < 2 ? all.join("") : `${all.slice(0, -1).join(", ")} and ${all.at(-1)}`);

/** Every function that answers a web address, with what it was found to do. */
function handlers() {
  const found = [], answers = (p) => p.kind === "route" || (P.facts[p.i] || []).some(([, words]) => /^(a visit|something sent) to `/i.test(words));
  for (const p of P.parts) {
    if (p.test || p.aside || !["function", "method", "route"].includes(p.kind)) continue;
    const facts = P.facts[p.i] || [];
    const visit = facts.map(([, words]) => words.match(/^(a visit|something sent) to `([^`]+)`(.*)/i)).find(Boolean);
    const named = p.kind === "route" && p.name.match(/^([A-Z]+)\s+(\/\S*)$/);
    if (!visit && !named) continue;
    const lines = textOf(p);
    let top = p.line - 1;
    while (top > 0 && /^\s*@/.test(lines[top - 1])) top--;
    const head = lines.slice(top, p.line + 1).join("\n"), body = lines.slice(p.line - 1, p.end).join("\n");
    // What it does itself, and what the functions it calls do for it.
    const helpers = P.links.filter((l) => within(p, l.a) && !within(p, l.b) && ["function", "method"].includes(P.parts[l.b].kind) && !answers(P.parts[l.b])).map((l) => P.parts[l.b]);
    const touched = new Map();
    for (const q of [p, ...helpers]) for (const [, words] of P.facts[q.i] || []) {
      const m = words.match(/^(Reads|Adds to|Changes|Removes from|Deletes from) the `([^`]+)` table/i);
      if (m) touched.set(`${m[1].toLowerCase().split(" ")[0]} ${m[2]}`, [m[1].toLowerCase().split(" ")[0], m[2]]);
    }
    const fields = facts.flatMap(([, words]) => (/from (the form|the JSON|the files)/i.test(words) ? [...words.matchAll(/`([^`]+)`/g)].map((m) => m[1]) : []));
    const posts = named ? named[1] !== "GET" : visit[1].toLowerCase() === "something sent" || /form sent/i.test(visit[3]);
    found.push({ p, facts, head, body, fields, posts, touched: [...touched.values()], address: named ? named[2] : visit[2], verb: named ? named[1] : "",
      name: named ? named[2].split("/").filter((s) => s && !/^[:<{]/.test(s)).join(" ") : p.name,
      guarded: /@[\w.]*(login_required|requires_auth|require_login|jwt_required)\b/.test(head) || /logged in/i.test(visit?.[3] || "") });
  }
  return found;
}

/** What a person would call the thing this function lets them do. */
function feature(h) {
  const said = `${h.name} ${h.address}`, table = (verb) => h.touched.find(([v]) => v === verb)?.[1];
  const about = (verbs) => h.name.replace(verbs, "").replace(/[_\-/]+/g, " ").trim().toLowerCase();
  const thing = (verb, words, t = table(verb)) => (t ? one(t) : one(about(words)) || one(h.touched[0]?.[1] || "") || "item").replace(/_/g, " ");
  const did = (kind, title, sure) => ({ kind, title, sure: sure ? "from what it does with the database" : "from its name" });
  const words = about(/(?<=.)[_ ]page$/i) || "home", plain = words[0].toUpperCase() + words.slice(1);
  // With no table to say what is edited or deleted, the function's own name is better than a guess.
  const named = (kind) => did(kind, plain, false);
  if (LOG_OUT.test(said)) return { kind: "join", title: "Sign out", sure: "from its name" };
  if (SIGN_UP.test(said)) return { kind: "join", title: "Create an account", sure: "from its name" };
  if (LOG_IN.test(said)) return { kind: "join", title: "Sign in", sure: "from its name" };
  const removes = table("removes") || table("deletes");
  if (removes) return did("remove", `Delete ${a_(one(removes).replace(/_/g, " "))}`, true);
  if (h.verb === "DELETE" || /delete|remove/i.test(h.name)) return h.touched.length ? did("remove", `Delete ${a_(thing("", /delete|remove/i))}`, false) : named("remove");
  const changes = h.posts && table("changes");
  if (/update|edit/i.test(h.name) || h.verb === "PUT" || h.verb === "PATCH") return changes ? did("edit", `Edit ${a_(thing("changes", /update|edit/i))}`, true) : named("edit");
  if (h.posts && (table("adds") || /create|add|new/i.test(h.name))) return did("add", `Create ${a_(thing("adds", /create|add|new/i))}`, table("adds"));
  if (changes) return did("edit", `Change ${a_(thing("changes", /change|set/i))}`, true);
  if (/request\.files|multer|upload/i.test(`${h.body} ${h.name}`)) return did("upload", "Upload a file", false);
  if (/search/i.test(said)) return did("search", "Search", false);
  if (h.posts) return did("send", `Send the “${about(/^$/) || "home"}” form`, false);
  if (table("reads")) return did("see", h.name === "index" || h.address === "/" ? `See the ${lot(one(table("reads"))).replace(/_/g, " ")}` : `Look at ${lot(one(table("reads"))).replace(/_/g, " ")} (${about(/^$/) || "home"})`, true);
  if (h.address === "/") return did("page", "Open the home page", false);
  if (/render_template|res\.render|send_file|send_from_directory/.test(h.body)) return did("page", `Open the “${words}” page`, false);
  return named("data");  // no screen of its own: something the screens or other programs ask for
}

/** What happens, from the person's click to what they see. Each step is [where it happens, its picture, the words]. */
function journey(h) {
  const steps = [], source = `${h.head}\n${h.body}`, has = (pattern) => h.facts.some(([, words]) => pattern.test(words));
  const step = (where, icon, words) => steps.push([where, icon, words]);
  if (h.fields.length) step("you", "pencil", `You fill in ${listed(h.fields.map((f) => `\`${f}\``))} and send it.`);
  else step("you", "pointer", h.posts ? `You send something to \`${h.address}\`.` : `You open \`${h.address}\`.`);
  if (h.guarded) step("app", "lock", "The app first checks that you are signed in. If you aren't, you don't get any further.");
  if (/check_password_hash|checkpw|bcrypt\.compare|verify_password/.test(source)) step("app", "key", "It checks your password against the scrambled copy it kept.");
  if (/generate_password_hash|hashpw|bcrypt\.hash/.test(source)) step("app", "shuffle", "It scrambles your password before keeping it, so it can't simply be read.");
  const says = { reads: ["search", (t) => `It looks in the \`${t}\` records.`], adds: ["plus", (t) => `It saves a new record in \`${t}\`.`], changes: ["pencil", (t) => `It updates a record in \`${t}\`.`],
    removes: ["trash", (t) => `It removes a record from \`${t}\`.`], deletes: ["trash", (t) => `It removes a record from \`${t}\`.`] };
  for (const [verb, [icon, say]] of Object.entries(says)) for (const [v, table] of h.touched) if (v === verb) step("data", icon, say(table));
  if (has(/^Sets `[\w.]*session/i)) step("app", "user", "It remembers who you are for your next click.");
  else if (has(/^Empties `[\w.]*session/i)) step("app", "out", "It forgets who you are.");
  if (/\bflash\(|\babort\(|\braise\b|status\(4\d\d\)/.test(h.body)) step("app", "warn", "If something is wrong, it stops and says so.");
  const page = h.body.match(/(?:render_template|res\.render)\(\s*["']([^"']+)["']/), sent = /\bredirect\(/.test(h.body);
  if (page && sent) step("see", "screen", `You're sent on when it works, or shown the \`${page[1]}\` screen.`);
  else if (page) step("see", "screen", `You're shown the \`${page[1]}\` screen.`);
  else if (sent) step("see", "screen", "You're sent on to another page.");
  else if (/jsonify|res\.json|c\.JSON/.test(h.body)) step("see", "screen", "It answers with data, for another program or a script to show.");
  return steps;
}

/** The features of the open project, each with the functions behind it. */
function features() {
  if (P.features) return P.features;
  const found = new Map();
  for (const h of handlers()) {
    const f = feature(h), key = f.title.toLowerCase();
    (found.get(key) || found.set(key, { ...f, by: [] }).get(key)).by.push(h);
  }
  return (P.features = [...found.values()].sort((x, y) => KINDS.indexOf(x.kind) - KINDS.indexOf(y.kind)));
}

// An app that runs wholly in the browser answers no web addresses. What people can do there is what they can click, and
// what it is made of is what its authors wrote at the top of each file.

const own_ = (p) => !p.test && !p.aside && !p.path.startsWith("outside:");

/** The buttons and links written into the app's pages, each with what the page says about it. */
function clicks() {
  if (P.clicks) return P.clicks;
  const found = new Map();
  for (const page of P.parts.filter((p) => p.kind === "file" && /\.html?$/i.test(p.name) && own_(p))) {
    for (const m of (P.text[page.i] || "").matchAll(/<(button|a)\b((?:"[^"]*"|'[^']*'|[^>"'])*)>([\s\S]{0,400}?)<\/\1>/gi)) {
      const attribute = (name) => m[2].match(new RegExp(`\\s${name}\\s*=\\s*"([^"]*)"`, "i"))?.[1];
      const inside = m[3].replace(/<svg[\s\S]*?<\/svg>|<[^>]*>/g, " ");
      const said = (attribute("title") || inside.trim() || attribute("aria-label") || "").replace(/&amp;/g, "&").replace(/&(\w+|#\d+);/g, " ").replace(/\s+/g, " ").trim();
      if (!/[a-z]{2}/i.test(said) || /\{[{%]|\$\{/.test(said) || said.length > 160 || /^(close|zoom|fit|back|next|previous|ok|cancel|done|skip)\b/i.test(said)) continue;  // not a thing you set out to do
      const [, name, more = ""] = said.match(/^([^:]{1,40}):\s+(.*)$/) || [null, said];
      if (!found.has(name.toLowerCase())) found.set(name.toLowerCase(), { name, more, page });
    }
  }
  return (P.clicks = [...found.values()]);
}

/** The folders of code, each with the files whose authors say what they are for. */
function mainParts() {
  if (P.mainParts) return P.mainParts;
  const found = new Map();
  for (const p of P.parts) {
    if (p.kind !== "file" || !own_(p) || /(^|\/)(archive|old|tools|scripts)\//i.test(p.path) || p.from !== "authors" || !/\.(py|[mc]?[jt]sx?|go|rs|java|kt|cs|c|cpp|rb|php|swift)$/i.test(p.name)) continue;
    const says = first(p.says.replace(/^[^:\n]{0,80}?\b[\w/-]+\.\w+\s*:\s*/, ""));
    const folder = P.parts[p.parent];
    const short = says.split(/ [-•] /)[0];  // a list that follows belongs to the file, not to this line
    (found.get(folder.i) || found.set(folder.i, { folder, files: [] }).get(folder.i)).files.push({ p,
      says: short[0].toUpperCase() + (short.length > 110 ? `${short.slice(1, 110).replace(/\s+\S*$/, "")}…` : short.slice(1)) });
  }
  return (P.mainParts = [...found.values()].sort((a, b) => b.files.length - a.files.length).slice(0, 8));
}

/** The app's parts as an everyday place, and what it keeps. */
function picture() {
  const levels = (P.floors ||= floors(P)).levels;
  const like = { Screens: ["The front counter", "what you see and click"], Server: ["The kitchen", "where the work is done"], Data: ["The pantry", "where things are kept"],
    Logic: ["The kitchen", "where the work is done, right in your browser"] };
  const parts = levels.filter((l) => like[l.name]).map((l) => ({ level: l, name: like[l.name][0], says: like[l.name][1] }));
  const kept = P.parts.filter((p) => p.kind === "table" && !p.test && !p.aside).map((p) => ({ p, holds: [...p.says.matchAll(/`([^`]+)`/g)].map((m) => m[1]) }));
  const uses = (P.parts.find((p) => p.kind === "outside")?.kids || []).filter((p) => !p.test).slice(0, 6);
  return { parts, kept, uses };
}

const DRAWN = {
  you: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21c0-4 4-6 8-6s8 2 8 6", user: "M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM4 21c0-4 4-6 8-6s8 2 8 6",
  app: "M8 6l-6 6 6 6M16 6l6 6-6 6", data: "M4 6c0-4 16-4 16 0s-16 4-16 0v12c0 4 16 4 16 0V6M4 12c0 4 16 4 16 0", screen: "M2 4h20v13H2zM8 21h8M12 17v4",
  pointer: "M5 3l14 8-6 2-3 6z", pencil: "M4 20l1-5L16 4l4 4L9 19zM14 6l4 4", lock: "M5 11h14v10H5zM8 11V8a4 4 0 0 1 8 0v3", key: "M8 19a5 5 0 1 1 0-10 5 5 0 0 1 0 10zM12 11l9-8M18 6l3 3",
  shuffle: "M3 7h4l10 10h4M3 17h4l3-3M14 10l3-3h4M18 4l3 3-3 3M18 14l3 3-3 3", search: "M11 18a7 7 0 1 1 0-14 7 7 0 0 1 0 14zM16 16l5 5", plus: "M12 5v14M5 12h14",
  trash: "M4 7h16M9 7V4h6v3M6 7l1 14h10l1-14", out: "M10 4H4v16h6M15 8l5 4-5 4M20 12H9", warn: "M12 4l10 17H2zM12 10v5M12 18v.5", up: "M12 16V4M6 10l6-6 6 6M4 20h16",
  send: "M3 11l18-8-8 18-2-8z", book: "M4 5c3-2 6-1 8 1 2-2 5-3 8-1v14c-3-2-6-1-8 1-2-2-5-3-8-1zM12 6v14", gear: "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M19 5l-2 2M7 17l-2 2",
  chat: "M4 4h16v12H9l-5 4z", wallet: "M3 7h18v13H3zM3 7l13-4v4M16 13h2", menu: "M4 6h16M4 12h16M4 18h16", grid: "M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z",
};
const icon = (name) => `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${DRAWN[name] || DRAWN.pointer}"/></svg>`;
const OF_KIND = { join: "user", see: "search", add: "plus", edit: "pencil", remove: "trash", upload: "up", search: "search", send: "send", page: "screen", data: "data" };
const iconFor = (f) => (f.title === "Sign out" ? "out" : f.title === "Sign in" ? "key" : OF_KIND[f.kind]);
// A button's picture, going by the words on it.
const BY_WORD = [[/setting|option|config/i, "gear"], [/lesson|academy|learn|guide|help|note|book|level|doc/i, "book"], [/chat|forum|message|contact|mail/i, "chat"], [/wallet|shop|pay|buy|sell|cart|price/i, "wallet"],
  [/search|inspect|find|investigat/i, "search"], [/menu|list|log/i, "menu"], [/add|new|create/i, "plus"], [/delete|remove|trash/i, "trash"], [/terminal|command|code|console/i, "app"], [/job|board|tree|grid|sandbox|dashboard/i, "grid"],
  [/profile|account|passport|sign|user/i, "user"], [/save|send|check|run|play|start/i, "send"]];
const PLACES_ON_THE_WAY = [["you", "You"], ["app", "The app"], ["data", "What it keeps"], ["see", "What you see"]];

let chosen = null, playedStep = 0, player = 0;  // the feature that is open, the step it is on, and the timer while it plays

const stopPlaying = () => { clearInterval(player); player = 0; };

/** One feature, played through one step at a time. */
function stage(f) {
  const by = f.by[Math.min(f.of || 0, f.by.length - 1)], steps = journey(by);
  playedStep = Math.max(0, Math.min(playedStep, steps.length - 1));
  const [where, picture, words] = steps[playedStep], used = new Set(steps.map((s) => s[0])), road = PLACES_ON_THE_WAY.filter(([key]) => used.has(key));
  const here = road.findIndex(([key]) => key === where);
  return `<button type="button" class="quiet" data-feature="">‹ All features</button>` +
    `<div class="title">${icon(iconFor(f))}<h2>${esc(f.title)}</h2></div>` +
    (f.by.length > 1 ? `<div class="ways">${f.by.map((h, n) => `<button type="button" data-way="${n}" aria-pressed="${h === by}">${esc(h.p.name)}</button>`).join("")}</div>` : "") +
    `<div class="road" style="--stops:${road.length}; --here:${here}"><i></i>${road.map(([key, name], n) => `<div class="${n === here ? "on" : ""}">${icon(key === "see" ? "screen" : key)}<span>${name}</span></div>`).join("")}</div>` +
    `<div class="now" aria-live="polite">${icon(picture)}<p>${rich(words)}</p></div>` +
    `<div class="steps">${steps.map((one, n) => `<button type="button" data-spot="${n}" aria-label="Step ${n + 1}" class="${n === playedStep ? "on" : n < playedStep ? "done" : ""}">${n + 1}</button>`).join("")}</div>` +
    `<div class="controls"><button type="button" data-spot="${playedStep - 1}"${playedStep ? "" : " disabled"}>Back</button>` +
    `<button type="button" class="main" data-play>${player ? "Pause" : playedStep + 1 < steps.length ? "Play" : "Play again"}</button>` +
    `<button type="button" data-spot="${playedStep + 1}"${playedStep + 1 < steps.length ? "" : " disabled"}>Next</button></div>` +
    `<p class="under"><button type="button" class="quiet" data-go="${by.p.i}">Show the code: ${esc(by.p.name)}</button><small>Recognised ${f.sure}.</small></p>`;
}

const tile = (f) => `<button type="button" class="tile" data-feature="${esc(f.title)}">${icon(iconFor(f))}<b>${esc(f.title)}</b><small>${f.by.some((h) => h.guarded) ? "signed in only" : `${journey(f.by[0]).length} steps`}</small></button>`;

/** The whole view: a tile for each feature, one of them being played, or the same on one page. */
function overview() {
  const box = $("overview");
  if (box.hidden) return stopPlaying();
  const found = features(), { parts, kept, uses } = picture(), all = found.filter((f) => f.kind !== "data"), data = found.filter((f) => f.kind === "data");
  const main = all.filter((f) => f.kind !== "page"), pages = all.filter((f) => f.kind === "page");
  const playing = !summary && chosen?.project === P.name && found.find((f) => f.title === chosen.title);
  if (playing) { playing.of = chosen.way; box.innerHTML = `<article class="stage">${stage(playing)}</article>`; return; }
  stopPlaying();
  const kind = (n) => (n.level.cards[0].kind === "table" ? "table" : "file");
  const top = `<div class="bar">${summary ? `<button type="button" data-summary="">‹ Features</button><button type="button" class="main" data-print>Print or save as PDF</button>`
    : `<button type="button" data-summary="1">One-page summary</button>`}</div>` +
    `<h2>${esc(P.root.name)}</h2><p class="what">${P.root.says ? rich(P.root.says) : "This project doesn't say what it is for."}</p>`;
  const place = parts.length ? `<h3>How it's put together</h3><ul class="places">${parts.map((n) => `<li>${icon({ Screens: "screen", Data: "data" }[n.level.name] || "app")}<b>${n.name}</b><span>${n.says}</span><small>${many(n.level.cards.length, kind(n))}</small></li>`).join("")}</ul>` : "";
  const memory = kept.length ? `<h3>What it remembers</h3><ul class="kept">${kept.slice(0, summary ? 8 : kept.length).map((k) => `<li><button type="button" data-go="${k.p.i}">${esc(k.p.name)}</button> ${k.holds.length ? esc(listed(k.holds)) : ""}</li>`).join("")}${summary && kept.length > 8 ? `<li>…and ${kept.length - 8} more</li>` : ""}</ul>` : "";
  const help = uses.length ? `<h3>Ready-made code it relies on</h3><p>${esc(listed(uses.map((u) => u.name)))}</p>` : "";
  // With no web addresses to go by, show what can be clicked and what the authors say each part is for.
  const buttons = found.length ? [] : clicks().slice(0, summary ? 16 : 40), made = found.length ? [] : mainParts();
  const click = !buttons.length ? "" : summary ? `<ul class="can">${buttons.map((c) => `<li>${esc(c.name)}</li>`).join("")}</ul>`
    : `<div class="tiles">${buttons.map((c) => `<button type="button" class="tile" data-go="${c.page.i}">${icon(BY_WORD.find(([words]) => words.test(c.name))?.[1])}<b>${esc(c.name)}</b>${c.more ? `<small>${esc(c.more)}</small>` : ""}</button>`).join("")}</div>`;
  const row = (f) => `<li><button type="button" data-go="${f.p.i}">${esc(f.p.name)}</button> ${rich(f.says)}</li>`;
  const inside = made.length ? `<h3>Its main parts, in the authors' words</h3>${made.slice(0, summary ? 5 : 8).map((g, n) => {  // the summary has to stay on one sheet
    const name = esc(g.folder.path || P.root.name);
    return summary ? `<h4>${name}</h4><ul class="kept">${g.files.slice(0, 2).map(row).join("")}</ul>`
      : `<details class="group"${n ? "" : " open"}><summary><b>${name}</b><small>${many(g.files.length, "file")}</small></summary><ul class="kept">${g.files.slice(0, 40).map(row).join("")}</ul></details>`;
  }).join("")}` : "";
  const none = click ? `${click}<p>These are the buttons written into its pages. Ones that are made while the app runs aren't listed.</p>`
    : `<p class="none">BluePrint couldn't recognise any features here. It finds them where the code answers a web address, or from the buttons on its pages.</p>`;
  if (summary) {
    box.innerHTML = `<article class="sheet">${top}<h3>What you can do</h3>${all.length ? `<ul class="can">${all.slice(0, 22).map((f) => `<li>${esc(f.title)}${f.by.some((h) => h.guarded) ? " <small>(signed in)</small>" : ""}</li>`).join("")}${all.length > 22 ? `<li>…and ${all.length - 22} more</li>` : ""}</ul>` : data.length ? "" : none}` +
      (data.length ? `<p>Behind the scenes, it also answers ${many(data.length, "request")} for information.</p>` : "") +
      `${place}${inside}${memory}${help}<p class="foot">Made with BluePrint from the code itself. It may miss things the code doesn't show plainly.</p></article>`;
    return;
  }
  const behind = data.length ? `<details class="behind"><summary>Behind the scenes: ${many(data.length, "request")} for information, made by the screens or other programs</summary><div class="tiles">${data.map(tile).join("")}</div></details>` : "";
  box.innerHTML = `<article>${top}<h3>What you can do</h3>${all.length ? `<p>Pick one and watch what happens.</p><div class="tiles">${main.map(tile).join("")}</div>` +
    (pages.length ? `<h4>Pages you can visit</h4><div class="tiles">${pages.map(tile).join("")}</div>` : "") : data.length ? "" : none}${behind}${place}${inside}${memory}${help}</article>`;
}

/** Move on by itself, a step at a time, and stop at the last one. */
function play() {
  if (player) { stopPlaying(); return overview(); }
  if (!$("overview").querySelector(".controls button:last-child:not(:disabled)")) playedStep = 0;
  player = setInterval(() => {
    playedStep++;
    overview();
    if (!$("overview").querySelector(".controls button:last-child:not(:disabled)")) { stopPlaying(); overview(); }
  }, 2600);
  overview();
}

document.addEventListener("click", (e) => {
  const button = e.target.closest("button");
  if (!button) return;
  const data = button.dataset;
  if (data.summary !== undefined) { summary = !!data.summary; overview(); $("overview").scrollTop = 0; }
  if (data.feature !== undefined) { stopPlaying(); chosen = data.feature ? { project: P.name, title: data.feature, way: 0 } : null; playedStep = 0; overview(); $("overview").scrollTop = 0; }
  if (data.way !== undefined) { stopPlaying(); chosen.way = +data.way; playedStep = 0; overview(); }
  if (data.spot !== undefined) { stopPlaying(); playedStep = +data.spot; overview(); }
  if (data.play !== undefined) play();
  if (data.print !== undefined) print();
  if (data.go && button.closest("#overview")) { stopPlaying(); showView("universe"); }  // deeper: from the story to the code
});

document.addEventListener("keydown", (e) => {
  if ($("overview").hidden || e.target === $("search") || e.target.closest("#panel") || e.metaKey || e.ctrlKey || e.altKey) return;
  const move = { ArrowLeft: -1, ArrowRight: 1 }[e.key];
  if (chosen && !summary && (move || e.key === "Escape")) {
    e.preventDefault(); stopPlaying();
    if (move) playedStep += move; else chosen = null;
    overview();
  }
  if (/^Arrow|^[+=-]$|^Escape$/.test(e.key)) e.stopImmediatePropagation();  // the map behind stays where it is
});
