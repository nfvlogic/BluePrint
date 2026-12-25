"use strict";

// "What it does": the app's features in everyday words, and the same on one page to print. A feature is recognised where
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

/** What happens, from the person's click to what they see. */
function journey(h) {
  const steps = [], source = `${h.head}\n${h.body}`, has = (pattern) => h.facts.some(([, words]) => pattern.test(words));
  steps.push(h.fields.length ? `You fill in ${listed(h.fields.map((f) => `\`${f}\``))} and send it.` : h.posts ? `You send something to \`${h.address}\`.` : `You open \`${h.address}\`.`);
  if (h.guarded) steps.push("The app first checks that you are signed in. If you aren't, you don't get any further.");
  if (/check_password_hash|checkpw|bcrypt\.compare|verify_password/.test(source)) steps.push("It checks your password against the scrambled copy it kept.");
  if (/generate_password_hash|hashpw|bcrypt\.hash/.test(source)) steps.push("It scrambles your password before keeping it, so it can't simply be read.");
  const says = { reads: (t) => `It looks in the \`${t}\` records.`, adds: (t) => `It saves a new record in \`${t}\`.`, changes: (t) => `It updates a record in \`${t}\`.`,
    removes: (t) => `It removes a record from \`${t}\`.`, deletes: (t) => `It removes a record from \`${t}\`.` };
  for (const verb of Object.keys(says)) for (const [v, table] of h.touched) if (v === verb) steps.push(says[verb](table));
  if (has(/^Sets `[\w.]*session/i)) steps.push("It remembers who you are for your next click.");
  else if (has(/^Empties `[\w.]*session/i)) steps.push("It forgets who you are.");
  if (/\bflash\(|\babort\(|\braise\b|status\(4\d\d\)/.test(h.body)) steps.push("If something is wrong, it stops and says so.");
  const page = h.body.match(/(?:render_template|res\.render)\(\s*["']([^"']+)["']/), sent = /\bredirect\(/.test(h.body);
  if (page && sent) steps.push(`You're sent on when it works, or shown the \`${page[1]}\` screen.`);
  else if (page) steps.push(`You're shown the \`${page[1]}\` screen.`);
  else if (sent) steps.push("You're sent on to another page.");
  else if (/jsonify|res\.json|c\.JSON/.test(h.body)) steps.push("It answers with data, for another program or a script to show.");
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

/** The whole view: the stories, or the same on one page. */
function overview() {
  const box = $("overview");
  if (box.hidden) return;
  const found = features(), { parts, kept, uses } = picture(), all = found.filter((f) => f.kind !== "data"), data = found.filter((f) => f.kind === "data");
  const main = all.filter((f) => f.kind !== "page"), pages = all.filter((f) => f.kind === "page");
  const kind = (n) => (n.level.cards[0].kind === "table" ? "table" : "file");
  const top = `<div class="bar">${summary ? `<button type="button" data-summary="">‹ Stories</button><button type="button" class="main" data-print>Print or save as PDF</button>`
    : `<button type="button" data-summary="1">One-page summary</button>`}</div>` +
    `<h2>${esc(P.root.name)}</h2><p class="what">${P.root.says ? rich(P.root.says) : "This project doesn't say what it is for."}</p>`;
  const place = parts.length ? `<h3>How it's put together</h3><ul class="places">${parts.map((n) => `<li><b>${n.name}</b><span>${n.says}</span><small>${many(n.level.cards.length, kind(n))}</small></li>`).join("")}</ul>` : "";
  const memory = kept.length ? `<h3>What it remembers</h3><ul class="kept">${kept.slice(0, summary ? 8 : kept.length).map((k) => `<li><button type="button" data-go="${k.p.i}">${esc(k.p.name)}</button> ${k.holds.length ? esc(listed(k.holds)) : ""}</li>`).join("")}${summary && kept.length > 8 ? `<li>…and ${kept.length - 8} more</li>` : ""}</ul>` : "";
  const help = uses.length ? `<h3>Ready-made code it relies on</h3><p>${esc(listed(uses.map((u) => u.name)))}</p>` : "";
  // With no web addresses to go by, show what can be clicked and what the authors say each part is for.
  const buttons = found.length ? [] : clicks().slice(0, summary ? 16 : 40), made = found.length ? [] : mainParts();
  const click = buttons.length ? `<ul class="clicks${summary ? " can" : ""}">${buttons.map((c) => `<li><b>${esc(c.name)}</b>${c.more && !summary ? `<span>${esc(c.more)}</span>` : ""}</li>`).join("")}</ul>` : "";
  const inside = made.length ? `<h3>Its main parts, in the authors' words</h3>${made.slice(0, summary ? 5 : 8).map((g) => {  // the summary has to stay on one sheet
    const shown = g.files.slice(0, summary ? 2 : 40);
    return `<h4>${esc(g.folder.path || P.root.name)}</h4><ul class="kept">${shown.map((f) => `<li><button type="button" data-go="${f.p.i}">${esc(f.p.name)}</button> ${rich(f.says)}</li>`).join("")}</ul>`;
  }).join("")}` : "";
  const none = click ? `${click}<p>These are the buttons written into its pages. Ones that are made while the app runs aren't listed.</p>`
    : `<p class="none">BluePrint couldn't recognise any features here. It finds them where the code answers a web address, or from the buttons on its pages.</p>`;
  if (summary) {
    box.innerHTML = `<article class="sheet">${top}<h3>What you can do</h3>${all.length ? `<ul class="can">${all.slice(0, 22).map((f) => `<li>${esc(f.title)}${f.by.some((h) => h.guarded) ? " <small>(signed in)</small>" : ""}</li>`).join("")}${all.length > 22 ? `<li>…and ${all.length - 22} more</li>` : ""}</ul>` : data.length ? "" : none}` +
      (data.length ? `<p>Behind the scenes, it also answers ${many(data.length, "request")} for information.</p>` : "") +
      `${place}${inside}${memory}${help}<p class="foot">Made with BluePrint from the code itself. It may miss things the code doesn't show plainly.</p></article>`;
    return;
  }
  const card = (f) => `<details class="feature"><summary><b>${esc(f.title)}</b>${f.by.some((h) => h.guarded) ? "<em>signed in</em>" : ""}</summary>` +
    f.by.map((h) => `<ol>${journey(h).map((s) => `<li>${rich(s)}</li>`).join("")}</ol><button type="button" data-go="${h.p.i}">Show the code: ${esc(h.p.name)}</button>`).join("") +
    `<small>Recognised ${f.sure}.</small></details>`;
  const behind = data.length ? `<details class="behind"><summary>Behind the scenes: ${many(data.length, "request")} for information, made by the screens or other programs</summary>${data.map(card).join("")}</details>` : "";
  box.innerHTML = `<article>${top}<h3>What you can do</h3>${all.length ? `<p>Open one to follow what happens.</p>${main.map(card).join("")}` +
    (pages.length ? `<h4>Pages you can visit</h4>${pages.map(card).join("")}` : "") : data.length ? "" : none}${behind}${place}${inside}${memory}${help}</article>`;
  box.scrollTop = 0;
}

document.addEventListener("click", (e) => {
  const button = e.target.closest("button");
  if (!button) return;
  if (button.dataset.summary !== undefined) { summary = !!button.dataset.summary; overview(); }
  if (button.dataset.print !== undefined) print();
  if (button.dataset.go && button.closest("#overview")) showView("universe");  // deeper: from the story to the code
});
