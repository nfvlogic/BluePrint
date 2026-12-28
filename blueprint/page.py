"""Turns a project into the data the page draws: one tree of parts, the links between them, and the code itself."""

from __future__ import annotations

import argparse
import base64
import json
import re
import sys
import webbrowser
from collections import Counter, defaultdict
from pathlib import Path
from posixpath import basename, dirname

from .explain import AUTHORS, CUSTOM, LINKS, NAME, NONE, Explainer, count
from .known import WORDS
from .model import Symbol, SymbolKind
from .project import COPIED, Project, is_side, is_test, load

SOURCES = [AUTHORS, NAME, LINKS, CUSTOM, NONE]
WEB = Path(__file__).parent.parent / "web"
PAGES = WEB.parent / "pages"  # one page for each app that was mapped
_LINES = 100  # how much of a page of text to show; code and web pages are always shown whole


class Page:
    def __init__(self, project: Project):
        self.project, self.explain = project, Explainer(project)
        self.parts: list[list] = []  # [parent, kind, name, first line, last line, explanation, its source, is it a test]
        self.at: dict[str, int] = {}  # path or symbol id -> its place in `parts`
        self.children: dict[str, list[str]] = defaultdict(list)
        folders = {""}
        for path in project.files:
            while path := dirname(path):
                folders.add(path)
        for path in [*folders - {""}, *project.files]:
            self.children[dirname(path)].append(path)
        self.folders = folders

    def add(self, key: str, parent: int, kind: str, name: str, words: tuple[str, str], line: int = 0, end: int = 0, test: bool = False) -> int:
        self.at[key] = len(self.parts)
        self.parts.append([parent, kind, name, line, end, words[0], SOURCES.index(words[1]), int(test)])
        return self.at[key]

    def folder(self, path: str, parent: int, name: str) -> None:
        inside = self.children[path]
        if path and len(inside) == 1 and inside[0] in self.folders:  # a folder that only holds a folder
            return self.folder(inside[0], parent, f"{name}/{basename(inside[0])}")
        me = self.add(path, parent, "folder" if path else "project", name, self.explain.folder(path), test=bool(path) and is_test(path + "/x"))
        if path and COPIED.search(path + "/"):
            return
        for child in sorted(inside, key=lambda p: (p not in self.folders, p.lower())):
            if child in self.folders:
                self.folder(child, me, basename(child))
            else:
                self.file(child, me)

    def file(self, path: str, parent: int) -> None:
        text = self.project.texts.get(path)
        lines = len(text.rstrip("\n").split("\n")) if text else 0
        me = self.add(path, parent, "file", basename(path), self.explain.file(path), 1 if lines else 0, lines, is_test(path))
        self.inside(path, me)

    def inside(self, key: str, me: int) -> None:
        for s in sorted(self.explain.inside[key], key=lambda s: (s.line, s.end_line)):
            self.inside(s.id, self.add(s.id, me, str(s.kind), s.name, self.explain.part(s), s.start_line, s.end_line, is_test(s.file)))

    def links(self) -> tuple[list[list[int]], list[list[str]]]:
        rules: dict[tuple[str, ...], int] = {}
        found: dict[tuple[int, int], list[int]] = {}
        for edge in self.project.edges:
            target = self.project.symbols.get(edge.dst)
            if target and any(tag.endswith((".setter", ".deleter")) for tag in target.tags):
                edge.dst = edge.dst.rpartition("@")[0] or edge.dst  # reading and changing a property is one link
            a, b = self.at.get(edge.src), self.at.get(edge.dst)
            if a is None or b is None or a == b:
                continue
            best = max(edge.evidence, key=lambda e: (e.confidence.rank, -e.line))
            rule = rules.setdefault((str(edge.kind), str(edge.confidence), best.rule), len(rules))
            if (a, b) not in found or best.line < found[a, b][2]:
                found[a, b] = [a, b, best.line, rule]
        for name, uses in self.project.outside.items():
            rule = rules.setdefault(("outside", "confirmed", "The code names it"), len(rules))
            for user, line in uses:
                if (a := self.at.get(user)) is not None:
                    found.setdefault((a, self.at["outside:" + name]), [a, self.at["outside:" + name], line, rule])
        return sorted(found.values()), [list(r) for r in rules]

    def shown(self, path: str) -> str:
        """The text the page can open. Code is whole, long pages of text are cut."""
        text = self.project.texts[path]
        if path in self.project.code or path.endswith((".sql", ".html", ".htm")) or re.match(r"licen[cs]e|copying|notice", basename(path), re.I):
            return text.rstrip("\n")
        return "\n".join(line[:300] for line in text.rstrip("\n").split("\n")[:_LINES])

    def lines(self) -> list:
        """What the lines do: every wording once, and for each file its lines, each followed by the place of its words."""
        words: dict[str, int] = {}
        found: dict[int, list[int]] = {}
        for path, says in self.project.says.items():
            if path in self.at:
                found[self.at[path]] = [n for line, said in says.items() for n in (line, words.setdefault(said, len(words)))]
        return [list(words), found]

    def tour(self) -> list[list]:
        """A short way in: what it is, where the work happens, what everything leans on, and how one job gets done."""
        x, project = self.explain, self.project
        stops: list[list] = [[0, "Start here. This is what the project is for."]]
        code = [f for f in project.code if not is_side(f)]
        if not code:
            return stops
        own_files, weight = set(code), Counter()
        for f in code:
            folder = f
            while folder := dirname(folder):
                weight[folder] += project.texts[f].count("\n")
        total = sum(project.texts[f].count("\n") for f in code) or 1
        if home := [p for p, w in weight.items() if p in self.at and w > total * .6]:
            stops.append([self.at[max(home, key=len)], "The real work happens in this folder."])
        stops += (click := self.click())
        for i, f in enumerate(sorted(code, key=lambda f: (-len(x.users[f] & own_files), -len(x.users[f])))[:1 if click else 3]):
            if x.users[f] & own_files:
                stops.append([self.at[f], f"{('The most used file', 'The second most used file', 'The third')[i]}: {count(len(x.users[f] & own_files), 'other file')} of the main code {'relies' if len(x.users[f] & own_files) == 1 else 'rely'} on it."])
        own = [s for s in project.symbols.values() if s.file in code and s.kind in (SymbolKind.CLASS, SymbolKind.TYPE, SymbolKind.FUNCTION, SymbolKind.METHOD) and s.id in self.at]
        if own and (n := len(x.users[(star := max(own, key=lambda s: len(x.users[s.id]))).id])):
            stops.append([self.at[star.id], f"The part that gets used the most, by {count(n, 'other file')}."])
        doers = [s for s in own if s.kind in (SymbolKind.FUNCTION, SymbolKind.METHOD)]
        if doers:
            def jobs(s: Symbol) -> int:
                """How many other working parts it calls. One that its authors explain is easier to learn from."""
                called = {t for _, t in x.uses[s.id] if project.symbols[t].kind in (SymbolKind.FUNCTION, SymbolKind.METHOD, SymbolKind.CLASS)}
                return 0 if s.name.startswith("__") or not s.doc else len(called)

            busy = max(doers, key=jobs)
            if n := jobs(busy):
                stops.append([self.at[busy.id], f"This one brings the most parts together: {n}. Follow its steps to see how one job gets done."])
        tests = [f for f in project.code if is_test(f)]
        folders = Counter(f.split("/")[0] for f in tests if is_test(f.split("/")[0] + "/x"))
        where = folders.most_common(1)[0][0] if folders else max(tests, key=lambda f: len(x.relies[f]), default="")
        if where in self.at and where:
            stops.append([self.at[where], "The checks. Reading them shows how each part is meant to be used."])
        return stops

    def click(self) -> list[list]:
        """One real click, when the project has it all: a page with a form, the function that answers it, and its table."""
        symbols, tables = self.project.symbols, {}
        for e in self.project.edges:
            if e.src in self.project.routes and e.dst in symbols and symbols[e.dst].kind is SymbolKind.TABLE:
                tables.setdefault(e.src, e.dst)
        for e in sorted(self.project.edges, key=lambda e: (not e.src.endswith("login.html"), e.src)):
            if e.evidence[0].rule.startswith("The form") and e.dst in tables and not is_side(e.src):
                return [[self.at[e.src], "Now follow one click. A visitor fills in the form on this page and sends it."],
                        [self.at[e.dst], "This function answers. Its steps show what happens with what was sent."],
                        [self.at[tables[e.dst]], "And this is the table in the database that it works with."]]
        return []

    def build(self) -> dict:
        project = self.project
        self.folder("", -1, project.name)
        if project.outside:
            outside = self.add("outside:", 0, "outside", "Outside this project", ("What the project uses but doesn't include: packages by other people, and services it talks to.", NAME))
            aside = {n: all(is_side(f) for f, _ in uses) for n, uses in project.outside.items()}  # only checks or examples need it
            for name in sorted(aside, key=lambda n: (aside[n], -len({f for f, _ in project.outside[n]}), n)):
                self.add("outside:" + name, outside, "address" if name in project.addresses else "package", name, self.explain.outside(name), test=aside[name])
        links, rules = self.links()
        code = [s for s in project.symbols.values() if s.id in self.at]
        stories = {}
        for key, story in project.stories.items():
            if key in self.at and story["work"] in self.at:
                stories[self.at[key]] = story | {"work": self.at[story["work"]], "file": self.at.get(story["file"], -1) if story["file"] else -1,
                                                 "does": [[verb, thing, line, self.at[part]] for verb, thing, line, part in story["does"] if part in self.at]}
        return {
            "stories": stories,
            "name": project.name, "url": project.url, "parts": self.parts, "links": links, "rules": rules, "tour": self.tour(),
            "text": {self.at[p]: self.shown(p) for p in project.texts if p in self.at},
            "facts": {self.at[s.id]: facts for s in code if (facts := self.explain.facts(s))},
            "examples": {self.at[s.id]: shown for s in code if (shown := [[self.at[who], *rest] for who, *rest in self.explain.examples(s) if who in self.at])},
            "said": self.lines(),
            "online": sorted(self.at[p] for p in project.online if p in self.at),
        }


