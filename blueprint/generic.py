"""Reads languages other than Python well enough to explain them: what each file defines, and what uses what.

This is pattern matching, not parsing. Comments and quoted text are blanked out first, brackets say where each part
ends, and every link records how it was found, so a guess is never shown as a fact.
"""

from __future__ import annotations

import re
from bisect import bisect_right
from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from posixpath import dirname, join, normpath

from .model import Confidence, Edge, EdgeKind, Evidence, Symbol, SymbolKind

SURE, LIKELY, MAYBE = Confidence.CONFIRMED, Confidence.INFERRED, Confidence.POSSIBLE

JS = (".js", ".jsx", ".mjs", ".cjs", ".ts", ".tsx", ".vue", ".svelte")
TYPED = (".java", ".cs", ".dart", ".c", ".h", ".cc", ".cpp", ".hpp", ".m")
HASH = (".rb", ".ex", ".exs", ".php")  # languages where # starts a comment
WORDED = (".rb", ".ex", ".exs", ".lua")  # languages that close blocks with `end` instead of a bracket

_KINDS = r"(?:(?:export|default|declare|public|private|protected|internal|static|final|abstract|async|open|override|" \
    r"virtual|inline|extern|suspend|data|sealed|partial|readonly|unsafe|local|const|pub(?:\([^)\n]*\))?)[ \t]+)*"
_CLASS = re.compile(
    rf"^[ \t]*(?:(?:const[ \t]+)?[\w$.]+[ \t]*=[ \t]*)?{_KINDS}(?:class|struct|trait|object|module|defmodule|extension|mixin|actor|namespace|"
    r"impl(?:<[^>\n]*>)?(?:[ \t]+[\w:<>, ]+[ \t]+for)?)[ \t]+(?P<name>[A-Za-z_$][\w$]*)", re.M)
_TYPE = re.compile(rf"^[ \t]*{_KINDS}(?:interface|enum(?:[ \t]+class)?|type|protocol|record|union)[ \t]+(?P<name>[A-Za-z_$][\w$]*)", re.M)
_FUNCTION = re.compile(
    rf"^[ \t]*{_KINDS}(?:function\b\*?|(?:func|fn|fun|def|defp|sub)\b)[ \t]*(?:<[^>\n]*>[ \t]*)?(?:\((?P<owner>[^)\n]*)\)[ \t]*)?"
    r"(?P<name>[A-Za-z_$][\w$.]*[?!]?)", re.M)
_ASSIGNED = re.compile(
    r"^[ \t]*(?:export[ \t]+)?(?:(?:const|let|var)[ \t]+)?(?P<name>[\w$]+(?:\.[\w$]+)*)(?:[ \t]*:[^=\n]+?)?[ \t]*(?:=(?![=>])|:(?=[ \t]))\s*"
    r"(?:[\w$.]+\s*=(?![=>])\s*)*(?:async\b\s*)?(?:function\b|[\w$]+\s*=>|(?P<paren>\())", re.M)
_METHOD = re.compile(r"^[ \t]*(?P<words>(?:[\w$<>\[\],.?*&@:~]+[ \t]+)*?)(?P<name>[\w$~#]+)[ \t]*(?P<paren>\()", re.M)
_VALUE = re.compile(rf"^{_KINDS}(?:(?:const|let|var|val|static)[ \t]+(?:mut[ \t]+)?|(?:module\.)?exports\.)(?P<name>[A-Za-z_$][\w$]*)\b[^=\n]*=(?![=>])", re.M)
_CHECK = re.compile(r"^[ \t]*(?:describe|context|suite|it|test|specify)(?:\.\w+)?\([ \t]*(?P<quote>)", re.M)
_ROUTE = re.compile(r"^[ \t]*(?:\w*[aA]pp|\w*[rR]outer|server|api|fastify)\.(?P<name>get|post|put|patch|delete|GET|POST|PUT|PATCH|DELETE)\(\s*(?P<quote>)", re.M)
_CHAIN = re.compile(r"""^[ \t]*(?:\w*[aA]pp|\w*[rR]outer|server|api)\s*\.route(\()\s*""", re.M)  # `router.route("/x").get(…).post(…)`
_LINK = re.compile(r"\s*(\.)(get|post|put|patch|delete)(\()")
_QUOTED = re.compile(r"""(["'`])((?:\\.|(?!\1)[^\\\n]){1,160})\1""")
_NEVER = set("if for while switch catch function return with synchronized using lock foreach match when guard unless do "
             "new else throw case await typeof sizeof defined assert elif constructor_ super".split())


