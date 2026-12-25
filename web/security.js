"use strict";

// "Security": what a quick read of the code turned up, sorted by the OWASP Top 10 of 2025. It points at lines worth a
// second look. It never says an app is safe.

let area = null, level = null;  // the area that is open, and the seriousness being shown; none for all

const LEVELS = [["Fix first", "high"], ["Worth fixing", "medium"], ["Worth knowing", "low"]];

/** One finding's place: the file, the line and the code on it. */
function placeOf([rule, i, line]) {
  const file = P.parts[i];
  // A key is never repeated here: the line can be opened in the code by whoever needs it.
  const code = line && rule !== "secret-in-code" ? (textOf(file)[line - 1] || "").trim().slice(0, 200) : "";
  // Open the smallest part that holds the line: its code is on the panel, where a whole file's may be folded away.
  const part = (line && P.parts.slice(i + 1, file.last + 1).filter((p) => p.line <= line && line <= p.end).pop()) || file;
  return `<li><button type="button" data-go="${part.i}" data-at="${line}">${esc(file.path)}${line ? ` · line ${line}` : ""}</button>` +
    (code ? `<code>${esc(code)}</code>` : rule === "secret-in-code" ? "<code>The line is hidden here, so the key isn't repeated.</code>" : "") + `</li>`;
}

function secure() {
  const box = $("secure");
  if (box.hidden) return;
  const report = P.security;
  if (!report) { box.innerHTML = `<article><h2>Security check</h2><p>This map was made before BluePrint had a security check. Map the app again to see it.</p></article>`; return; }
  const { areas, rules, found, count } = report, names = Object.keys(rules);
  const many_ = (names) => names.reduce((sum, r) => sum + count[r], 0);
  const totals = LEVELS.map((_, n) => many_(names.filter((r) => rules[r][1] === n)));
  const total = many_(names);
  const tiles = LEVELS.map(([name, key], n) => `<button type="button" class="total ${key}" data-level="${n}" aria-pressed="${level === n}"><b>${totals[n]}</b><span>${name}</span></button>`).join("");
  const sections = areas.map(([code, name, means, looks]) => {
    const own = names.filter((r) => rules[r][0] === code && (level === null || rules[r][1] === level)).sort((a, b) => rules[a][1] - rules[b][1]);
    if (level !== null && !own.length) return "";
    const n = many_(own), worst = own.length ? rules[own[0]][1] : null, open = area === code || level !== null;
    const inside = own.map((r) => {
      const [, serious, title, why, fix] = rules[r], here = found.filter((f) => f[0] === r);
      return `<div class="finding"><h4><em class="${LEVELS[serious][1]}">${LEVELS[serious][0]}</em>${esc(title)}</h4>` +
        `<p><b>Why it matters.</b> ${rich(why)}</p><p><b>How to fix it.</b> ${rich(fix)}</p><ul>${here.map(placeOf).join("")}</ul>` +
        (count[r] > here.length ? `<p>…and ${count[r] - here.length} more places.</p>` : "") + `</div>`;
    }).join("");
    return `<section class="area${open ? " open" : ""}"><button type="button" data-area="${code}" aria-expanded="${open}"><i>${code}</i><b>${esc(name)}</b>` +
      `<em class="${n ? LEVELS[worst][1] : "none"}">${n ? `${n} to check` : "nothing found"}</em></button>` +
      (open ? `<div><p>${rich(means)}</p><p><b>What was looked for:</b> ${rich(looks)}</p>${inside || "<p class=\"clear\">These checks found nothing here. That isn't proof there is nothing.</p>"}</div>` : "") + `</section>`;
  }).join("");
  box.innerHTML = `<article><h2>Security check</h2><p class="what">${total ? `${many(total, "place")} worth a look in ${esc(P.root.name)}.` : `The quick checks found nothing in ${esc(P.root.name)}.`}</p>` +
    `<p>A quick read of the code against the OWASP Top 10 (2025). It can't show that an app is secure: it misses things, and some of what it points at may be fine.</p>` +
    `<div class="totals">${tiles}</div>${sections}<p>Left out: checks, examples, documentation and code copied from others. Packages aren't looked up for known holes, because nothing is sent anywhere.</p></article>`;
}

document.addEventListener("click", (e) => {
  const button = e.target.closest("button");
  if (!button) return;
  const data = button.dataset, top = $("secure").scrollTop;
  if (data.area !== undefined) { area = area === data.area ? null : data.area; level = null; secure(); $("secure").scrollTop = top; }
  if (data.level !== undefined) { level = level === +data.level ? null : +data.level; area = null; secure(); }
  if (data.go && button.closest("#secure")) {  // to the line itself
    showView("universe");
    const light = () => {
      const line = document.querySelector(`#story [data-n="${data.at}"]`);
      if (line) { line.classList.add("here"); line.scrollIntoView({ block: "center" }); }
      return line;
    };
    if (+data.at) setTimeout(() => {
      if (light()) return;
      const folded = document.querySelector("#story details[data-code]");  // a long file: open it, then look again
      if (folded) { folded.open = true; setTimeout(light, 200); }
    }, 350);
  }
});
