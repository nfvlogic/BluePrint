"use strict";

// "Learn this app": a short path through a Flask app, told with its own code. Each stop is worked out from what the code
// says. The reasons given are the usual ones for Flask and are labelled so; the author's own words are kept apart.

let lesson = -1;  // the stop that is showing
const LONGEST = 24;  // lines of code shown at once

/** The stops of the open project. None when it isn't a Flask app. */
function lessons() {
  return (P.lessons ||= study());
}

function study() {
  const own = (p) => !p.test && !p.aside && !p.path.startsWith("outside:");
  const files = P.parts.filter((p) => p.kind === "file" && own(p));
  const python = files.filter((p) => p.name.endsWith(".py"));
  const lines = (f) => textOf(f);
  const at_ = (f, pattern, from = 0, to = Infinity) => lines(f).findIndex((l, n) => n >= from && n < to && pattern.test(l)) + 1;  // a line number, or 0
  if (!python.some((f) => at_(f, /^\s*(from\s+flask[\w.]*\s+import|import\s+flask)\b/))) return [];

  /** The smallest function or class that holds a line. */
  const around_ = (f, line) => P.parts.slice(f.i + 1, f.last + 1).filter((p) => ["function", "method", "route"].includes(p.kind) && p.line <= line && line <= p.end).pop();
  const shown = (part, from, to, lit, says) => ({ part, from, to: Math.min(to, from + LONGEST - 1), lit: lit || from, says });
  const excerpt = (f, line, says, before = 3, after = 6) => shown(f, Math.max(1, line - before), Math.min(lines(f).length, line + after), line, says);
  const whole = (part, f, says, lit) => shown(f, part.line, part.end, lit, says);

  // Every page and address the app answers.
  const prefixes = new Map();  // a blueprint's name to what it puts in front of its addresses
  for (const f of python) for (const l of lines(f)) {
    const m = l.match(/^\s*(\w+)\s*=\s*Blueprint\((.*)/);
    if (m) prefixes.set(`${f.i} ${m[1]}`, m[2].match(/url_prefix\s*=\s*["']([^"']*)/)?.[1] || "");
  }
  const routes = [];
  let quoted = false;  // inside a long note, where an example of a route isn't one
  for (const f of python) lines(f).forEach((text, n) => {
    if (!n) quoted = false;
    const inNote = quoted;
    if ((text.match(/"""|'''/g)?.length || 0) % 2) quoted = !quoted;
    if (inNote) return;
    const m = text.match(/^\s*@([\w.]+)\.(route|get|post|put|patch|delete)\(\s*["']([^"']*)["'](.*)/);
    if (!m) return;
    const def = at_(f, /^\s*(async\s+)?def\s/, n, n + 8);
    const part = def && around_(f, def);
    if (!part || routes.some((r) => r.part === part)) return;
    const head = lines(f).slice(Math.min(n, part.line - 1), def - 1).join("\n"), body = lines(f).slice(def - 1, part.end).join("\n");
    routes.push({ f, part, line: n + 1, from: Math.min(n + 1, part.line), head, body, address: (prefixes.get(`${f.i} ${m[1]}`) || "") + m[3],
      posts: m[2] === "post" || /["']POST["']/.test(m[4]) });
  });
  if (!routes.length) return [];  // no pages of its own: a library, not an app to walk through
  const template = (name) => files.find((p) => p.path === `templates/${name}` || p.path.endsWith(`/templates/${name}`));
  const pageOf = (r) => { const m = r.body.match(/render_template\(\s*["']([^"']+)["']/); return m && { name: m[1], file: template(m[1]) }; };
  const route = (r, says) => shown(r.f, r.from, r.part.end, r.line, says);
  const stops = [];
  const stop = (title, part, intro, steps, why) => { if (steps.length) stops.push({ title, part, intro, steps, why: why.filter(Boolean) }); };

  // 1. How the app starts
  const made = python.map((f) => ({ f, line: at_(f, /=\s*Flask\(/) })).filter((m) => m.line)
    .sort((a, b) => !!at_(b.f, /register_blueprint|\.route\(/) - !!at_(a.f, /register_blueprint|\.route\(/) || a.f.path.split("/").length - b.f.path.split("/").length)[0];
  if (made) {
    const factory = around_(made.f, made.line), steps = [];
    steps.push(factory ? whole(factory, made.f, `\`${factory.name}\` builds the app. The marked line makes it.`, made.line)
      : excerpt(made.f, made.line, `The app is made here, in \`${made.f.name}\`. Everything else attaches to it.`));
    const joined = lines(made.f).flatMap((l, n) => (/\.register_blueprint\(/.test(l) ? [n + 1] : []));
    if (joined.length) steps.push(excerpt(made.f, joined[0], `${many(joined.length, "group")} of pages ${joined.length === 1 ? "is" : "are"} plugged in. Each is a blueprint.`, 3, 4));
    stop("How the app starts", factory || made.f, "Before anyone can visit a page, one piece of code creates the app and tells it what it has.", steps, [
      factory && "Building the app inside a function (an application factory) lets checks make their own copy with other settings.",
      joined.length && "Blueprints split the pages into groups, so one file doesn't have to hold everything."]);
  }

  // 2. How a page reaches the browser
  const pages = routes.filter((r) => !r.posts && pageOf(r)?.file).sort((a, b) => /login_required/.test(a.head) - /login_required/.test(b.head) || (a.part.end - a.from) - (b.part.end - b.from));
  const page = pages.find((r) => r.address === "/") || pages[0] || routes.find((r) => !r.posts);
  if (page) {
    const view = pageOf(page), steps = [route(page, `Someone visits \`${page.address}\`. Flask finds the function marked with that address and runs it.`)];
    if (view?.file) steps.push(shown(view.file, 1, lines(view.file).length, 1, `It fills in the template \`${view.name}\`, and the finished page goes back to the browser.`));
    const base = view?.file && lines(view.file).join("\n").match(/\{%-?\s*extends\s+["']([^"']+)["']/)?.[1];
    if (base && template(base)) steps.push(shown(template(base), 1, lines(template(base)).length, 1, `That template sits inside \`${base}\`, the frame the pages share.`));
    stop("How a page reaches the browser", page.part, `Follow one visit to \`${page.address}\`, from the address to what appears on screen.`, steps, [
      view?.file && "Templates keep how a page looks apart from what the code does.", base && "A shared frame means the menu and styles are written once."]);
  }

  // 3. What happens when a form is sent
  const reads = /request\.(form|files|json|get_json)\b/;
  const forms = routes.filter((r) => reads.test(r.body)).sort((a, b) => !!pageOf(b)?.file - !!pageOf(a)?.file || /login|register|auth/i.test(a.part.name) - /login|register|auth/i.test(b.part.name));
  const form = forms[0];
  if (form) {
    const view = pageOf(form), steps = [];
    const opens = view?.file && at_(view.file, /<form\b/i);
    if (opens) steps.push(shown(view.file, opens, at_(view.file, /<\/form>/i, opens - 1) || lines(view.file).length, opens, "A person fills in this form and sends it."));
    steps.push(route(form, `\`${form.part.name}\` receives it at \`${form.address}\` and reads what was typed from \`request\`.`));
    stop("What happens when a form is sent", form.part, "Follow what someone types, from the box on the page to the code that acts on it.", steps, [
      form.posts && "Forms that change something are sent with POST, so that merely visiting a link can't change anything.",
      /redirect\(/.test(form.body) && "Sending the browser elsewhere after saving (a redirect) stops a refresh from sending the form twice."]);
  }

  // 4. Where data is saved
  const tables = P.parts.filter((p) => p.kind === "table" && own(p)).sort((a, b) => b.used - a.used).slice(0, 3);
  if (tables.length) {
    const steps = [];
    let safe = false;
    for (const table of tables) {
      steps.push(shown(table.file, table.line, table.end, table.line, `The \`${table.name}\` table: what is kept in each row.`));
      const writes = new RegExp(`\\b(INSERT\\s+(OR\\s+\\w+\\s+)?INTO|UPDATE|DELETE\\s+FROM)\\s+["\`]?${table.name}\\b`, "i");
      for (const f of python) {
        const line = at_(f, writes);
        if (!line) continue;
        const part = around_(f, line);
        steps.push(excerpt(f, line, `${part ? `\`${part.name}\`` : `\`${f.name}\``} changes it here.`, 2, 4));
        safe ||= /\?|%s|:\w+/.test(lines(f).slice(line - 1, line + 3).join(" "));
        break;
      }
    }
    stop("Where data is saved", tables[0], "What must still be there tomorrow is kept in a database, in tables.", steps, [
      safe && "The marks in the command (`?`, `%s` or a `:name`) keep what people type apart from the command itself. That stops an attack called SQL injection."]);
  }

  // 5. How login protects a page
  const guarded = routes.filter((r) => /@[\w.]*(login_required|requires_auth|require_login)\b/.test(r.head));
  const guard = python.map((f) => ({ f, line: at_(f, /^\s*def\s+(login_required|requires_auth|require_login)\b/) })).find((g) => g.line);
  const signs = python.map((f) => ({ f, line: at_(f, /\bsession\[\s*["'][^"']*(user|uid|auth|login)[^"']*["']\s*\]\s*=(?!=)|\blogin_user\(/i) })).find((s) => s.line);
  if (guard || guarded.length) {
    const steps = [];
    if (signs) steps.push(excerpt(signs.f, signs.line, "When someone signs in, the app remembers who they are.", 6, 3));
    const part = guard && around_(guard.f, guard.line);
    if (part) steps.push(whole(part, guard.f, `\`${part.name}\` is the check at the door: with nobody signed in, the page doesn't run.`));
    if (guarded.length) steps.push(route(guarded[0], `${many(guarded.length, "page")} ${guarded.length === 1 ? "asks" : "ask"} for it, such as \`${guarded.slice(0, 3).map((r) => r.address).join("`, `")}\`. The line starting with \`@\` puts the check in front.`));
    stop("How login protects a page", part || guarded[0].part, "Some pages are only for people who have signed in.", steps, [
      "The check is a decorator: one line protects a page, instead of the same test repeated in every function.",
      signs && /session\[/.test(lines(signs.f)[signs.line - 1]) && "Flask's `session` is a signed cookie: the browser holds it, but can't change it without Flask noticing. It isn't hidden, so secrets don't belong in it."]);
  }
  return stops;
}

/** The stop, written into the panel. */
function teach() {
  const all = lessons(), s = all[lesson];
  const note = s.part.says && s.part.from === FROM.authors && !s.part.path.endsWith(".html") ? s.part.says : "";
  $("story").innerHTML = `<div class="path" role="list">${all.map((one, n) => `<button type="button" role="listitem" data-lesson="${n}" aria-label="${esc(one.title)}"${n === lesson ? ' aria-current="step"' : n < lesson ? ' class="done"' : ""}></button>`).join("")}</div>` +
    `<h2>${esc(s.title)}</h2><p class="says">${rich(s.intro)}</p>` +
    (note ? `<blockquote><small>In the author's words</small>${rich(note)}</blockquote>` : "") +
    `<ol class="stages">${s.steps.map((step) => `<li><p>${rich(step.says)}</p><button type="button" class="from-file" data-go="${step.part.i}">${esc(step.part.name)}</button>${source(step.part, step.from, step.to, step.lit)}</li>`).join("")}</ol>` +
    (s.why.length ? `<div class="why"><h3>Why it's done this way</h3><ul>${s.why.map((w) => `<li>${rich(w)}</li>`).join("")}</ul><small>The usual reasons in Flask apps, not necessarily this author's.</small></div>` : "");
  $("story").scrollTop = 0;
}

/** The buttons under the panel while the path is followed. */
function lessonBar() {
  const all = lessons(), here = lesson >= 0 && all[lesson].part === at;
  if (here) return `<p><small>Stop ${lesson + 1} of ${all.length}</small></p><div>${lesson ? `<button type="button" data-lesson="${lesson - 1}">Back</button>` : ""}` +
    `<button type="button" class="main" data-lesson="${lesson + 1 < all.length ? lesson + 1 : -1}">${lesson + 1 < all.length ? "Next" : "Finish"}</button><button type="button" data-lesson="-1">Leave</button></div>`;
  return "";
}

function goToLesson(n) {
  lesson = n;
  if (n < 0) { open(false); return; }
  go(lessons()[n].part);
}

document.addEventListener("click", (e) => {
  const button = e.target.closest("button[data-lesson]");
  if (button) goToLesson(+button.dataset.lesson);
});
