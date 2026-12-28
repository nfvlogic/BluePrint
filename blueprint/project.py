"""Reads a project folder: every file, the parts inside the code, and what connects them.

Nothing in the project is changed or run. Git is only asked which files belong to the project, and because a project's
own settings can name programs for git to start, those are switched off. Files that usually hold secrets are never read.
"""

from __future__ import annotations

import ast
import hashlib
import os
import re
import subprocess
import sys
import warnings
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from posixpath import basename, commonpath

from .behavior import Behavior, PatternReader, PythonReader
from .collector import Collector
from .flask import join
from .generic import JS, comment_above, connect, imports, read
from .imports import ImportResolver
from .known import OUTSIDE
from .lines import PythonLines
from .linker import Linker
from .model import Confidence, Edge, EdgeKind, Evidence, Symbol, SymbolKind
from .patterns import lines_of

_GIT = ["git", "--no-pager", "-c", "core.fsmonitor=false", "-c", "core.hooksPath=/dev/null", "-c", "core.quotePath=false"]
_ENV = {"GIT_OPTIONAL_LOCKS": "0", "GIT_NO_LAZY_FETCH": "1", "GIT_TERMINAL_PROMPT": "0"}

CODE = tuple(".py .js .jsx .mjs .cjs .ts .tsx .vue .svelte .go .rs .java .kt .swift .c .h .cc .cpp .hpp "
             ".m .cs .rb .php .scala .dart .lua .ex .exs".split())
COPIED = re.compile(r"(^|/)(node_modules|vendor|third_party|bower_components|dist|\.next|target)/|\.min\.\w+$|\.pb\.go$")
SECRET = re.compile(r"(^|/)(\.env(?!\.(example|sample|template))[^/]*|(?!(example|sample|template)\.env$)[^/]*\.env|\.netrc|_netrc|\.pgpass|"
                    r"\.npmrc|\.pypirc|\.htpasswd|\.git-credentials|id_(rsa|dsa|ecdsa|ed25519)[^/]*|credentials[^/]*|secrets?\.\w+|"
                    r"service[-_]?account[^/]*\.json|[^/]*\.(pem|key|p12|pfx|keystore|jks|tfvars|tfstate)(\.backup)?)$", re.I)
_TEST = re.compile(r"(^|/)(tests?|testdata|specs?|__tests__|e2e)/|(^|/)(test_[^/]*|conftest\.py|tests\.py)$|"
                   r"[._-]test(-d)?\.\w+$|[._-]spec\.(rb|[cm]?[jt]sx?)$")
_LEAVE = {".git", ".hg", ".svn", ".venv", "venv", "node_modules", "__pycache__", ".idea", ".vscode", ".tox", ".next", "site-packages"}
_MAX_BYTES = 1_000_000
_ADDRESS = re.compile(r"""(?<=["'`])https?://((?:[\w-]+\.)*[\w-]+\.[a-z]{2,})(/[\w./-]*)?""")


def is_test(path: str) -> bool:
    return bool(_TEST.search(path)) and not path.startswith(("docs/", "doc/"))  # `docs/specs` holds plans, not checks


def is_side(path: str) -> bool:
    """Checks, examples and pages of documentation: they use the working code, and not the other way round."""
    return is_test(path) or bool(re.search(r"(^|/)(docs?|examples?|samples|demos?|bench\w*)/", path))


@dataclass(slots=True)
class Project:
    root: Path
    name: str
    files: list[str]
    texts: dict[str, str]  # every readable text file
    code: set[str]  # the files whose parts were read
    symbols: dict[str, Symbol] = field(default_factory=dict)
    edges: list[Edge] = field(default_factory=list)
    behavior: dict[str, Behavior] = field(default_factory=dict)  # part -> what it takes, gives back, refuses, changes and touches
    says: dict[str, dict[int, str]] = field(default_factory=dict)  # file -> what its lines do, in words
    routes: dict[str, list[str]] = field(default_factory=dict)  # function -> the web addresses it answers
    outside: dict[str, list[tuple[str, int]]] = field(default_factory=lambda: defaultdict(list))  # package or address -> where it is used
    addresses: set[str] = field(default_factory=set)  # the outside names that are web addresses
    stories: dict[str, dict] = field(default_factory=dict)  # function that answers an address -> what a person meets there
    url: str = ""  # where the same files can be read online
    online: set[str] = field(default_factory=set)


def git(root: Path, *args: str) -> str:
    """Ask git a question. An empty answer when the folder isn't a git project."""
    try:
        done = subprocess.run([*_GIT, "-C", str(root), *args], env=os.environ | _ENV, stdin=subprocess.DEVNULL, capture_output=True)
    except FileNotFoundError:
        return ""
    return "" if done.returncode else done.stdout.decode("utf-8", "replace")


def listing(root: Path) -> list[str]:
    """The project's own files: what git keeps or would keep, or everything in a plain folder."""
    names = git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard").split("\0")[:-1]
    if not names:
        for folder, inner, files in os.walk(root):
            inner[:] = [d for d in inner if d not in _LEAVE]
            names += [os.path.relpath(os.path.join(folder, f), root).replace(os.sep, "/") for f in files if f != ".DS_Store"]
    # A link could point anywhere on the computer, so links are left out, and so is anything reached through one.
    return sorted({n for n in names if (root / n).is_file() and not (root / n).is_symlink() and (root / n).resolve().is_relative_to(root)})