@dataclass(slots=True)
class Source:
    """One file: its text, the same text with comments and quotes blanked out, and the parts found in it."""

    path: str
    text: str
    code: str
    symbols: list[Symbol]
    owner: list[str]  # which part each line belongs to
    names: dict[str, tuple[str, str]] = field(default_factory=dict)  # imported name -> (file, its name there)
    spaces: dict[str, str] = field(default_factory=dict)  # imported module or package -> file or folder
    types: dict[tuple[str, str], str] = field(default_factory=dict)  # (part, variable) -> the type it is declared with
    pairs: dict[int, int] = field(default_factory=dict)  # where each bracket closes
    starts: list[int] = field(default_factory=list)  # where each line begins
    back: dict[int, int] = field(default_factory=dict)  # where each closing bracket was opened, filled in when needed


def blank(path: str, text: str) -> str:
    """Turn comments and quoted text into spaces. Positions and line numbers stay the same."""
    hidden = [r"/\*.*?\*/", r"//[^\n]*", r'"(?:\\.|[^"\\\n])*"']
    if path.endswith(HASH):
        hidden[1:2] = [r"#[^\n]*"] + ([r"//[^\n]*"] if path.endswith(".php") else [])
    if path.endswith(".lua"):
        hidden[:2] = [r"--\[\[.*?\]\]", r"--[^\n]*"]
    hidden.append(r"'(?:\\.|[^'\\\n])'" if path.endswith(".rs") else r"'(?:\\.|[^'\\\n])*'")  # Rust also writes 'a alone
    hidden.append(r"`[^`]*`" if path.endswith(".go") else r"`(?:\\.|[^`\\])*`")
    if path.endswith(JS):  # a / after an operator starts a pattern, which may hold quotes and brackets
        hidden.append(r"(?<=[=(,:\[!&|?{};])[ \t]*/(?![*/ ])(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\n\[])+/")

    def hide(m: re.Match) -> str:
        if re.match(r"\s*/(?![/*])", m[0]):  # a JavaScript pattern, /like this/, is a value too
            return re.sub(r"\S(.*)\S", lambda p: '"' + " " * len(p[1]) + '"', m[0])
        blanked = re.sub(r"[^\n]", " ", m[0])  # quotes stay, so a line that ends in a string still looks finished
        return m[0][0] + blanked[1:-1] + m[0][-1] if m[0][0] in "\"'`" else blanked

    return re.sub("|".join(hidden), hide, text, flags=re.S)


def _pairs(code: str) -> dict[int, int]:
    """Where each bracket closes."""
    pairs, stack = {}, []
    for m in re.finditer(r"[(\[{}\])]", code):
        if m[0] in "([{":
            stack.append((m[0], m.start()))
        elif any(opened == {")": "(", "]": "[", "}": "{"}[m[0]] for opened, _ in stack[-3:]):
            while stack:
                opened, at = stack.pop()
                pairs[at] = m.start()
                if opened == {")": "(", "]": "[", "}": "{"}[m[0]]:
                    break
    return pairs


def _end(code: str, pairs: dict[int, int], at: int) -> int:
    """Where a definition stops: after its block, or at the end of its statement."""
    while at < len(code):
        char = code[at]
        if char == "{":
            return pairs.get(at, len(code) - 1)
        if char in "([":
            at = pairs.get(at, at) + 1
            continue
        if char in ";)]}":
            return at
        if char == "\n" and not code[max(0, at - 80):at].rstrip().endswith(("=>", "=", ",", "|", "&", "+", "?", ":", ".", "(")):
            if not re.match(r"\s*(?:\{|[:.?|&=+]|(?:extends|implements|where|throws|with|permits)\b)", code[at:at + 200]):
                return at
        at += 1
    return len(code) - 1


