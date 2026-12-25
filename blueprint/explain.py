"""Puts every folder, file, service and part of the code into words.

The authors' own words come first: a README, the note at the top of a file, the comment above a function. When there are
none, the explanation is worked out from names and links. Each one says which of the two it is.
"""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from posixpath import basename, dirname

from .behavior import CHANGES, GIVES, TAKES, TOUCH
from .flask import PAGES
from .known import ENDINGS, FILES, FOLDERS, LANGUAGES, OUTSIDE, RESULTS, SPECIAL, UNITY, VERBS
from .lines import known
from .model import Edge, EdgeKind, Symbol, SymbolKind
from .phrases import split
from .project import COPIED, SECRET, Project, is_side, is_test
from .words import count, listed, sentences, split_words, summary, tidy

AUTHORS, NAME, LINKS, CUSTOM, NONE = "authors", "name", "links", "custom", "none"  # where an explanation comes from
Words = tuple[str, str]
_CHECKS = re.compile(r"\bassert|\bexpect\b|\bshould\b|\braises\(|\bt\.(?:Error|Fatal)|\brequire\.\w+\(t")


_NO_THE = set("a an the all any each every no not to from for in on at by with without of as if is are has or and up down out off back away over into onto via "
              "once only again now async sync self me it them this that one two my your its new".split())
_THINGS = set("cache call change check comment copy count debug draw error export filter format group handle hash hook import index link list load log map match "
              "merge message name order pack page parse patch process query queue record render reply report request response result return route run "
              "schedule search serve set share sign sort stream switch tag test track trigger type update upload use value view watch".split())


def opening(text: str, path: str) -> str:
    """The comment at the very top of a file, for languages that put a file's description there."""
    marks = r"(?:[ \t]*#(?!!|\[)[^\n]*\n)+" if path.endswith((".rb", ".ex", ".exs", ".sh", ".bash", ".zsh", ".yml", ".yaml", ".toml", ".ini", ".cfg", ".php")) \
        else r"/\*+!?(?:.*?)\*/|(?:[ \t]*//[^\n]*\n)+"
    rest = re.sub(r"\A(?:#![^\n]*\n|<\?php|\s)+", "", text)
    for _ in range(3):  # a licence often comes before the description
        found = re.match(rf"\s*({marks})", rest, re.S)
        if not found:
            return ""
        note = "\n".join(re.sub(r"^\s*(?:/\*+!?|\*+/?|/{2,}!?|#+) ?", "", line).removesuffix("*/") for line in found[1].split("\n"))
        if summary(note):
            # A comment that touches the first definition describes that definition, not the file.
            after = rest[found.end():]
            return "" if re.match(r"[ \t]*(?:export|function|class|const|let|var|func|type|def|module\.exports)\b", after) else note
        rest = rest[found.end():]
    return ""


def introduction(text: str) -> str:
    """The first paragraph of a README or guide that says something, past badges, menus and announcements."""
    if front := re.match(r"---\n(.*?)\n---\n", text, re.S):  # settings above a page, sometimes with a description
        if about := re.search(r"^(?:about|description|summary):\s*[\"']?(.{12,}?)[\"']?$", front[1], re.M):
            return summary(about[1])
        text = text[front.end():]
    text = re.sub(r"<!--.*?-->|```.*?```|^(?: {4}|\t).*$|^\.\. .*(?:\n[ \t]+.*)*", "", text, flags=re.S | re.M)
    text = re.sub(r"<(a|div|p|picture|h\d|table|details)\b.*?</\1>", "", text, flags=re.S)
    after_news = False
    for block in re.split(r"\n\s*\n", text)[:30]:
        block = block.strip()
        if re.match(r"#+\s|[^\n]+\n[-=~^*]{3,}\s*$", block):
            after_news = bool(re.search(r"now available|news|announc|sponsor|table of contents|install", block.split("\n")[0], re.I))
            block = re.sub(r"\A(?:#+[^\n]*|[^\n]+\n[-=~^*]{3,})\n?", "", block)
        elif re.fullmatch(r"[-*_ ]{3,}", block):
            after_news = False
        if after_news or re.match(r"[-*+] |\d+\. |[|>\[]!|\[!", block):
            continue
        words = summary(re.sub(r"^>\s?", "", block, flags=re.M))
        if words and not re.match(r"(?:we're|this (?:release|page)|see |for more|click|visit|note)", words, re.I):
            return words
    return ""


