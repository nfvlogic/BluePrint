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
  const found = [], stories = P.stories || {};
  const answers = (p) => stories[p.i] || p.kind === "route" || (P.facts[p.i] || []).some(([, words]) => /^(a visit|something sent) to `/i.test(words));
  for (const p of P.parts) {
    const s = stories[p.i];
    if (p.test || p.aside || !(s || ["function", "method", "route"].includes(p.kind))) continue;
    const work = s ? P.parts[s.work] : p, facts = P.facts[work.i] || [];
    const visit = facts.map(([, words]) => words.match(/^(a visit|something sent) to `([^`]+)`(.*)/i)).find(Boolean);
    const named = p.kind === "route" && p.name.match(/^([A-Z]+)\s+(\/\S*)$/);
    if (!s && !visit && !named) continue;
    // Where the server's addresses were read, any other `api.get("/…")` in a script is the front end asking, not answering.
    if (!s && p.kind === "route" && /\.[mc]?[jt]sx?$/i.test(p.file?.name || "") && Object.keys(stories).length) continue;
    const lines = textOf(work);
    let top = work.line - 1;
    while (top > 0 && /^\s*@/.test(lines[top - 1])) top--;
    const head = lines.slice(top, work.line + 1).join("\n"), body = lines.slice(work.line - 1, work.end).join("\n");
    // What it does itself, and what the functions it calls do for it.
    const helpers = P.links.filter((l) => within(work, l.a) && !within(work, l.b) && ["function", "method"].includes(P.parts[l.b].kind) && !answers(P.parts[l.b])).map((l) => P.parts[l.b]);
    const touched = new Map();
    for (const q of [work, ...helpers]) for (const [, words] of P.facts[q.i] || []) {
      const m = words.match(/^(Reads|Adds to|Changes|Removes from|Deletes from) the `([^`]+)` table/i);
      const verb = m?.[1].toLowerCase().split(" ")[0], key = m && `${verb} ${m[2]}`;
      if (m && !touched.has(key)) touched.set(key, [verb, m[2], q]);  // and which function does it
    }
    for (const [verb, thing, , part] of s?.does || []) if (!touched.has(`${verb} ${thing}`)) touched.set(`${verb} ${thing}`, [verb, thing, P.parts[part]]);
    const fields = s?.fields.length ? s.fields.map(([name]) => name) : facts.flatMap(([, words]) => (/from (the form|the JSON|the files)/i.test(words) ? [...words.matchAll(/`([^`]+)`/g)].map((m) => m[1]) : []));
    const address = s ? s.a : named ? named[2] : visit[2];
    const posts = s ? s.v.some((v) => v !== "GET") : named ? named[1] !== "GET" : visit[1].toLowerCase() === "something sent" || /form sent/i.test(visit[3]);
    const words = address.split("/").filter((w) => w && !/^([:<{]|api$|v\d+$)/.test(w)).join(" ");
    // A class that makes a page says what it does in its name: `BookDetail`. An Express address says it in itself.
    const name = p.kind === "route" ? words : p.kind === "class" ? p.name.replace(/View$/, "").replace(/([a-z])([A-Z])/g, "$1 $2").toLowerCase() : p.name;
    found.push({ helpers, p: work, story: s, facts, head, body, top, fields: posts ? fields : [], posts, touched: [...touched.values()], address,
      verb: s ? (s.v.length === 1 ? s.v[0] : "") : named ? named[1] : "", name,
      guarded: !!s?.g || /@[\w.]*(login_required|requires_auth|require_login|jwt_required)\b/.test(head) || /logged in/i.test(visit?.[3] || "") });
  }
  // Showing an empty form and receiving it are one thing to the person doing it.
  const sent = new Set(found.filter((h) => h.story && h.posts && !h.story.v.includes("GET") && h.story.file >= 0).map((h) => `${h.address} ${h.story.file}`));
  return found.filter((h) => !(h.story && !h.posts && sent.has(`${h.address} ${h.story.file}`)));
}