def alone(data: str) -> str:
    """The page and everything it needs in one file, so that every app can have a page of its own."""
    read = lambda name: (WEB / name).read_text("utf-8")  # noqa: E731
    page = read("index.html").replace('<link rel="stylesheet" href="style.css">', f"<style>\n{read('style.css')}</style>")
    for name in ("logo.png", "logo-header.png"):  # the tab's icon, and the logo in the header
        picture = base64.b64encode((WEB / name).read_bytes()).decode()
        page = page.replace(f'"{name}"', f'"data:image/png;base64,{picture}"')
    page = page.replace('<script src="data.js"></script>', f"<script>{data}</script>")
    for name in ("layers.js", "dive.js", "overview.js", "learn.js", "app.js"):
        page = page.replace(f'<script src="{name}"></script>', f"<script>\n{read(name)}</script>")
    return page


def mapped(roots: list[Path]) -> tuple[str, list[dict]]:
    """Read the folders, and give back the data the page draws."""
    pages = []
    for root in roots:
        if not root.is_dir():
            raise ValueError(f"{root} is not a folder.")
        project = load(root)
        if not project.files:
            raise ValueError(f"{root.name} has no files to explain.")
        page = Page(project).build()
        pages.append(page)
        print(f"{project.name}: {count(len(project.files), 'file')}, {count(len(project.symbols), 'part')}, {count(len(page['links']), 'connection')}")
    data = json.dumps({"projects": pages, "words": WORDS}, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/").replace("<!--", "\\u003c!--").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    return f"window.BLUEPRINT={data};\n", pages


def write(roots: list[Path]) -> tuple[Path, list[dict]]:
    """Map the folders into one page of their own."""
    data, pages = mapped(roots)
    page = PAGES / (re.sub(r"[^\w.-]+", "-", "+".join(p["name"] for p in pages))[:80] + ".html")
    page.parent.mkdir(exist_ok=True)
    page.unlink(missing_ok=True)  # a Mac keeps the old capitals of a name, and the address has to match them
    page.write_text(alone(data), "utf-8")
    return page, pages


def main() -> None:
    options = argparse.ArgumentParser(prog="blueprint", description="Explains a project: what every folder, file and function does, and how they connect.")
    options.add_argument("projects", nargs="*", type=Path, help="folders to read; without any, the app opens and asks")
    options.add_argument("--output", type=Path, help="write only the data for web/index.html, to this file")
    options.add_argument("--no-open", action="store_true", help="don't open the browser")
    asked = options.parse_args()
    if not asked.projects:
        if asked.output:
            options.error("--output needs a folder to read")
        from .serve import serve
        return serve(not asked.no_open)
    try:
        if asked.output:
            asked.output.write_text(mapped(asked.projects)[0], "utf-8")
            return
        page, _ = write(asked.projects)
    except ValueError as problem:
        sys.exit(str(problem))
    print(f"Its page: {page}")
    if not asked.no_open:
        webbrowser.open(page.as_uri())