def title(text: str) -> str:
    """The heading of a page of text."""
    text = re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.S)
    found = re.search(r"^#\s+(.+?)\s*#*$|^([^\n]+)\n[=~#*-]{3,}\s*$|<title>([^<{]+)</title>|<h1[^>]*>([^<{]+)</h1>", text, re.M)
    return tidy(next((g for g in found.groups() if g), "")) if found else ""


class Explainer:
    def __init__(self, project: Project):
        self.project = project
        self.split: dict[str, list[str]] = {}
        self.inside: dict[str, list[Symbol]] = defaultdict(list)
        self.tests: dict[str, list[Symbol]] = defaultdict(list)
        self.uses: dict[str, list[tuple[int, str]]] = defaultdict(list)  # part -> (line, part it uses), in order
        self.users: dict[str, set[str]] = defaultdict(set)  # part or file -> the other files that use it
        self.relies: dict[str, Counter[str]] = defaultdict(Counter)  # file -> the files it uses
        self.bases: dict[str, list[str]] = defaultdict(list)
        self.shown_by: dict[str, list[Edge]] = defaultdict(list)  # part -> its uses in checks and examples
        self.pages: dict[str, list[str]] = defaultdict(list)  # page template -> the addresses that show it
        for symbol in project.symbols.values():
            if symbol.parent:
                self.inside[symbol.parent].append(symbol)
        for s in project.symbols.values():
            if s.kind is SymbolKind.TEST and not self.inside[s.id] or re.match(r"[tT]est", s.name) and s.kind in (SymbolKind.FUNCTION, SymbolKind.METHOD):
                self.tests[s.file].append(s)
        for edge in project.edges:
            source, target = edge.src.split("::")[0], edge.dst.split("::")[0]
            if source != target:
                self.users[edge.dst].add(source)
                self.users[target].add(source)
                self.relies[source][target] += 1
            if edge.src in project.routes and edge.dst.endswith(PAGES):
                self.pages[edge.dst] += [a for a in project.routes[edge.src] if a not in self.pages[edge.dst]]
            if "::" in edge.dst and (is_side(source) and not is_side(target) or is_test(source) and not is_test(target)):
                self.shown_by[edge.dst].append(edge)
            if edge.kind is EdgeKind.INHERITS:
                self.bases[edge.src].append(edge.dst)
            if "::" in edge.src and "::" in edge.dst:
                self.uses[edge.src].append((edge.evidence[0].line, edge.dst))
        for steps in self.uses.values():
            steps.sort()

    def lines(self, path: str) -> list[str]:
        if path not in self.split:
            self.split[path] = self.project.texts[path].split("\n")
        return self.split[path]

    def used(self, path: str) -> list[Symbol]:
        """A file's own parts, the ones other files use most first."""
        parts = [s for s in self.inside[path] if s.kind not in (SymbolKind.TEST, SymbolKind.ROUTE)]
        return sorted(parts, key=lambda s: (-len(self.users[s.id]), s.kind is SymbolKind.VARIABLE, s.name.startswith("_"), s.line))

    # --- parts of the code -------------------------------------------------------------------

    def part(self, s: Symbol) -> Words:
        if s.kind is SymbolKind.SERVICE:
            return self.service(s)
        owner = s.parent.split("::")[1].split(".")[-1].split("@")[0] if s.parent and "::" in s.parent else ""
        if words := summary(s.doc, s.name):
            return words, AUTHORS
        if s.name in SPECIAL and (owner or s.name in ("main", "init")) and not (s.name == "render" and not s.file.endswith((".jsx", ".tsx"))):
            return SPECIAL[s.name].replace("{owner}", f"`{owner}`"), NAME
        if change := next((t for t in s.tags if t.endswith((".setter", ".deleter"))), ""):
            return f"Runs when `{s.name}` {'gets a new value' if change.endswith('.setter') else 'is removed'}.", NAME
        if s.kind is SymbolKind.TEST:
            return f"Checks: {s.name}.", NAME
        if s.kind is SymbolKind.ROUTE:
            answers = [words for label, words, _ in self.project.behavior[s.id].facts if label == TOUCH and re.match(r"Answers|Sends", words)] if s.id in self.project.behavior else []
            return " ".join([f"Answers {s.name.split()[0]} requests to `{s.name.split(maxsplit=1)[1]}`.", *answers[:2]]), NAME
        if route := self.route(s):
            return route, NAME
        behavior = self.project.behavior.get(s.id)
        steps = list(dict.fromkeys(self.called(self.project.symbols[t]) for _, t in self.uses[s.id] if self.project.symbols[t].kind is not SymbolKind.VARIABLE))
        steps = [n for n in steps if n != s.name]
        does = self.from_name(s)
        if s.kind is SymbolKind.TABLE:
            return f"A table in the database.{f' Each row keeps {listed(s.tags, 8)}.' if s.tags else ''}", LINKS
        if s.kind in (SymbolKind.CLASS, SymbolKind.TYPE):
            if words := self.columns(s):
                return words, LINKS
            methods = [m.name for m in self.inside[s.id] if m.kind is SymbolKind.METHOD and not m.name.startswith("_")]
            base = [self.project.symbols[b].name for b in self.bases[s.id] if b in self.project.symbols]
            facts = [f"Builds on {listed(base)}." if base else "", f"Can {self.abilities(methods)}." if methods else ""]
            return " ".join(filter(None, facts)) or ("Describes the shape of some data." if s.kind is SymbolKind.TYPE else "Groups values that belong together."), LINKS
        if s.kind is SymbolKind.VARIABLE:
            if methods := [m.name for m in self.inside[s.id]]:
                return f"An object that can {self.abilities(methods)}.", LINKS
            return self.value(s)
        if any(tag.endswith("fixture") for tag in s.tags):
            return f"Prepares `{s.name}` for every check that asks for it.", NAME
        uses = f"Uses {listed(steps)}." if steps and not (does and is_test(s.file)) else ""
        done = behavior.story() if behavior else ""
        if not done and behavior:  # with nothing to hand back, the work is what it changes
            done = " ".join(words for label, words, _ in behavior.facts if label in (CHANGES, TOUCH) and words.count("`") < 9 and not is_test(s.file))
            done = " ".join(sentences(done)[:2])
        if not done and behavior:
            handed = [words for label, words, _ in behavior.facts if label == GIVES and words != "nothing."]
            runs = [r for r in behavior.runs if len(r) < 40]
            done = "".join(f"{'' if words.startswith('runs ') else 'Gives back '}{words}" for words in handed[:1]) or uses or (f"Runs {listed(runs)}." if runs and not does else "")
            done = done[:1].upper() + done[1:]
        if does.startswith("Adds ") and done.startswith("Adds to "):
            does, done = "", does[:-1] + done[4:]
        if does or done or uses:
            return " ".join(filter(None, [does, done or uses])), LINKS if done or uses else NAME
        takes = behavior.takes if behavior else []
        return f"The authors left no note here.{f' It takes {listed(takes, 4)}.' if takes else ''}", NONE

    @staticmethod
    def called(s: Symbol) -> str:
        """`module.exports` is known to others by the name of its file."""
        if s.name != "module.exports":
            return s.name
        return re.sub(r"\.\w+$", "", basename(s.file)) if not basename(s.file).startswith("index.") else basename(dirname(s.file)) or s.name

    def facts(self, s: Symbol) -> list[tuple[int, str, int]]:
        """What goes in, what comes out, what can go wrong, what changes. For a class, what it takes to make one."""
        if s.kind in (SymbolKind.CLASS, SymbolKind.TYPE):
            maker = next((m for m in self.inside[s.id] if m.name in ("__init__", "constructor", s.name) and m.kind in (SymbolKind.METHOD, SymbolKind.FUNCTION)), None)
            return [f for f in self.project.behavior[maker.id].facts if f[0] == TAKES] if maker and maker.id in self.project.behavior else []
        behavior = self.project.behavior.get(s.id)
        if not behavior:
            return []
        facts, ways = list(behavior.facts), behavior.ways
        if ways and len(ways) < 5 and all(w.what and w.when is not None for w in ways) and behavior.story() not in self.part(s)[0]:
            alone = len(ways) == 1
            if not alone or not any(f[0] == GIVES for f in facts):
                facts += [(GIVES, f"{w.what}{f' if {w.when}' if w.when else ' otherwise' if i and i == len(ways) - 1 else ''}.", w.line) for i, w in enumerate(ways)]
        facts.sort(key=lambda f: (f[0], f[2] if f[0] > GIVES else 0))
        return [] if len(facts) == 1 and facts[0][1] == "nothing." else facts

    def examples(self, s: Symbol) -> list[tuple[str, int, int, int, str]]:
        """Up to two places in the checks or the examples that show this part at work: (who, from, to, the line, how sure)."""
        found = []
        for edge in self.shown_by[s.id]:
            proof = max(edge.evidence, key=lambda e: (e.confidence.rank, -e.line))
            who = self.project.symbols.get(edge.src)
            above = [who] if who else []
            while above and above[-1].parent in self.project.symbols and "::" in above[-1].parent:
                above.append(self.project.symbols[above[-1].parent])
            who = next((a for a in above if a.kind is SymbolKind.TEST), next((a for a in reversed(above) if a.kind in (SymbolKind.FUNCTION, SymbolKind.METHOD, SymbolKind.ROUTE)), None))
            first, last = self.excerpt(proof.file, proof.line, who)
            text = "\n".join(self.lines(proof.file)[first - 1:last])
            named = self.plain(s.name) in self.plain(who.name if who else basename(proof.file))
            whole = text.count("(") == text.count(")") and text.count("{") == text.count("}")
            found.append(((is_test(proof.file), proof.confidence.rank, whole, who is not None, named, bool(_CHECKS.search(text)), edge.kind is not EdgeKind.REFERENCES, first - last), who.id if who else proof.file, first, last, proof.line, str(proof.confidence)))
        found.sort(key=lambda f: f[0], reverse=True)
        best = list({f[1]: f[1:] for f in reversed(found)}.values())[::-1]
        return best[:1] + [f for f in best[1:2] if f[4] == best[0][4]]

    def excerpt(self, path: str, line: int, who: Symbol | None) -> tuple[int, int]:
        """The lines around a use that make sense on their own: the whole check when it is short."""
        lines = self.lines(path)
        first, last = (who.line, who.end_line) if who else (1, len(lines))
        if who and last - first < 14:
            return first, last

        def depth(n: int) -> int:
            return len(lines[n - 1]) - len(lines[n - 1].lstrip()) if lines[n - 1].strip() else 99

        start = end = line
        while start > first + 1 and line - start < 3 and depth(start - 1) == depth(line) and not re.match(r"\s*[)\]}]", lines[start - 1]):
            start -= 1
        while end < last and end - line < 18:
            open_ = re.sub(r"([\"'`]).*?\1", "", "\n".join(lines[start - 1:end]))
            finished = sum(open_.count(c) for c in "([{") <= sum(open_.count(c) for c in ")]}")
            if finished and (depth(end + 1) < depth(line) or end - line >= 6 or any(_CHECKS.search(t) for t in lines[line - 1:end])):
                break
            end += 1
        while end > line and not lines[end - 1].strip():
            end -= 1
        return start, end

    def abilities(self, methods: list[str]) -> str:
        known = [m for m in methods if split_words(m) and split_words(m)[0] in VERBS] or methods
        return listed(known, 4)

    def route(self, s: Symbol) -> str:
        """The web addresses a Python function answers."""
        return f"Answers requests to {listed(self.project.routes[s.id])}." if s.id in self.project.routes else ""

    def columns(self, s: Symbol) -> str:
        """Classes that stand for a table or a form say what they hold: `name = db.Column(...)`, `email = StringField(...)`."""
        text = "\n".join(self.lines(s.file)[s.line - 1:s.end_line])
        found = re.findall(r"^[ \t]+(\w+)\s*(?::[^=\n]+)?=\s*(?:\w+\.)*(Column|mapped_column|\w+Field)\(", text, re.M)
        names = [name for name, made in found if made != "SubmitField"] + re.findall(r"^[ \t]+(\w+)\s*:\s*(?:\w+\.)*Mapped\[[^\n=]*$", text, re.M)
        if not names or not re.match(r"class\s+\w+\(.*(?:Model|Base|Form)\b", text):
            return ""
        return f"A form for a page. It asks for {listed(names, 8)}." if re.match(r"class\s+\w+\(.*Form\b", text) else f"A table in the database, written as a class. Each row keeps {listed(names, 8)}."

    def from_name(self, s: Symbol) -> str:
        """`load_dotenv` reads as "Loads dotenv". Names that don't start with a doing word say too little to guess."""
        words = split_words(re.sub(r"\.\w+$", "", basename(s.file)) if s.name == "module.exports" else s.name)
        if s.kind not in (SymbolKind.FUNCTION, SymbolKind.METHOD) or not words or words[1:] and not re.search(r"[a-zA-Z]", "".join(words[1:])):
            return ""
        first, rest = words[0], " ".join(words[1:])
        if first in ("test", "benchmark", "example", "fuzz") and rest and is_test(s.file):
            return f"{'Measures the speed of' if first == 'benchmark' else 'Shows how to use' if first == 'example' else 'Checks'} {rest}."
        if first == "has" and rest:
            return f"Tells whether it has the {rest}."
        if len(words) > 3 and words[1] == "and" and first in VERBS and words[2] in VERBS:
            return f"{VERBS[first].capitalize()} and {VERBS[words[2]]} the {' '.join(words[3:])}."
        if first in ("is", "can", "should", "are", "was", "needs", "supports") and rest:
            return f"Tells whether it {first} {rest}."
        if first == "on" and rest:
            return f"Runs on {rest}."
        if first in ("to", "as", "into") and rest:
            return f"Turns it into {rest}."
        if first in ("from",) and rest:
            return f"Makes one from {rest}."
        if first in ("with", "without") and rest:
            return f"Sets it up {first} {rest}."
        if first == "new" and re.match(r"_*[nN]ew[A-Z]", s.name):
            return f"Makes a new `{s.name[3:].lstrip('_')}`."
        if first == "try" and words[1] in VERBS:
            return f"Tries to {rest}."
        the = "" if words[1:] and (words[1] in _NO_THE or words[1] in VERBS and VERBS[words[1]] != words[1] and words[1] not in _THINGS) else "the "
        return f"{VERBS[first].capitalize()} {the}{rest}." if first in VERBS and rest else ""

    def value(self, s: Symbol) -> Words:
        line = self.lines(s.file)[s.line - 1].strip().rstrip(",;")
        held = re.sub(r"^[^=]*?=\s*", "", line) if "=" in line else ""
        whole = " ".join(self.lines(s.file)[s.line - 1:s.end_line])
        if re.search(r"=\s*(?:\w+\.)*Table\(", whole) and (names := re.findall(r"\bColumn\(\s*[\"'](\w+)", whole)):
            return f"A table in the database, written without a class. Each row keeps {listed(names, 8)}.", LINKS
        if s.file.endswith(".py") and s.line == s.end_line and (made := re.fullmatch(r"([\w.]+)\((.*)\)", held)) and (words := known(RESULTS, made[1], "", split(made[2], ",") if made[2] else [])):
            return f"Holds {words}.", NAME
        if held and len(held) <= 60 and s.line == s.end_line:
            return f"Holds `{held.replace('`', chr(39))}`.", NAME
        if made := re.match(r"(?:await |new )?([\w.]+)\(\s*(?:(?:#|//).*)?$", held):
            return f"Holds what `{made[1]}(…)` gives back.", NAME
        kind = {"[": "a list of values", "{": "a group of named values", "(": "a group of values"}.get(held[:1], "a value")
        return f"Holds {kind} that other code reads by this name.", NAME

    def service(self, s: Symbol) -> Words:
        kind, _, value = (s.tags[0] if s.tags else "").partition(":")
        if kind == "image":
            known = OUTSIDE.get(f"image:{value.rsplit('/', 1)[-1].split(':')[0].split('@')[0]}", "")
            return f"{known + ' ' if known else ''}Starts the ready-made `{value}` image.", NAME
        return f"Built from the project's own code in `{value}`." if kind == "build" else "A service that starts with the others.", NAME

    # --- files -------------------------------------------------------------------------------

    def file(self, path: str) -> Words:
        name, text = basename(path).lower(), self.project.texts.get(path)
        if SECRET.search(path):
            return "Usually holds passwords or keys, so BluePrint doesn't read it.", NAME
        if path in self.project.code:
            return self.code(path)
        stem = re.sub(r"\.(md|rst|txt|markdown|adoc)$", "", name)
        known = FILES.get(name) or FILES.get(stem) or FILES.get(re.sub(r"[-_.].*", "", stem) if stem.startswith(("license", "readme", "requirements")) else "")
        if text is None:
            return known or ENDINGS.get("." + name.rsplit(".", 1)[-1], "A file that isn't text, so BluePrint can't read it."), NAME
        if stem == "readme" and (words := introduction(text)):
            return words, AUTHORS
        ending = "." + name.rsplit(".", 1)[-1] if "." in name else ""
        for_pages = re.search(r"(^|/)(templates|views|layouts|partials)/", path)
        if ENDINGS.get(ending) == "A page template." and (for_pages or ending not in (".html", ".htm")) or for_pages and re.search(r"\{\{|\{%|<%|^# \{", text, re.M):
            shown = [basename(p) for p in sorted(self.users[path], key=lambda p: (p not in self.project.code, p))]
            heading, frame = title(text), [basename(p) for p in sorted(self.users[path]) if re.search(r"\{%-?\s*extends\b[^%]*" + re.escape(name), self.project.texts.get(p, ""), re.I)]
            titled = f", titled “{heading}”" if heading and not re.search(r"[{}%<]", heading) else ""
            if frame:
                return f"The frame that {listed(frame)} {'is' if len(frame) == 1 else 'are'} placed in.", LINKS
            if path in self.pages:
                asks = re.findall(r"<(?:input|textarea|select)\b[^>]*?\bname=[\"'](\w+)[\"']", text) + re.findall(r"\{\{-?\s*\w*form\.(\w+)\(", text)
                asks = [a for a in dict.fromkeys(asks) if a not in ("csrf_token", "hidden_tag", "submit")]
                return f"The page shown at {listed(self.pages[path])}{titled}.{f' It asks for {listed(asks)}.' if asks else ''}", LINKS
            return f"A page template{titled.lstrip(',')}{f', used by {listed(shown)}' if shown else ''}.", LINKS if shown else NAME
        if ending == ".sql" and self.inside[path]:
            return f"Creates the database {'table' if len(self.inside[path]) == 1 else 'tables'} {listed([s.name for s in self.inside[path]])}.", LINKS
        if known:
            return known, NAME
        if "workflows/" in path and (job := re.search(r"^name:\s*[\"']?([^\"'\n#]+)", text, re.M)):
            when = [w for w, sign in (("when code is saved to GitHub", r"^\s*push:|^on:.*\bpush"), ("when a change is proposed", r"pull_request"), ("on a schedule", r"schedule:")) if re.search(sign, text, re.M)]
            return f"GitHub runs this job, “{job[1].strip()}”, on its own{' ' + ' and '.join(when) if when else ''}.", NAME
        if ending in (".md", ".rst", ".txt", ".mdx", ".adoc"):
            heading, words = title(text), introduction(text)
            if words:
                return (f"“{heading}”: {words}" if heading and heading.lower() not in words.lower() else words), AUTHORS
            return (f"A page about “{heading}”.", AUTHORS) if heading else (ENDINGS[ending], NAME)
        if words := summary(opening(text, path)) if ending in (".yml", ".yaml", ".toml", ".sh", ".css", ".scss", ".proto", ".cfg", ".ini") else "":
            return words, AUTHORS
        if ending in (".html", ".htm") and (heading := title(text)):
            return f"A web page: “{heading}”.", AUTHORS
        return ENDINGS.get(ending, "Settings or data for the project."), NAME

    def code(self, path: str) -> Words:
        text, name = self.project.texts[path], basename(path)
        own = self.project.symbols.get(path)
        if words := summary(own.doc if own else opening(text, path)):
            return words, AUTHORS
        if not text.strip():
            return ("Marks this folder as a Python package. It is empty on purpose." if name == "__init__.py" else "An empty file."), NAME
        if known := FILES.get(name.lower()):
            return known, NAME
        if name == "conf.py" and "extensions" in text:
            return "Settings for Sphinx, the tool that turns the documentation into a website.", NAME
        parts = self.used(path)
        if is_test(path) and (checks := self.checks(path)):
            return checks, LINKS
        routes = [r for s in self.inside[path] if (r := s.name if s.kind is SymbolKind.ROUTE else next(iter(self.project.routes.get(s.id, [])), ""))]
        if routes:
            return f"Answers web requests: {listed(routes, 4)}.", LINKS
        holder = max(parts, key=lambda s: len(self.inside[s.id]), default=None)
        if holder and holder.kind is SymbolKind.VARIABLE and len(self.inside[holder.id]) > 2 and not summary(holder.doc).count(" ") > 4:
            return f"Gives `{holder.name}` its abilities: {listed([m.name for m in sorted(self.inside[holder.id], key=lambda m: -len(self.users[m.id]))], 4)}.", LINKS
        if main := self.main(path, parts):
            if words := self.part(main)[0] if self.part(main)[1] == AUTHORS else "":
                return f"Mainly `{main.name}`: {words}", AUTHORS
        if parts and any(self.users[s.id] for s in parts):
            return f"Provides {listed([s.name for s in parts if self.users[s.id]])}.", LINKS
        if self.relies[path]:
            others = [basename(p) if basename(p) not in ("__init__.py", "index.js") else p for p, _ in self.relies[path].most_common()]
            verb = "Brings together" if name in ("__init__.py", "index.js", "index.ts", "mod.rs") else "Works with"
            return f"{'Defines ' + listed([s.name for s in parts]) + '. ' if parts else ''}{verb} {listed(others)}.", LINKS
        return (f"Defines {listed([s.name for s in parts])}." if parts else "A small program that stands on its own."), LINKS

    @staticmethod
    def plain(name: str) -> str:
        return re.sub(r"\W|_", "", name).lower()

    def main(self, path: str, parts: list[Symbol]) -> Symbol | None:
        """The part a file is about: it shares the file's name, or gets at least two thirds of the use."""
        uses = [len(self.users[s.id]) for s in parts]
        named = next((s for s in parts if self.plain(s.name) == self.plain(basename(path).split(".")[0])), None)
        return named or (parts[0] if parts and uses[0] and uses[0] * 3 >= sum(uses) * 2 else None)

    def checks(self, path: str) -> str:
        checks = self.tests[path]
        checked = [basename(p) if basename(p) != "__init__.py" else p for p, _ in self.relies[path].most_common() if not is_test(p)]
        if not checks:
            return ""
        return f"Checks {listed(checked, 2)}. Holds {count(len(checks), 'check')}." if checked else f"Holds {count(len(checks), 'check')}."

    # --- folders, and what lies outside ------------------------------------------------------

    def folder(self, path: str) -> Words:
        name, under = basename(path), path + "/" if path else ""
        own = [f for f in self.project.files if f.startswith(under)]
        direct = {basename(f).lower(): f for f in own if dirname(f) == path}
        for guide in ("readme.md", "readme.rst", "readme.txt", "readme", "index.rst", "index.md"):
            if guide in direct and (words := introduction(self.project.texts.get(direct[guide], ""))):
                return words, AUTHORS
        if "package.json" in direct and (found := re.search(r'"description"\s*:\s*"((?:\\.|[^"\\])+)"', self.project.texts.get(direct["package.json"], ""))):
            return summary(found[1]) or found[1], AUTHORS
        if "pyproject.toml" in direct and (found := re.search(r'^description\s*=\s*"([^"]+)"', self.project.texts.get(direct["pyproject.toml"], ""), re.M)):
            return summary(found[1]) or found[1], AUTHORS
        if "__init__.py" in direct and (package := self.project.symbols.get(direct["__init__.py"])) and (words := summary(package.doc)):
            return words, AUTHORS
        for file in direct.values():  # Go describes a package above its `package` line
            if file.endswith(".go") and (found := re.search(r"((?:^//[^\n]*\n)+)package ", self.project.texts.get(file, ""), re.M)):
                if (words := summary(re.sub(r"^// ?", "", found[1], flags=re.M))) and words.startswith("Package "):
                    return words, AUTHORS
        if not path:
            code = [f for f in own if f in self.project.code]
            if not code:
                return "A folder of files without code.", NAME
            language = LANGUAGES.get(Counter(f.rsplit(".", 1)[-1] for f in code).most_common(1)[0][0], "")
            return f"The authors left no introduction. It holds {count(len(code), 'code file')}{f', mostly {language}' if language else ''}. {self.busiest(code, path)}".strip(), LINKS
        if COPIED.search(under):
            return "Code written by others and copied in, or built by a tool. BluePrint doesn't open it.", NAME
        code = [f for f in own if f in self.project.code]
        if name in ("spec", "specs") and not code:
            return "Written plans: what to build, and how it should behave.", NAME
        if "/.claude/" in "/" + path:
            return "More instructions for Claude Code, an AI assistant that helps write the project.", NAME
        unity = any("ProjectSettings/" in f for f in self.project.files)
        if known := unity and UNITY.get(name) or FOLDERS.get(name) or FOLDERS.get(name.lower().strip("_")):
            return f"{known} {self.busiest(code, path)}".strip() if len(code) > 1 and not is_test(under + "x") else known, NAME
        if self.plain(name) == self.plain(self.project.name) and any(f in self.project.code for f in own):
            called = self.project.name[0].upper() + self.project.name[1:]
            if any(key.startswith(under) for key in self.project.routes):
                return f"The {called} app itself: the code that runs when people use it.", NAME
            return f"The {called} package itself: the code people get when they install it.", NAME
        around = basename(dirname(path))
        words, by = self.code(max(code, key=lambda f: (len(self.users[f]), dirname(f) == path, -len(f)))) if code else ("", NAME)
        if around in ("examples", "example", "samples", "demos"):
            if by == AUTHORS and not words.startswith("Mainly"):
                return words, by
            words = next((w for f in code if (w := self.code(f)[0]).startswith("Answers")), words)
            return f"An example about {' '.join(split_words(name))}.{' ' + words if words.startswith('Answers') else ''}", NAME
        if is_test(under + "x"):
            return f"Sample files for the checks: {' '.join(split_words(name))}." if not any(self.checks(f) for f in code) else f"Checks about {' '.join(split_words(name))}.", NAME
        if around in ("docs", "doc"):
            return f"Pages about {' '.join(split_words(name))}.", NAME
        if len(code) == 1:
            return words, by
        if code:
            users = {u for f in code for u in self.users[f]} - set(own)
            lead = f"Holds {count(len(code), 'code file')}" + (f", used by {count(len(users), 'file')} elsewhere." if users else ".")
            return f"{lead} {self.busiest(code, path)}".strip(), LINKS
        kinds = Counter(ENDINGS.get("." + f.rsplit(".", 1)[-1].lower(), "") for f in own).most_common(1)
        return (kinds[0][0] or "Files the project needs."), NAME

    def busiest(self, code: list[str], folder: str) -> str:
        """Points at the file to open first."""
        real = [f for f in code if basename(f) not in ("__init__.py", "index.js", "index.ts", "mod.rs") and not is_test(f)]
        top = max(real, key=lambda f: len(self.users[f]), default="")
        if not top or not self.users[top]:
            return ""
        says = re.sub(r"^Mainly `[^`]+`: ", "", self.code(top)[0])
        return f"The most used file is `{top[len(folder) + 1 if folder else 0:]}`: {says[0].lower() + says[1:] if re.match(r'(Provides|Defines|Answers|Brings|Works|Gives) ', says) else sentences(says)[0]}"

    def outside(self, name: str) -> Words:
        known = OUTSIDE.get(name) or OUTSIDE.get(name.split("/")[0] if name.startswith("@") else name.lower())
        if known:
            return known, NAME
        if ".." in name or not re.fullmatch(r"[\w@./-]+", name):
            return "A package written by others. This project uses it but doesn't include it.", NAME
        described = self.project.root / "node_modules" / name / "package.json"  # installed packages describe themselves
        own = lambda file: file.resolve().is_relative_to(self.project.root)  # noqa: E731  (a link could point anywhere)
        if described.is_file() and own(described) and (found := re.search(r'"description"\s*:\s*"((?:\\.|[^"\\])+)"', described.read_text("utf-8", "replace"))):
            return summary(found[1]) or found[1], CUSTOM
        for info in self.project.root.glob(f".venv/lib/python*/site-packages/{name.replace('-', '_')}-*.dist-info/METADATA"):
            if own(info) and (found := re.search(r"^Summary: (.+)$", info.read_text("utf-8", "replace"), re.M)):
                return summary(found[1]) or found[1], CUSTOM
        if re.search(r"\.[a-z]{2,}$", name) and "/" not in name and "." in name:
            return "A service on the internet that this project talks to.", NAME
        return "A package written by others. This project uses it but doesn't include it.", NAME