def _worded_end(lines: list[str], at: int) -> int:
    """The line with the `end` that closes the block opened on line `at` (1-based)."""
    depth = len(lines[at - 1]) - len(lines[at - 1].lstrip())
    for number in range(at, len(lines)):
        line = lines[number]
        if line.strip() and len(line) - len(line.lstrip()) <= depth:
            return number + 1 if line.strip().startswith("end") else number
    return len(lines)


def comment_above(lines: list[str], at: int, marks: tuple[str, ...] = ("//", "/*", "*")) -> str:
    """The comment that ends just above line `at` (1-based), without its markers."""
    block: list[str] = []
    above = lines[max(0, at - 60):at - 1]
    while above and above[-1].strip().startswith(("@", "#[")):  # annotations sit between a comment and its code
        above.pop()
    if above and not above[-1].strip():
        above.pop()  # one blank line in between is a common style
    for line in reversed(above):
        line = line.strip()
        if not line.startswith(marks):
            break
        if not re.fullmatch(r"[/*#=~\s-]*", line) or len(line) < 5:  # a row of stars is decoration
            block.append(re.sub(r"^(?:/\*+!?|\*+/?|/{2,}!?|#+|-{2,}) ?|\**/$", "", line).rstrip())
    return "\n".join(reversed(block)).strip()


def _heads(path: str, text: str, code: str, pairs: dict[int, int], test: bool) -> list[tuple[int, int, SymbolKind, str, str]]:
    """(start, where the rest begins, kind, name, owner) for everything that looks like a definition."""
    found = []
    for kind, pattern in ((SymbolKind.CLASS, _CLASS), (SymbolKind.TYPE, _TYPE), (SymbolKind.FUNCTION, _FUNCTION)):
        for m in pattern.finditer(code):
            owner = m.groupdict().get("owner") or ""
            if m["name"] not in _NEVER:
                found.append((m.start(), m.end(), kind, m["name"], re.sub(r"\[.*|\W+$", "", owner.split()[-1]).lstrip("*&") if owner.split() else ""))
    if path.endswith(JS):
        for m in _ASSIGNED.finditer(code):
            if m["paren"]:  # only `(a, b) => …` is a function; `(a + b)` is not
                close = pairs.get(m.start("paren"), len(code))
                if not re.match(r"\s*(?::[^=\n]+)?=>", code[close + 1:close + 200]):
                    continue
            found.append((m.start(), m.end("paren") - 1 if m["paren"] else m.end(), SymbolKind.FUNCTION, m["name"], ""))
        for m in _CHECK.finditer(code):
            if name := _QUOTED.match(text, m.end()):
                found.append((m.start(), m.end(), SymbolKind.TEST, re.sub(r"\\(.)", r"\1", name[2]).strip(), ""))
        for m in _ROUTE.finditer(code) if not test else ():
            if (name := _QUOTED.match(text, m.end())) and name[2].startswith("/"):
                found.append((m.start(), m.end(), SymbolKind.ROUTE, f"{m['name'].upper()} {name[2]}", ""))
        for m in _CHAIN.finditer(code) if not test else ():
            if (name := _QUOTED.match(text, m.end())) and name[2].startswith("/"):
                at = pairs.get(m.start(1), len(code)) + 1
                while verb := _LINK.match(code, at):
                    found.append((verb.start(1), verb.end(), SymbolKind.ROUTE, f"{verb[2].upper()} {name[2]}", ""))
                    at = pairs.get(verb.start(3), len(code)) + 1
    if path.endswith(JS + TYPED):
        for m in _METHOD.finditer(code):
            words = set(m["words"].split())
            if m["name"] in _NEVER or words & _NEVER or (path.endswith(JS) and not words <= {"static", "async", "get", "set", "public", "private", "protected", "override", "*"}):
                continue
            if re.match(r"\s*(?:throws[^{;]*|const|override|noexcept|(?::|->)[^{;=]+)?\s*\{", code[pairs.get(m.start("paren"), len(code)) + 1:][:300]):
                found.append((m.start(), m.start("paren"), SymbolKind.METHOD, m["name"], ""))
    for m in _VALUE.finditer(code):
        if not re.match(r"\s*(?:await\s+)?(?:require|import)\b", code[m.end():m.end() + 40]):
            found.append((m.start(), m.end(), SymbolKind.VARIABLE, m["name"], ""))
    if path.endswith(".go"):  # var ( … ) and const ( … ) hold one value per line
        for block in re.finditer(r"^(?:var|const)[ \t]*(\()", code, re.M):
            inside = code[:pairs.get(block.start(1), 0)]
            for m in re.finditer(r"^\t([A-Za-z]\w*)\b[^\n=(]*=", inside[block.end():], re.M):
                found.append((block.end() + m.start(), block.end() + m.end(), SymbolKind.VARIABLE, m[1], ""))
    return sorted(found, key=lambda f: (f[0] + len(code[f[0]:f[1]]) - len(code[f[0]:f[1]].lstrip()), f[2] is SymbolKind.VARIABLE))