def text_of(path: Path) -> str | None:
    try:
        if path.stat().st_size > _MAX_BYTES:
            return None
        data = path.read_bytes()
    except OSError:  # a file this account may not read
        return None
    return None if b"\0" in data[:8000] else data.decode("utf-8-sig", "replace").replace("\r\n", "\n").replace("\r", "\n")


def _python(project: Project) -> None:
    modules = {}
    python = [p for p in project.code if p.endswith(".py")]
    for path in python:
        text = project.texts[path]
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")  # odd escapes in someone else's code
                tree = ast.parse(text)
                modules[path], project.says[path] = Collector(path, text, tree).facts, PythonLines(text, tree).says
        except (SyntaxError, ValueError, RecursionError):
            continue
    linker = Linker(modules, ImportResolver(python))
    linker.link_hierarchy()
    for module in modules.values():
        linker.link_module(module)
        docs = {s.id: s for s in module.symbols}
        for key, f in module.functions.items():
            project.behavior[key] = PythonReader(f.node, module.lines, docs[key], f.scope, docs[docs[key].parent].doc).found
        for symbol in module.symbols:
            if not symbol.doc and symbol.kind is not SymbolKind.MODULE:
                symbol.doc = comment_above(module.lines, symbol.start_line, ("#",))
    project.symbols |= linker.symbols
    for edge in linker.edges.values():
        if not edge.dst.startswith("external:"):
            project.edges.append(edge)
        elif (package := edge.dst.removeprefix("external:")) not in sys.stdlib_module_names:
            project.outside[package] += [(edge.src, e.line) for e in edge.evidence]


def _others(project: Project) -> None:
    sources = {p: read(p, project.texts[p], is_test(p)) for p in sorted(project.code) if not p.endswith(".py")}
    module = re.search(r"^module\s+(\S+)", project.texts.get("go.mod", ""), re.M)
    for path, text in project.texts.items():
        if not path.endswith(".py") and (says := lines_of(path, text, sources.get(path))):
            project.says[path] = says
    for path, source in sources.items():
        edges, outside = imports(source, sources, module[1] if module else "")
        project.edges += edges
        for package, line in outside:
            project.outside[package].append((path, line))
    project.edges += connect(sources, is_test)
    project.symbols |= {s.id: s for source in sources.values() for s in source.symbols}
    for source in sources.values():
        for symbol in source.symbols:
            if symbol.kind in (SymbolKind.FUNCTION, SymbolKind.METHOD, SymbolKind.ROUTE):
                project.behavior[symbol.id] = PatternReader(source, symbol).found


def _holders(project: Project):
    """Finds the smallest part of the code around a line, or the file itself."""
    parts: dict[str, list[Symbol]] = defaultdict(list)
    for symbol in project.symbols.values():
        parts[symbol.file].append(symbol)

    def holder(path: str, line: int) -> str:
        inside = [s for s in parts[path] if s.start_line <= line <= s.end_line and s.kind is not SymbolKind.MODULE]
        return min(inside, key=lambda s: s.end_line - s.start_line).id if inside else path

    return holder


def _named_files(project: Project, holder) -> None:
    """Pages, templates and data files that code opens by name: `render_template("blog/index.html")`."""
    by_name: dict[str, list[str]] = defaultdict(list)
    scripts: dict[str, list[str]] = defaultdict(list)
    for path in project.files:
        if path in project.code and path.endswith(JS):
            scripts[basename(path)].append(path)
        if path not in project.code:
            by_name[basename(path)].append(path)
            if re.search(r"(^|/)(views|templates)/", path):
                by_name["render " + basename(path).split(".")[0]].append(path)
    for path, text in project.texts.items():
        if path not in project.code and not path.endswith((".html", ".htm", ".jinja", ".jinja2", ".j2", ".ejs", ".hbs", ".tmpl")):
            continue
        seen = set()
        for m in re.finditer(r"""((?:render|include)\w*\(\s*)?(["'`])(?:\.{0,2}/)*([\w./-]*\w)\2""", text):
            name = m[3]
            found = by_name.get(basename(name)) or ([] if path in project.code else scripts.get(basename(name), [])) if "." in name else by_name.get("render " + basename(name), []) if m[1] else []
            found = [f for f in found if f != path and (("/" + f).endswith("/" + name) or "." not in name and f"/{name}." in "/" + f)]
            if not found:
                continue
            near = sorted(found, key=lambda f: (-len(commonpath([path, f])), len(f)))[0]  # the one closest to this file
            line = text.count("\n", 0, m.start()) + 1
            user = holder(path, line)
            if (user, near) not in seen:
                seen.add((user, near))
                evidence = Evidence(path, line, line, "", Confidence.INFERRED, f"The code names this file: `{name}`")
                project.edges.append(Edge(user, near, EdgeKind.REFERENCES, [evidence]))