const spaced = (name) => name.replace(/([a-z])([A-Z])/g, "$1 $2").replace(/_/g, " ").toLowerCase();  // `BookInstance`

// Signing in through someone else's service, and the things one person does to another or to a post.
const SERVICE = /^\/auth\/(facebook|twitter|google|github|apple|linkedin|microsoft)$/i, TOWARDS = /\/(follow|unfollow|like|unlike|block|unblock|subscribe|unsubscribe)\/[:<](?:\w+:)?(\w+)>?$/i;

/** What a person would call the thing this function lets them do. */
function feature(h) {
  const found = featureOf(h);
  // A function with nothing to tell, such as the one a sign-in service calls back, is not listed among what you can do.
  if (h.story && ["page", "send", "data"].includes(found.kind) && !tale(h).length && !h.story.says.length) return { ...found, kind: "data" };
  return found;
}

function featureOf(h) {
  const said = `${h.name} ${h.address}`, table = (verb) => h.touched.find(([v]) => v === verb)?.[1];
  const about = (verbs) => h.name.replace(verbs, "").replace(/[_\-/]+/g, " ").trim().toLowerCase();
  const thing = (verb, words, t = table(verb)) => spaced(t ? one(t) : one(about(words)) || one(h.touched[0]?.[1] || "") || "item");
  const did = (kind, title, sure) => ({ kind, title, sure: sure ? "from what it does with the database" : "from its name" });
  const words = about(/(?<=.)[_ ]page$/i) || "home", plain = words[0].toUpperCase() + words.slice(1);
  // With no table to say what is edited or deleted, the function's own name is better than a guess.
  const named = (kind) => did(kind, plain, false);
  if (LOG_OUT.test(said)) return { kind: "join", title: "Sign out", sure: "from its name" };
  if (SIGN_UP.test(said)) return { kind: "join", title: "Create an account", sure: "from its name" };
  if (LOG_IN.test(said)) return { kind: "join", title: "Sign in", sure: "from its name" };
  const service = h.story && h.address.match(SERVICE)?.[1], towards = h.story && h.posts && h.address.match(TOWARDS);
  if (service) return { kind: "join", title: `Sign in with ${service[0].toUpperCase()}${service.slice(1).toLowerCase()}`, sure: "from its name" };
  if (towards) {
    const [, act, given] = towards, whom = /^user(name|_?id)?$/i.test(given) ? "user" : given.replace(/_?(id|slug|pk)$/i, "");
    return did("edit", `${act[0].toUpperCase()}${act.slice(1).toLowerCase()} ${whom ? a_(spaced(whom)) : "it"}`, false);
  }
  const removes = table("removes") || table("deletes");
  // `/articles/:slug/favorite`: the last word is what you do to the thing, and `DELETE` takes it back.
  const act = h.story && !removes && table("changes") && h.address.match(/\/[:<][^/]+\/([a-z]+)$/)?.[1];
  if (act && !/^(update|edit|change|delete|remove)$/.test(act)) return did("edit", `${h.verb === "DELETE" ? `Un${act}` : act[0].toUpperCase() + act.slice(1)} ${a_(spaced(one(table("changes"))))}`, true);
  if (removes) return did("remove", `Delete ${a_(spaced(one(removes)))}`, true);
  if (h.verb === "DELETE" || /delete|remove/i.test(h.name)) return h.touched.length ? did("remove", `Delete ${a_(thing("", /delete|remove/i))}`, false) : named("remove");
  const changes = h.posts && table("changes");
  if (/update|edit/i.test(h.name) || h.verb === "PUT" || h.verb === "PATCH") return changes ? did("edit", `Edit ${a_(thing("changes", /update|edit/i))}`, true) : named("edit");
  if (h.posts && (table("adds") || /(^|[_ -])(create|add|new)/i.test(h.name))) return did("add", `Create ${a_(thing("adds", /create|add|new/i))}`, table("adds"));
  if (changes) return did("edit", `Change ${a_(thing("changes", /change|set/i))}`, true);
  if (/request\.files|multer|upload/i.test(`${h.body} ${h.name}`)) return did("upload", "Upload a file", false);
  if (/search/i.test(said)) return did("search", "Search", false);
  // With no form and no button anywhere, it is a request made by a script or another program.
  if (h.posts && !(h.story && !h.story.button && !h.story.fields.length)) {
    // The page's own title says it better than the function's name does.
    const heading = h.address !== "/" && h.story?.page && !h.story.page.includes("…") && h.story.page;
    return did("send", heading || `Send the “${about(/^$/) || "home"}” form`, false);
  }
  if (h.story?.kind === "Detail" && table("reads")) return did("see", `Look at ${a_(spaced(one(table("reads"))))}`, true);
  if (table("reads")) {
    const things = spaced(lot(one(table("reads"))));
    if (h.name === "index" || h.address === "/") return did("see", `See the ${things}`, true);
    // What is in brackets tells one screen from another, so it is left out when it only says the same thing again.
    const known = new Set(things.split(" ").map(one)), more = about(/^$/).split(" ").filter((w) => w && !/^(list|get|all|view|show|page|index)$/.test(w));
    return did("see", `Look at ${things}${more.every((w) => known.has(one(w)) || known.has(one(lot(w)))) ? "" : ` (${more.join(" ")})`}`, true);
  }
  if (h.address === "/") return did("page", "Open the home page", false);
  if (/render_template|res\.render|send_file|send_from_directory/.test(h.body)) return did("page", `Open the “${words}” page`, false);
  return named("data");  // no screen of its own: something the screens or other programs ask for
}