def read(path: str, text: str, test: bool = False) -> Source:
    """Find the named parts of a file and how they nest."""
    code = blank(path, text)
    pairs, lines, starts = _pairs(code), text.split("\n"), [0] + [m.end() for m in re.finditer("\n", code)]
    marks = ("#",) if path.endswith(HASH) else ("--",) if path.endswith(".lua") else ("//", "/*", "*")
    symbols: dict[str, Symbol] = {}
    open_parts: list[Symbol] = []
    for start, rest, kind, name, owner in _heads(path, text, code, pairs, test):
        start += len(code[start:rest]) - len(code[start:rest].lstrip())
        line = bisect_right(starts, start)
        if path.endswith(WORDED):
            end = _worded_end(lines, line)
        else:
            stop = _end(code, pairs, rest)
            if path.endswith(TYPED) and kind is SymbolKind.CLASS and code[stop] != "}":
                continue  # `struct point p;` uses a struct, it doesn't define one
            end = bisect_right(starts, stop)
        while open_parts and open_parts[-1].end_line < line:
            open_parts.pop()
        if open_parts and open_parts[-1].line == line and kind is SymbolKind.ROUTE and open_parts[-1].kind is SymbolKind.ROUTE:
            open_parts.pop()  # two addresses answered on one line
        if open_parts and open_parts[-1].line == line and kind is not SymbolKind.TEST:
            continue  # the same definition, seen by two patterns
        name = re.sub(r"^(?:module\.)?exports\.", "", name).replace(".prototype.", ".")
        if path.endswith(JS) and name in ("get", "set", "value"):  # `size: { get () {…} }` is about `size`
            wrapped = re.search(r"([\w$]+)\s*:\s*\{[^{}]*$", code[max(0, start - 200):start])
            if not wrapped or name == "set":
                continue
            name = wrapped[1]
        parent = next((s.id for s in reversed(open_parts) if s.end_line >= end), path)
        if name == "_" or kind is SymbolKind.METHOD and path.endswith(JS) and name in ("get", "set") and parent == path:
            continue  # a nameless value, or a property helper that says nothing without its property
        if parent == path and (group := owner or name.rpartition(".")[0]):  # `res.send = …` belongs to `res`
            parent = next((s.id for s in symbols.values() if s.name == group and s.parent == path), path)
        short = name.rpartition(".")[2] if kind in (SymbolKind.FUNCTION, SymbolKind.METHOD) and parent != path else name
        above = parent.split("::")[1] + "." if parent != path and kind is not SymbolKind.TEST else f"{owner}." if owner else ""
        identity = f"{path}::{above}{short}"
        if identity in symbols:
            identity += f"@{line}"
        if kind in (SymbolKind.FUNCTION, SymbolKind.METHOD):
            belongs = parent != path and (owner or "." in name or symbols[parent].kind in (SymbolKind.CLASS, SymbolKind.TYPE))
            kind = SymbolKind.METHOD if belongs else SymbolKind.FUNCTION
        symbol = Symbol(identity, kind, short, f"{above}{short}", path, line, line, max(line, end), parent, comment_above(lines, line, marks))
        symbols[identity] = symbol
        open_parts.append(symbol)
    owner_of = [path] * (len(lines) + 2)
    for symbol in symbols.values():  # outer parts come first, so inner ones take over their own lines
        owner_of[symbol.line:symbol.end_line + 1] = [symbol.id] * (symbol.end_line + 1 - symbol.line)
    return Source(path, text, code, list(symbols.values()), owner_of, pairs=pairs, starts=starts)