def _tidy(project: Project) -> None:
    """Leave out values that nobody uses and nobody explained. They would only be noise."""
    working = {s.id for s in project.symbols.values() if s.kind in (SymbolKind.FUNCTION, SymbolKind.METHOD, SymbolKind.TEST, SymbolKind.ROUTE)}
    parents = {s.parent for s in project.symbols.values()}
    for symbol in list(project.symbols.values()):  # a value inside a function is a step of its work, not a part of its own
        if symbol.kind is SymbolKind.VARIABLE and symbol.parent in working and symbol.id not in parents:
            del project.symbols[symbol.id]
    project.edges = [e for e in project.edges if "::" not in e.dst or e.dst in project.symbols]
    used = {e.dst for e in project.edges} | {s.parent for s in project.symbols.values()}
    for symbol in list(project.symbols.values()):
        if symbol.kind is SymbolKind.VARIABLE and symbol.id not in used and not symbol.doc and not symbol.name.isupper():
            del project.symbols[symbol.id]
    for edge in project.edges:
        if edge.src not in project.symbols and "::" in edge.src:
            edge.src = edge.src.split("::")[0]  # what a dropped value used, its file uses


def _services(project: Project) -> None:
    """Services the project starts (Docker Compose files) and web services its code talks to."""
    for path, text in project.texts.items():
        if re.search(r"(^|/)(docker-)?compose[\w.-]*\.ya?ml$", path) and (block := re.search(r"^services:[ \t]*\n((?:[ \t#].*\n?|\n)*)", text, re.M)):
            first, entries = text.count("\n", 0, block.start(1)) + 1, list(re.finditer(r"^( +)([\w.-]+):[ \t]*(?:#.*)?$", block[1], re.M))
            entries = [e for e in entries if e[1] == entries[0][1]]
            for entry, following in zip(entries, [*entries[1:], None]):
                body = block[1][entry.start():following.start() if following else None]
                line = first + block[1].count("\n", 0, entry.start())
                image = re.search(r"^\s+image:\s*[\"']?([^\s\"']+)", body, re.M)
                build = re.search(r"^\s+build:\s*[\"']?([^\s\"']*)", body, re.M)
                tag = f"image:{image[1]}" if image else f"build:{build[1] or '.'}" if build else ""
                symbol = Symbol(f"{path}::{entry[2]}", SymbolKind.SERVICE, entry[2], entry[2], path, line, line, line + body.rstrip().count("\n"), path, tags=[tag])
                project.symbols[symbol.id] = symbol
        if path in project.code and not is_test(path):
            for m in _ADDRESS.finditer(text):
                if re.search(r"(^|[.-])api([.-]|$)", m[1]) or (m[2] or "").startswith(("/api", "/v1", "/v2", "/graphql")):
                    if not m[1].endswith((".example", "example.com", "example.org")):
                        project.addresses.add(m[1])
                        project.outside[m[1]].append((path, text.count("\n", 0, m.start()) + 1))


def load(root: Path) -> Project:
    root = root.resolve()
    files = listing(root)
    texts = {f: text for f in files if not COPIED.search(f) and not SECRET.search(f) and (text := text_of(root / f)) is not None}
    own = re.search(r"^\[project\][^\[]*?^name\s*=\s*[\"']([\w.-]+)", texts.get("pyproject.toml", ""), re.M)
    project = Project(root, own[1].lower() if own else root.name, files, texts, {f for f in texts if f.endswith(CODE)})
    _python(project)
    _others(project)
    _services(project)
    holder = _holders(project)
    _named_files(project, holder)
    join(project, is_test, is_side, holder)
    _tidy(project)
    # When a function calls something with its own name, a match on the name alone would only guess.
    project.edges = [e for e in project.edges if e.confidence is not Confidence.POSSIBLE or e.src.split(".")[-1] != e.dst.split(".")[-1]]
    # Working code that seems to use a check or an example almost always just shares a name with it.
    project.edges = [e for e in project.edges if e.confidence is Confidence.CONFIRMED or is_side(e.src) or not is_side(e.dst)]
    # Packages that only the checks name, and nobody knows, are usually pretend ones made for a check.
    project.outside = {n: uses for n, uses in project.outside.items() if n in OUTSIDE or not all(is_test(f) for f, _ in uses)}
    github = re.search(r"github\.com[:/]([\w.-]+/[\w.-]+?)(?:\.git)?\s", git(root, "remote", "-v"))
    if github and git(root, "branch", "-r", "--contains", "HEAD").strip():
        head, prefix = git(root, "rev-parse", "HEAD").strip(), git(root, "rev-parse", "--show-prefix").strip()
        project.url = f"https://github.com/{github[1]}/blob/{head}/{prefix}"
        for entry in git(root, "ls-tree", "-r", "-z", "HEAD").split("\0")[:-1]:
            meta, _, path = entry.partition("\t")
            if path in texts:  # only files that are exactly as published, so line numbers always match
                data = (root / path).read_bytes()
                if hashlib.sha1(b"blob %d\0" % len(data) + data, usedforsecurity=False).hexdigest() == meta.split()[2]:
                    project.online.add(path)
    return project