/**
 * What happens, from the person's click to what they see. Each step says where it happens, with its picture, a headline,
 * what that means in everyday words, and the line of code it was read from where there is one.
 */
function journey(h) {
  if (h.steps) return h.steps;
  const steps = [], source = `${h.head}\n${h.body}`, has = (pattern) => h.facts.some(([, words]) => pattern.test(words));
  // The line is looked for in the function itself, or in the one it calls to do that part.
  const step = (where, icon, title, words, mark, part = h.p) => {
    const top = part === h.p ? h.top : part.line - 1, lines = textOf(part).slice(top, part.end);
    const at = mark ? lines.findIndex((line) => mark.test(line)) : -1;
    steps.push({ where, icon, title, words, part: part.i, line: at < 0 ? 0 : top + at + 1, code: at < 0 ? "" : lines[at].trim() });
  };
  const s = h.story, address = `\`${h.address}\``, typed = listed(s?.fields.length ? s.fields.map(([, label]) => label) : h.fields.map((f) => `\`${f}\``));
  if (h.fields.length) step("you", "pencil", "You fill in the form", `You type your ${typed} and press ${s?.button ? `“${s.button}”` : "send"}. That travels to the app at ${address}.`, /request\.(form|json|files)|req\.body|PostForm/);
  else if (h.posts) step("you", "pointer", "You press the button", `Your browser sends a request to ${address}. Think of it as handing the app a note.`, /^@|route\(|\.(post|put|delete|patch)\(/i);
  else step("you", "pointer", "You open the page", `Your browser asks the app for ${address}, the way you would ask for a page in a book.`, /^@|route\(|\.get\(/i);
  if (h.guarded) step("app", "lock", "It checks who you are", "Only people who are signed in get past this point. Anyone else is turned away.", /login_required|requires_auth|require_login|jwt_required/);
  if (/generate_password_hash|hashpw|bcrypt\.hash/.test(source)) step("app", "shuffle", "It scrambles your password", "Only the scrambled version is kept, so your password can't simply be read, even by whoever runs the app.", /generate_password_hash|hashpw|bcrypt\.hash/);
  const says = {
    reads: ["search", "SELECT|\\.query|find", (t, x) => [`It looks up the ${lot(x)}`, `It reads from \`${t}\`, one of the lists the app keeps.`]],
    adds: ["plus", "INSERT|\\.add\\(|create|save", (t, x) => [`It saves a new ${x}`, `A new entry goes into \`${t}\`, so it is still there the next time you come back.`]],
    changes: ["pencil", "UPDATE|save|update", (t, x) => [`It updates the ${x}`, `The old details in \`${t}\` are replaced with the new ones.`]],
    removes: ["trash", "DELETE|delete|remove", (t, x) => [`It deletes the ${x}`, `The entry is taken out of \`${t}\`. It won't be there any more.`]],
  };
  says.deletes = says.removes;
  const kept = (reading) => {
    for (const [verb, [icon, mark, say]] of Object.entries(says).filter(([verb]) => (verb === "reads") === reading)) for (const [v, table, part] of h.touched) {
      const name = `\\b${table.replace(/\W/g, "")}\\b`;  // the table in a database command, or beside a word for what is done
      if (v === verb) step("data", icon, ...say(table, spaced(one(table))), new RegExp(`(FROM|JOIN|INTO|UPDATE)\\s+${name}|(${mark}).*${name}|${name}.*(${mark})`, "i"), part);
    }
  };
  kept(true);
  if (/check_password_hash|checkpw|bcrypt\.compare|verify_password/.test(source)) step("app", "key", "It checks your password", "The app never kept your actual password. It scrambles what you typed in the same way and compares the two.", /check_password_hash|checkpw|bcrypt\.compare|verify_password/);
  kept(false);
  if (REMEMBERS.test(source)) step("app", "user", "It remembers you", "It notes that this browser belongs to you, so you don't have to sign in again on every page.", /session\b.*=/);
  else if (FORGETS.test(source)) step("app", "out", "It forgets you", "It throws away its note of who you are. The next page treats you as a stranger.", /session.*(clear|pop)|logout_user/);
  const wrong = /\bflash\(|\babort\(|\braise\b|status\(4\d\d\)/;
  if (wrong.test(h.body) || s?.says.length) step("app", "warn", "It catches mistakes", s?.says.length ? `If something isn't right, it stops and says so: ${s.says.map((w) => `“${w}”`).join(" ")}` : "If something isn't right, it stops and says so instead of carrying on.", wrong);
  const page = h.body.match(/(?:render_template|res\.render)\(\s*["']([^"']+)["']/), sent = /\bredirect\(/.test(h.body);
  if (page) step("see", "screen", "You see the result", `${sent ? "When it works you're sent on. Otherwise it" : "It"} fills in the \`${page[1]}\` screen and sends it to your browser.`, /render_template|res\.render/);
  else if (sent) step("see", "screen", "You land on the next page", "The app sends your browser on to another page.", /redirect\(/);
  else if (/jsonify|res\.json|c\.JSON/.test(h.body) || /^\s*(from|import) fastapi\b/m.test(P.text[(h.p.file || h.p).i] || "") && /\breturn\b/.test(h.body)) step("see", "screen", "It answers with data", "No page this time: it sends back plain information for a screen or another program to show.", /jsonify|res\.json|c\.JSON|\breturn\b/);
  return (h.steps = steps);
}

/** The whole story in one line, from what happens in the middle of it. */
function short(h) {
  let steps = journey(h).filter((s) => (s.where === "app" || s.where === "data") && s.icon !== "warn");
  // Where something is saved, changed or deleted, that is the point: the looking up on the way there is left out.
  if (steps.some((s) => ["plus", "pencil", "trash"].includes(s.icon))) steps = steps.filter((s) => s.icon !== "search");
  const middle = steps.map((s) => s.title.replace(/^It /, ""));
  if (!middle.length) {  // nothing kept or checked: go by how it ends
    const end = journey(h).at(-1).title;
    return end === "It answers with data" ? "Sends back information." : /^You (see|land)/.test(end) ? "Shows you a page." : "Answers your request.";
  }
  const [a, b] = middle, start = a.match(/^\w+ (up |out )?(the |a new |your )?/)?.[0];  // "looks up the x and the y", said once
  const some = !b || a === b ? a : start && b.startsWith(start) ? `${a} and ${b.slice(start.length)}` : `${a}, then ${b}`;
  return `${some[0].toUpperCase()}${some.slice(1)}.`;
}

// `authenticate("google")` hands you to someone else: only these compare a password.
const CHECKS_PASSWORD = /check_password(_hash)?\(|checkpw|bcrypt\.compare|verify_password|validPassword\(|authenticate\(\s*(request\b|username|["']local(-login)?["'])/;
// Only a note of who you are counts as remembering you: a basket kept in the session does not.
const REMEMBERS = /session(\.|\[["'])\w*(user|uid|auth|account|member|login)\w*(["']\])?\s*=[^=]|login_user\(|\blogin\(request/i;
const FORGETS = /session\.(clear|destroy)\(|session\.pop\(["']\w*(user|uid|auth|account|member|login)|logout_user\(|\blogout\(request|req\.logout\(/i;
const b = (text) => `<b>${esc(text)}</b>`;
const detail = (column) => column.replace(/_id$/i, "").replace(/_/g, " ").toLowerCase();

/** The feature told as a person would tell it, in the words on the app's own pages. */
function tale(h) {
  const s = h.story, said = [];
  if (!s) return said;
  if (h.guarded) said.push(`You need to be signed in${s.mine ? ", and the app checks that this one is yours to change" : s.own ? ", and not everyone who is signed in is allowed" : ""}.`);
  else if (s.own) said.push("Not everyone is allowed to do this.");
  const link = s.from.find(([, words]) => words && words !== "…") || s.from[0];
  const source = [`${h.head}\n${h.body}`, ...h.helpers.map((q) => textOf(q).slice(q.line - 1, q.end).join("\n"))].join("\n");
  const press = s.button ? `press ${b(s.button)}` : "send it";
  const reached = link && (link[1] && link[1] !== "…" ? `choose ${b(link[1])}` : "pick one from the list");
  if (link && reached) said.push(link[0] ? `On ${b(link[0])}, you ${reached}.` : `You ${reached}.`);
  if (h.posts && s.fields.length) said.push(`${s.on && s.on !== link?.[1] ? `On ${b(s.on)}, you` : "You"} fill in ${listed(s.fields.map(([, label]) => b(label)))}, and ${press}.`);
  else if (h.posts && s.button) said.push(`${s.on ? `On ${b(s.on)}, you` : "You"} ${press}.`);
  else if (s.page && !h.posts) said.push(`You see the ${b(s.page)} screen.`);
  const signing = LOG_IN.test(`${h.name} ${h.address}`), joining = SIGN_UP.test(`${h.name} ${h.address}`);
  if (CHECKS_PASSWORD.test(source)) said.push("The app checks your password without ever having kept it as you typed it.");
  if (/generate_password_hash|hashpw|bcrypt\.hash/.test(source)) said.push("Your password is scrambled before it is saved.");
  const done = new Set();
  for (const [verb, table] of h.touched) {
    const thing = spaced(one(table)), columns = (s.writes[table] || []).map(detail);
    if (verb === "adds") said.push(`A new ${b(thing)} is saved${columns.length ? `, with its ${listed(columns.map(esc))}` : ""}.`);
    else if (verb === "changes") said.push(`The ${b(thing)} is updated${columns.length ? `: its ${listed(columns.map(esc))}` : ""}.`);
    else if (verb === "removes" || verb === "deletes") said.push(`The ${b(thing)} is deleted.`);
    else continue;
    done.add(verb);
  }
  if (!done.size && !signing && !joining) {
    const read = [...new Set(h.touched.filter(([verb]) => verb === "reads").map(([, table]) => spaced(lot(one(table)))))];
    if (read.length) said.push(`What you see comes from the ${listed(read.map(b))} the app has saved.`);
  }
  // Signing in often empties the old session first, so it only counts as signing out when nothing new is written.
  if (REMEMBERS.test(source)) said.push("From then on, it remembers that you're signed in.");
  else if (FORGETS.test(source)) said.push("It forgets who you are, so you're signed out.");
  if (s.to) said.push(`Then you land on ${b(s.to)}.`);
  return said;
}

const taleBox = (h) => {
  const said = tale(h), stops = h.story?.says || [];
  return said.length || stops.length ? `<div class="tale"><p>${said.join(" ")}</p>${stops.length ? `<h5>What can stop you</h5><ul>${stops.map((w) => `<li>“${esc(w)}”</li>`).join("")}</ul>` : ""}</div>` : "";
};

/** Which features each file, folder and function takes part in: follow the work from every address. */
function usedBy() {
  if (P.usedBy) return P.usedBy;
  const used = new Map(), out = new Map(), starts = new Set(Object.keys(P.stories || {}).map(Number));
  for (const l of P.links) (out.get(l.a) || out.set(l.a, []).get(l.a)).push(l.b);
  for (const f of features()) for (const h of f.by) {
    const seen = new Set();
    let now = [h.p.i, ...(h.story?.file >= 0 ? [h.story.file] : [])];
    for (let depth = 0; depth < 4 && now.length; depth++) {
      const next = [];
      for (const i of now) {
        if (seen.has(i)) continue;
        seen.add(i);
        // Not into another address's function: a link to it is a way there, not work done for this one.
        for (const to of out.get(i) || []) if (!starts.has(to) && !P.parts[to].test && !/\.(css|s[ac]ss|png|jpe?g|gif|svg|ico|woff2?)$/i.test(P.parts[to].name) && !(P.parts[to].kind === "file" && /\.html?$/i.test(P.parts[to].name) && depth)) next.push(to);
      }
      now = next;
    }
    for (const i of seen) for (let q = P.parts[i]; q && q.i > 0; q = P.parts[q.parent]) (used.get(q.i) || used.set(q.i, new Set()).get(q.i)).add(f.title);
  }
  return (P.usedBy = used);
}

const chips = (titles) => `<span class="chips">${titles.map((t) => `<button type="button" data-feature="${esc(t)}">${esc(t)}</button>`).join("")}</span>`;

/** The whole app in a few sentences. */
function nutshell(found, kept) {
  if (!found.length || !P.stories || !Object.keys(P.stories).length) return "";
  const can = found.filter((f) => f.kind !== "data" && f.kind !== "page").map((f) => f.title[0].toLowerCase() + f.title.slice(1));
  const screens = [...new Set(Object.values(P.stories).map((s) => s.page).filter(Boolean))];
  const things = kept.map((k) => spaced(lot(one(k.name))));
  return `<div class="nutshell"><h3>In a nutshell</h3><p>${can.length ? `With it, people can ${listed(can.slice(0, 7).map(esc))}${can.length > 7 ? ", and more" : ""}.` : "It answers requests for pages and information."}` +
    `${screens.length ? ` It has ${many(screens.length, "screen")}: ${listed(screens.slice(0, 6).map(b))}${screens.length > 6 ? " and others" : ""}.` : ""}` +
    `${things.length ? ` Behind them, it remembers ${listed(things.slice(0, 6).map(b))}.` : ""}</p></div>`;
}

/** Each folder: what it holds, and which features pass through it. */
function byFolder() {
  const used = usedBy(), rows = P.parts.filter((p) => p.kind === "folder" && !p.test && !p.aside && used.has(p.i)).slice(0, 14);
  return rows.length ? `<h3>Folder by folder</h3><ul class="folders">${rows.map((p) => `<li><button type="button" data-go="${p.i}">${esc(p.path)}</button><p>${p.from === "none" ? "" : rich(first(p.says))}</p>${chips([...used.get(p.i)].slice(0, 9))}</li>`).join("")}</ul>` : "";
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
  const kept = P.parts.filter((p) => p.kind === "table" && !p.test && !p.aside).map((p) => ({ p, name: p.name, holds: [...p.says.matchAll(/`([^`]+)`/g)].map((m) => m[1]) }));
  // Django's and Mongoose's kept things are written as classes, not as SQL tables.
  for (const s of Object.values(P.stories || {})) for (const [name, holds] of Object.entries(s.keeps))
    if (!kept.some((k) => k.name.toLowerCase() === name.toLowerCase())) kept.push({ p: P.parts[s.does.find((d) => d[1] === name)[3]], name, holds });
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

/** One feature, played through one step at a time, with the whole story underneath. */
function stage(f) {
  const by = f.by[Math.min(f.of || 0, f.by.length - 1)], steps = journey(by);
  playedStep = Math.max(0, Math.min(playedStep, steps.length - 1));
  const now = steps[playedStep], used = new Set(steps.map((s) => s.where)), road = PLACES_ON_THE_WAY.filter(([key]) => used.has(key));
  const here = road.findIndex(([key]) => key === now.where), more = playedStep + 1 < steps.length;
  const all = features().filter((g) => g.kind !== "data" || f.kind === "data"), at = all.findIndex((g) => g.title === f.title);
  const beside = (g, words) => (g ? `<button type="button" data-feature="${esc(g.title)}">${words(esc(g.title))}</button>` : "<span></span>");
  return `<button type="button" class="quiet" data-feature="">‹ All features</button>` +
    `<div class="title">${icon(iconFor(f))}<h2>${esc(f.title)}</h2></div><p class="short">${rich(short(by))}</p>` +
    (f.by.length > 1 ? `<div class="ways">${f.by.map((h, n) => `<button type="button" data-way="${n}" aria-pressed="${h === by}">${esc(h.p.name)}</button>`).join("")}</div>` : "") +
    taleBox(by) + `<h4>Step by step</h4>` +
    `<div class="road" style="--stops:${road.length}; --here:${here}"><i></i>${road.map(([key, name], n) => `<div class="${n === here ? "on" : ""}">${icon(key === "see" ? "screen" : key)}<span>${name}</span></div>`).join("")}</div>` +
    `<div class="now${player ? " playing" : ""}" aria-live="polite"><small>Step ${playedStep + 1} of ${steps.length}</small><div>${icon(now.icon)}<h3>${esc(now.title)}</h3><p>${rich(now.words)}</p></div></div>` +
    `<div class="controls"><button type="button" data-spot="${playedStep - 1}"${playedStep ? "" : " disabled"}>Back</button>` +
    `<button type="button" class="main" data-play>${player ? "Pause" : more ? "Play" : "Play again"}</button>` +
    `<button type="button" data-spot="${playedStep + 1}"${more ? "" : " disabled"}>Next</button></div>` +
    `<h4>The whole story</h4><ol class="story-line">${steps.map((s, n) => `<li class="${n === playedStep ? "on" : n < playedStep ? "done" : ""}"><button type="button" data-spot="${n}"${n === playedStep ? ' aria-current="step"' : ""}><i>${n + 1}</i>${esc(s.title)}</button>` +
      (n === playedStep && s.line ? `<button type="button" class="in-code" data-go="${s.part}" data-at="${s.line}"><small>In the code, line ${s.line}</small><code>${esc(s.code.length > 90 ? `${s.code.slice(0, 90)}…` : s.code)}</code></button>` : "") + `</li>`).join("")}</ol>` +
    `<div class="beside">${beside(all[at - 1], (t) => `‹ ${t}`)}${beside(all[at + 1], (t) => `${t} ›`)}</div>` +
    `<p class="under"><button type="button" class="quiet" data-go="${by.p.i}">Show all the code: ${esc(by.p.name)}</button><small>Recognised ${f.sure}.</small></p>`;
}

const tile = (f) => `<button type="button" class="tile" data-feature="${esc(f.title)}">${icon(iconFor(f))}<b>${esc(f.title)}</b><small>${rich(short(f.by[0]))}</small>${f.by.some((h) => h.guarded) ? `<em>${icon("lock")}Signed in</em>` : ""}</button>`;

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
  const gist = nutshell(found, kept);
  const place = parts.length ? `<h3>How it's put together</h3><ul class="places">${parts.map((n) => `<li>${icon({ Screens: "screen", Data: "data" }[n.level.name] || "app")}<b>${n.name}</b><span>${n.says}</span><small>${many(n.level.cards.length, kind(n))}</small></li>`).join("")}</ul>` : "";
  const memory = kept.length ? `<h3>What it remembers</h3><ul class="kept">${kept.slice(0, summary ? 8 : kept.length).map((k) => `<li><button type="button" data-go="${k.p.i}">${esc(k.name)}</button> ${k.holds.length ? esc(listed(k.holds)) : ""}</li>`).join("")}${summary && kept.length > 8 ? `<li>…and ${kept.length - 8} more</li>` : ""}</ul>` : "";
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
    box.innerHTML = `<article class="sheet">${top}${gist}<h3>What you can do</h3>${all.length ? `<ul class="can">${all.slice(0, 22).map((f) => `<li>${esc(f.title)}${f.by.some((h) => h.guarded) ? " <small>(signed in)</small>" : ""}</li>`).join("")}${all.length > 22 ? `<li>…and ${all.length - 22} more</li>` : ""}</ul>` : data.length ? "" : none}` +
      (data.length ? `<p>Behind the scenes, it also answers ${many(data.length, "request")} for information.</p>` : "") +
      `${place}${inside}${memory}${help}<p class="foot">Made with BluePrint from the code itself. It may miss things the code doesn't show plainly.</p></article>`;
    return;
  }
  const behind = data.length ? `<details class="behind"><summary>Behind the scenes: ${many(data.length, "request")} for information, made by the screens or other programs</summary><div class="tiles">${data.map(tile).join("")}</div></details>` : "";
  box.innerHTML = `<article>${top}${gist}<h3>What you can do</h3>${all.length ? `<p>Pick one and watch what happens.</p><div class="tiles">${main.map(tile).join("")}</div>` +
    (pages.length ? `<h4>Pages you can visit</h4><div class="tiles">${pages.map(tile).join("")}</div>` : "") : data.length ? "" : none}${behind}${place}${byFolder()}${inside}${memory}${help}</article>`;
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

/** Light up one line in the panel's code, opening a folded file first if need be. */
function showLine(at) {
  const light = () => {
    const line = document.querySelector(`#story [data-n="${at}"]`);
    if (line) { line.classList.add("here"); line.scrollIntoView({ block: "center" }); }
    return line;
  };
  setTimeout(() => {
    if (light()) return;
    const folded = document.querySelector("#story details[data-code]");
    if (folded) { folded.open = true; setTimeout(light, 200); }
  }, 350);
}

document.addEventListener("click", (e) => {
  const button = e.target.closest("button");
  if (!button) return;
  const data = button.dataset;
  if (data.summary !== undefined) { summary = !!data.summary; overview(); $("overview").scrollTop = 0; }
  if (data.feature !== undefined) {
    stopPlaying(); chosen = data.feature ? { project: P.name, title: data.feature, way: 0 } : null; playedStep = 0; summary = false;
    if ($("overview").hidden) showView("overview"); else overview();
    $("overview").scrollTop = 0;
  }
  if (data.way !== undefined) { stopPlaying(); chosen.way = +data.way; playedStep = 0; overview(); }
  if (data.spot !== undefined) { stopPlaying(); playedStep = +data.spot; overview(); }
  if (data.play !== undefined) play();
  if (data.print !== undefined) print();
  if (data.go && button.closest("#overview")) {  // deeper: from the story to the code, to its line where there is one
    stopPlaying(); showView("universe");
    if (data.at) showLine(data.at);
  }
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