# --- imports ---------------------------------------------------------------------------------

_NODE = set("assert buffer child_process cluster crypto dns events fs http http2 https net os path perf_hooks process "
            "querystring readline stream string_decoder timers tls tty url util v8 vm worker_threads zlib".split())
_JS_IMPORT = re.compile(
    r"""\b(?:import|export)\b(?P<what>[^'"`;()=]*?)\bfrom\s*['"](?P<a>[^'"\n]+)['"]|\bimport\s*['"](?P<b>[^'"\n]+)['"]|"""
    r"""(?:\b(?:const|let|var)\s+(?P<left>[\w$]+|\{[^}]*\})\s*=\s*)?(?:await\s+)?\b(?:require|import)\(\s*['"](?P<c>[^'"\n]+)['"]\s*\)(?:\.(?P<member>[\w$]+))?""")
_INCLUDE = re.compile(r"""^\s*#?\s*(?:include|include_once|require|require_once|require_relative|import|part)\b[^'"\n]*['"]([^'"\n]+)['"]""", re.M)
_GO_IMPORT = re.compile(r"""^\s*(?:import\s+)?(?:([\w.]+)\s+)?"([\w.\-/]+)"\s*(?://.*)?$""", re.M)
_NAMED = re.compile(r"^\s*(?:pub\s+)?(?:import|use|using)\s+(?:static\s+)?([A-Za-z_][\w.:]*)", re.M)
_ENDINGS = ["", ".js", ".ts", ".tsx", ".jsx", ".mjs", ".cjs", ".vue", ".svelte", ".rb",
            "/index.js", "/index.ts", "/index.tsx", "/index.jsx"]


def _locate(path: str, name: str, files: Iterable[str]) -> tuple[str, Confidence] | None:
    """The project file an import line names, if there is one."""
    bases, sure = [normpath(join(dirname(path), name))], SURE
    if name.startswith(("@/", "~/")):  # a common alias whose real setting is in a build file
        bases, sure = [join("src", name[2:]), name[2:]], LIKELY
    options = [normpath(base + ending) for base in bases for ending in _ENDINGS]
    options += [base[:-3] + ".ts" for base in bases if base.endswith(".js")]  # TypeScript writes .js
    return next(((option, sure) for option in options if option in files and option != path), None)


def imports(source: Source, files: Iterable[str], module: str) -> tuple[list[Edge], list[tuple[str, int]]]:
    """Links to the files this one imports, and the outside packages it names, each with its line."""
    path, text, edges, outside = source.path, source.text, {}, []

    def line_of(at: int) -> int:
        return text.count("\n", 0, at) + 1

    def link(target: str, at: int, sure: Confidence, rule: str) -> None:
        line = line_of(at)
        edge = edges.setdefault(target, Edge(path, target, EdgeKind.IMPORTS))
        edge.evidence.append(Evidence(path, line, line, text.split("\n")[line - 1].strip()[:240], sure, rule))

    if path.endswith(JS):
        for m in _JS_IMPORT.finditer(text):
            if source.code[m.start()] == " " and text[m.start()] != " ":
                continue  # inside a comment
            name, at = m["a"] or m["b"] or m["c"], m.end() - 1
            if name[0] not in ".@~/" or (name[0] == "@" and name[1] != "/"):
                if not name.startswith("node:") and name.split("/")[0] not in _NODE:
                    outside.append(("/".join(name.split("/")[:2 if name[0] == "@" else 1]), line_of(at)))
                continue
            found = _locate(path, name, files)
            if not found:
                continue
            target, sure = found
            link(target, at, sure, "Import line names this file" if sure is SURE else "Assumes this alias means `src/`")
            what = m["what"] or m["left"] or ""
            listed = re.search(r"\{([^}]*)\}", what)
            for item in re.split(r",", listed[1]) if listed else []:
                there, _, here = re.sub(r"^\s*type\s+", "", item).replace(" as ", ":").partition(":")
                if there.strip():
                    source.names[(here or there).strip()] = (target, there.strip())
            for alone in re.findall(r"[\w$]+", re.sub(r"\{[^}]*\}|\bas\b|\btype\b", " ", what)):
                if m["member"]:
                    source.names[alone] = (target, m["member"])
                else:
                    source.spaces[alone] = target
    elif path.endswith(".go"):
        head = source.text[:next((m.start() for m in re.finditer(r"^(?:func|type|var|const)\b", source.code, re.M)), len(text))]
        for m in _GO_IMPORT.finditer(head):
            name = m[2]
            if module and (name == module or name.startswith(module + "/")):
                folder = name[len(module):].strip("/")
                source.spaces[m[1] or name.rsplit("/", 1)[-1]] = folder + "/"
            elif "." in name.split("/")[0]:
                outside.append(("/".join(name.split("/")[:3]), line_of(m.start(2))))
    elif path.endswith((".rs", ".swift", ".java", ".kt", ".scala")):
        for m in _NAMED.finditer(source.code):
            words = re.split(r"[.:]+", m[1])
            if words[0] not in {"std", "core", "alloc", "crate", "self", "super", "java", "javax", "kotlin", "scala", "Foundation", "Swift"}:
                own = "/".join(words[:3]) if path.endswith((".java", ".kt", ".scala")) else words[0] + "/"
                if not any(own in f for f in files):
                    outside.append((".".join(words[:3]) if path.endswith((".java", ".kt", ".scala")) else words[0], line_of(m.start(1))))
    else:
        for m in _INCLUDE.finditer(text):
            if found := _locate(path, m[1], files):
                link(found[0], m.start(1), SURE, "Import line names this file")
            elif path.endswith((".rb", ".dart")) and not m[1].startswith((".", "dart:")):
                outside.append((m[1].removeprefix("package:").split("/")[0], line_of(m.start(1))))
    return list(edges.values()), outside


# --- links -----------------------------------------------------------------------------------

_MENTION = re.compile(r"(?<![\w$])([A-Za-z_$][\w$]*)(\s*\()?")
_BEFORE = re.compile(r"(?:([A-Za-z_$][\w$]*)|[)\]])?\s*(?:\?\.|\.|->|::)\s*$")
# Three ways to say what a variable is: `c *Context`, `req: Request`, and `x = new Cart` or `x := &Cart{`.
_DECLARED = {
    ".go": r"\b(?P<var>\w+)[ \t]+\*?(?P<type>[A-Z]\w*)\b(?=[ \t]*[,)])|\b(?P<var2>\w+)[ \t]*:=[ \t]*&?(?P<type2>[A-Z]\w*)\{",
    ".ts": r"\b(?P<var>\w+)\??[ \t]*:[ \t]*(?P<type>[A-Z]\w*)\b|\b(?P<var2>\w+)[ \t]*=[ \t]*new[ \t]+(?P<type2>[A-Z]\w*)",
    ".java": r"\b(?P<type>[A-Z]\w*)(?:<[^>\n]*>)?[ \t]*[&*]?[ \t]+[&*]?(?P<var>\w+)[ \t]*[=;,):]|\b(?P<var2>\w+)[ \t]*=[ \t]*new[ \t]+(?P<type2>[A-Z]\w*)",
}
_DECLARED = {ending: re.compile(pattern) for ending, pattern in _DECLARED.items()}


def _declared(source: Source) -> None:
    ending = "." + source.path.rsplit(".", 1)[-1]
    known = ".go" if ending == ".go" else ".java" if ending in TYPED else ".ts" if ending in (*JS, ".kt", ".swift", ".rs", ".scala") else ""
    if known:
        starts = [0] + [m.end() for m in re.finditer("\n", source.code)]
        for m in _DECLARED[known].finditer(source.code):
            part = source.owner[bisect_right(starts, m.start())]
            source.types.setdefault((part, m["var"] or m["var2"]), m["type"] or m["type2"])


def _distinct(name: str) -> bool:
    """`sendFile` can hardly mean anything else. `path` or `list` may be any ordinary word."""
    return len(name) > 3 and not (name.islower() and name.isalpha())


def connect(sources: dict[str, Source], is_test: Callable[[str], bool]) -> list[Edge]:
    """Link each part to the parts it mentions, using the surest reading of each name."""
    top: dict[str, dict[str, Symbol]] = {}
    folder: dict[str, dict[str, Symbol]] = defaultdict(dict)
    named: dict[str, list[Symbol]] = defaultdict(list)
    whole: dict[str, list[Symbol]] = defaultdict(list)
    symbols: dict[str, Symbol] = {}
    parts = (SymbolKind.TEST, SymbolKind.ROUTE)
    for path, source in sources.items():
        symbols |= {s.id: s for s in source.symbols}
        top[path] = {}
        for s in source.symbols:
            if s.kind in parts:
                continue
            if s.parent == path:
                top[path].setdefault(s.name, s)
            if path.endswith(".go") and s.parent == path:
                folder[dirname(path) + "/"].setdefault(s.name, s)
            if not is_test(path):
                named[s.name].append(s)
                whole[s.qualname].append(s)

    def lookup(source: Source, user: str, on: str | None, dotted: bool, name: str, called: bool) -> tuple[Symbol, Confidence, str] | None:
        path = source.path
        if on in ("this", "self", "cls"):
            above = symbols[user].qualname.split(".")[:-1] if user in symbols else []
            while above:
                if match := symbols.get(f"{path}::{'.'.join(above)}.{name}"):
                    return match, LIKELY, f"`{on}.{name}` is defined next to it in this file"
                above.pop()
        elif on and (declared := next((source.types[p, on] for p in (user, symbols[user].parent if user in symbols else path, path) if (p, on) in source.types), None)):
            found = whole.get(f"{declared}.{name}", [])
            if match := next((s for s in found if dirname(s.file) == dirname(path)), found[0] if len(found) == 1 else None):
                return match, LIKELY, f"`{on}` is declared as `{declared}`"
        elif on and on in source.spaces:
            space = source.spaces[on]
            if match := (folder.get(space, {}) if space.endswith("/") else top.get(space, {})).get(name):
                return match, SURE, f"`{on}` is imported from `{space.strip('/') or 'the top folder'}`"
        elif on and (found := whole.get(f"{on}.{name}", [])):
            if len(found) == 1:
                return found[0], MAYBE, f"The only `{on}.{name}` in the project"
        elif not dotted:
            if name in source.names:
                space, there = source.names[name]
                if match := top.get(space, {}).get(there):
                    return match, SURE, f"Imported by name from `{space}`"
            if match := top[path].get(name):
                return match, LIKELY, "Defined in this same file"
            if name in source.spaces and called:  # `const send = require('./send')`, then `send()`
                own = top.get(source.spaces[name], {})
                if match := own.get(name) or (next(iter(own.values())) if len(own) == 1 else None):
                    return match, LIKELY, f"Imported from `{source.spaces[name]}`"
            if path.endswith(".go") and (match := folder[dirname(path) + "/"].get(name)):
                return match, LIKELY, "Go files in the same folder share their names"
        if _distinct(name) and (called or not dotted) and len(named.get(name, [])) == 1:
            return named[name][0], MAYBE, "The only part of the project with this name"
        return None

    edges: dict[tuple[str, str], Edge] = {}
    for path, source in sources.items():
        _declared(source)
        lines, starts = source.text.split("\n"), [0] + [m.end() for m in re.finditer("\n", source.code)]
        for m in _MENTION.finditer(source.code):
            name, called = m[1], bool(m[2])
            if len(name) < 2 or not (name in named or name in top[path] or name in source.names or name in source.spaces or path.endswith(".go")):
                continue
            line = bisect_right(starts, m.start())
            user, before = source.owner[line], _BEFORE.search(source.code, max(0, m.start() - 60), m.start())
            found = lookup(source, user, before[1] if before else None, bool(before), name, called)
            if not found or found[0].id == user or user.startswith(found[0].id + "."):
                continue
            target, sure, rule = found
            if target.file == path and target.line == line:
                continue
            kind = EdgeKind.CALLS if called and target.kind in (SymbolKind.FUNCTION, SymbolKind.METHOD) else EdgeKind.REFERENCES
            edge = edges.setdefault((user, target.id), Edge(user, target.id, kind))
            if len(edge.evidence) < 12 and not any(e.line == line for e in edge.evidence):
                edge.evidence.append(Evidence(path, line, line, lines[line - 1].strip()[:240], sure, rule))
    return list(edges.values())
