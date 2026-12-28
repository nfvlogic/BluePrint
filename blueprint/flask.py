"""Joins the pieces of a Flask app that only find each other while it runs.

A page's links and forms lead to the function that answers their address. So do the addresses its scripts ask for, and a
check's `client.get("/login")`. A function that runs SQL leads to the table, also when Python code creates that table. A project can hold several apps, each in a folder with its own settings
file, and nothing is joined from one app to another by mistake.
"""

from __future__ import annotations

import ast
import re
import warnings
from collections import defaultdict
from dataclasses import dataclass
from posixpath import basename, commonpath, dirname

from .addons import is_table
from .behavior import TAKES, TOUCH
from .collector import dotted
from .generic import JS, comment_above
from .model import Confidence, Edge, EdgeKind, Evidence, Symbol, SymbolKind
from .phrases import joined, split
from .stories import read

PAGES = (".html", ".htm", ".jinja", ".jinja2", ".j2")
_HOME = {"pyproject.toml", "setup.py", "requirements.txt", "Pipfile", "package.json"}
_VERBS = {"get", "post", "put", "patch", "delete"}
_ANY = "\1"  # stands for a value that is only known while the app runs

_WORTH = re.compile(r"[Bb]lueprint\(|add_url_rule\(|client|login_view|Column\(|mapped_column\(|\.(?:route|get|post|put|patch|delete)\(\s*[rf]?[\"']")
_NAMED = re.compile(r"""(?:\burl_for\(|\blogin_view\s*=)\s*["']([\w.]+)["']""")
_LEADS = re.compile(r"""(?<![.\w-])(href|action|src|hx-(?:get|post|put|patch|delete))\s*=\s*["'](/[^"'\s]*)["']""")
# An address in a script, with whatever is added to it: `"/api/posts/" + id + "/likes"`.
_ADDED = r"""\s*\+\s*(?:(["'`])([^"'`\n]*)\%d|(?:[\w$.?]+|\((?:[^()\n]|\([^()\n]*\))*\))+)"""
_WRITTEN = re.compile(r"""(["'`])(/[^"'`\s]*)\1((?:""" + _ADDED % 4 + ")*)")
_ADDED = re.compile(_ADDED % 1)
_NOT_ASKED = re.compile(r"""[+]\s*$|[=!]==?\s*$|\bcase\s*$|\b(?:startsWith|endsWith|includes|split|join|replace|indexOf)\(\s*$""")
_LOOKS = re.compile(r"\b([A-Z]\w*)\.query\b|\b(?:select|session\.(?:query|get)|(?:get|first|one)_or_404)\(\s*([A-Z]\w*)")  # SQLAlchemy
_ASKS = re.compile(r"""\brequest\.(form|args|files|json|cookies|headers|values)(?:\.get(?:list)?\(|\[)\s*["']([\w-]+)["']""")
_FROM = {"form": "the form that was sent", "args": "the part of the address after the `?`", "files": "the files that were sent", "values": "the form or the address",
         "json": "the JSON that was sent", "cookies": "the visitor's cookies", "headers": "the headers of the request"}
_KINDS = {"int": "a whole number", "float": "a number", "path": "text that may hold a `/`", "uuid": "a unique id"}
_TABLE = re.compile(r"""\bCREATE\s+TABLE(?:\s+IF\s+NOT\s+EXISTS)?\s+["`\[]?(?:\w+["`\]]?\.["`\[]?)?(\w+)["`\]]?\s*\(""", re.I)


@dataclass(slots=True)
class Route:
    """An address the app answers: `/post/<int:id>`."""

    address: str
    verbs: tuple[str, ...]
    id: str  # the function behind it
    line: int
    endpoint: str  # the name `url_for` knows it by
    home: str

    def fits(self, used: str) -> bool:
        parts = (f"(?:[0-9]+|{_ANY})" if p.startswith("<int:") else ".+" if p.startswith("<path:") else "[^/]+" if p[:1] == "<" else re.escape(p)
                 for p in re.split(r"(<[^>]*>)", self.address))
        return bool(re.fullmatch("".join(parts).rstrip("/") + "/?", used))


def _text(node: ast.expr | None) -> str | None:
    """A text written in the code. Values filled in later become `_ANY`."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.JoinedStr):
        return "".join(str(v.value) if isinstance(v, ast.Constant) else _ANY for v in node.values)
    return None


def _given(call: ast.Call, name: str, at: int = 99) -> ast.expr | None:
    return next((k.value for k in call.keywords if k.arg == name), call.args[at] if at < len(call.args) else None)


class App:
    def __init__(self, project, is_test, is_side, holder):
        self.project, self.is_test, self.is_side, self.holder = project, is_test, is_side, holder
        self.homes = sorted({dirname(f) for f in project.files if basename(f) in _HOME and not is_test(f)}, key=len, reverse=True)
        self.named: dict[tuple[str, int], set[str]] = defaultdict(set)  # file and line -> the parts named there
        for edge in project.edges:
            for e in edge.evidence:
                self.named[e.file, e.line].add(edge.dst)
        self.trees = {}
        for path in project.code:
            if path.endswith(".py") and _WORTH.search(project.texts[path]):
                try:
                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore")
                        self.trees[path] = ast.parse(project.texts[path])
                except (SyntaxError, ValueError, RecursionError):
                    continue
        self.routes: list[Route] = []
        self.makers: dict[str, str] = {}  # a script's function that writes the start of an address -> that start
        self.models: set[tuple[str, str]] = set()  # app and name of every table written as a class
        self.guarded: dict[str, int] = {}  # functions that Flask-Login keeps for visitors who are logged in -> the line that says so
        self.other: dict[tuple[str, str], str] = {}  # a second name for an address: app and name -> address

    def home(self, path: str) -> str:
        return next((h for h in self.homes if not h or path.startswith(h + "/")), "")

    def link(self, path: str, line: int, target: str, rule: str, sure: Confidence = Confidence.INFERRED) -> None:
        source = self.holder(path, line)
        if source != target and not target.startswith(source + "."):
            self.project.edges.append(Edge(source, target, EdgeKind.REFERENCES, [Evidence(path, line, line, "", sure, rule)]))

    # --- addresses ----------------------------------------------------------------------------

    def read_routes(self) -> None:
        calls = [(path, n) for path, tree in self.trees.items() if not self.is_test(path) for n in ast.walk(tree) if isinstance(n, (ast.Call, ast.Assign, ast.FunctionDef, ast.AsyncFunctionDef))]
        blueprints: dict[str, tuple[str, str]] = {}
        for path, n in calls:
            if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call) and dotted(n.value.func).split(".")[-1] == "Blueprint" and isinstance(n.targets[0], ast.Name):
                if name := _text(_given(n.value, "name", 0)):
                    blueprints[f"{path}::{n.targets[0].id}"] = name, self.prefix(_given(n.value, "url_prefix"))

        def blueprint(path: str, node: ast.expr) -> str | None:
            own, name = f"{path}::{dotted(node)}", dotted(node).split(".")[-1]
            if own in blueprints or not name:
                return own if name else None
            found = [t for t in self.named[path, node.lineno] if t in blueprints]
            found = [t for t in found if t.endswith("::" + name) or re.search(rf"\b{t.split('::')[1]} as {name}\b", self.project.texts[path])]
            return found[0] if len(found) == 1 else None

        mounts: dict[str, tuple[str | None, str | None]] = {}
        for path, n in calls:
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "register_blueprint" and n.args and (child := blueprint(path, n.args[0])):
                over = _given(n, "url_prefix")
                mounts[child] = blueprint(path, n.func.value), self.prefix(over) if over else None

        def full(key: str | None, depth: int = 0) -> tuple[str, str]:
            """The start of every name and every address in a blueprint, which can sit inside another one."""
            if key is None or depth > 5:
                return "", ""
            (name, prefix), (parent, over) = blueprints[key], mounts.get(key, (None, None))
            before = full(parent, depth + 1)
            return f"{before[0]}{name}.", before[1] + (prefix if over is None else over)

        functions = {(s.file, s.line): s.id for s in self.project.symbols.values() if s.kind in (SymbolKind.FUNCTION, SymbolKind.METHOD)}
        for path, n in calls:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and (key := functions.get((path, n.lineno))):
                for d in n.decorator_list:
                    if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.func.attr in _VERBS | {"route"}:
                        self.add(path, d, key, full(blueprint(path, d.func.value)), _text(_given(d, "endpoint")) or n.name)
                    elif dotted(d).split(".")[-1] == "login_required" and "flask_login" in self.project.texts[path]:
                        self.guarded[key] = d.lineno
            elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "add_url_rule":
                start, view = full(blueprint(path, n.func.value)), _given(n, "view_func", 2)
                name = _text(_given(n, "endpoint", 1))
                if view is None and name and (rule := _text(_given(n, "rule", 0))):
                    self.other[self.home(path), start[0] + name] = start[1] + rule
                elif view is not None:
                    parts = [self.project.symbols[t] for line in range(view.lineno, (view.end_lineno or view.lineno) + 1) for t in self.named[path, line] if t in self.project.symbols]
                    parts = [s for s in parts if s.kind in (SymbolKind.FUNCTION, SymbolKind.CLASS)]
                    if len(parts) == 1:
                        made = _text(view.args[0]) if isinstance(view, ast.Call) and view.args else None  # `Page.as_view("page")`
                        self.add(path, n, parts[0].id, start, name or made or parts[0].name)

    @staticmethod
    def prefix(node: ast.expr | None) -> str:
        return "" if node is None or isinstance(node, ast.Constant) and node.value is None else "…" if (text := _text(node)) is None or _ANY in text else text.rstrip("/")

    def add(self, path: str, call: ast.Call, key: str, start: tuple[str, str], name: str) -> None:
        rule = _text(_given(call, "rule", 0) or _given(call, "path"))
        if rule is None or _ANY in rule or rule[:1] not in ("/", "") or not rule and not start[1]:
            return
        verb, methods = call.func.attr.upper(), _given(call, "methods")
        verbs = (verb,) if verb.lower() in _VERBS else tuple(v.upper() for e in methods.elts if (v := _text(e))) if isinstance(methods, (ast.List, ast.Tuple, ast.Set)) else ("GET",)
        rule = re.sub(r"<(?!any\()(\w+)\([^)]*\):", r"<\1:", rule)  # `<int(max=9):id>` is `<int:id>` with a limit
        self.routes.append(Route(start[1] + rule, verbs or ("GET",), key, call.lineno, start[0] + name, self.home(path)))

    def answering(self, path: str, used: str, verb: str = "") -> list[Route]:
        """The functions that answer an address, for someone who asks from the file `path`."""
        used = re.split(r"[?#]", used)[0] or "/"
        if used.startswith("/static/"):
            return []
        near = [r for r in self.routes if r.home == self.home(path)] or ([] if self.is_side(path) else [r for r in self.routes if not self.is_side(r.id.split("::")[0])])
        found = [r for r in near if r.fits(used)]
        found = [r for r in found if verb in r.verbs] or found
        fewest = min((r.address.count("<") for r in found), default=0)  # `/post/new` before `/post/<name>`
        return [r for r in found if r.address.count("<") == fewest][:1 if verb else 3]

    # --- who leads there ----------------------------------------------------------------------

    def read_links(self) -> None:
        shows: dict[str, set[str]] = defaultdict(set)  # page -> the functions that show it
        for edge in self.project.edges:
            if edge.dst.endswith(PAGES):
                shows[edge.dst].add(edge.src)
        by_name = {(r.home, r.endpoint): r for r in self.routes}
        forms = [(e.src, e.dst) for e in self.project.edges if e.kind is EdgeKind.INSTANTIATES and e.dst.endswith("Form") and e.src in self.project.symbols]
        for path, text in self.project.texts.items():
            page = path.endswith(PAGES)
            if not page and path not in self.project.code:
                continue
            for m in _NAMED.finditer(re.sub(r"^[ \t]*#.*", "", text, flags=re.M)):
                name, home = m[1], self.home(path)
                if name[0] == ".":  # in the same blueprint as this file
                    name = next((r.endpoint.rpartition(".")[0] for r in self.routes if r.id.startswith(path + "::")), "") + name
                found = [r] if (r := by_name.get((home, name))) else self.answering(path, self.other[home, name], "GET") if (home, name) in self.other else []
                for r in found:
                    self.link(path, m.string.count("\n", 0, m.start()) + 1, r.id, f"The code asks for the address of `{name}`")
                    if "login_view" in m[0]:
                        self.guard(home, r)
            for maker, form in forms if page else ():  # the function makes a form and hands it to this page
                if maker in shows[path] and (var := re.search(rf"(\w+)\s*=\s*(?:\w+\.)*{form.split('::')[-1]}\(", code := self.source(maker))):
                    if (given := re.search(rf"(\w+)\s*=\s*{var[1]}\s*[,)]", code)) and (used := re.search(rf"\{{[{{%][^}}]*\b{given[1]}\b", text)):
                        self.link(path, text.count("\n", 0, used.start()) + 1, form, f"The page shows this form, which `{maker.split('::')[-1]}` hands to it")
            if self.routes and (page or path.endswith(JS)):
                text = re.sub(r"\{\{[^\n]*?\}\}|\$\{[^}\n]*\}", _ANY, text)
                self.read_page(path, text, shows[path] if page else set())
                for start, end in [m.span(1) for m in re.finditer(r"<script\b[^>]*>(.*?)</script>", text, re.S)] if page else [(0, len(text))]:
                    self.read_script(path, text, start, end)
        for path, tree in self.trees.items():
            for n in ast.walk(tree) if self.is_test(path) else ():
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in _VERBS | {"open"} and n.args and (used := _text(n.args[0])) and used[0] == "/":
                    asker = n.func.value.func if isinstance(n.func.value, ast.Call) else n.func.value
                    if "client" in dotted(asker).split(".")[-1].lower():
                        for r in self.answering(path, used, n.func.attr.upper() if n.func.attr != "open" else ""):
                            self.link(path, n.lineno, r.id, f"It answers the address `{used.replace(_ANY, '…')}`")

    def source(self, key: str) -> str:
        s = self.project.symbols[key]
        return "\n".join(self.project.texts[s.file].split("\n")[s.line - 1:s.end_line])

    def guard(self, home: str, login: Route) -> None:
        """Flask-Login sends visitors who aren't logged in from every guarded page to this one."""
        for key in dict.fromkeys(r.id for r in self.routes if r.home == home and r.id != login.id):
            if key in self.guarded:
                self.project.edges.append(Edge(key, login.id, EdgeKind.REFERENCES, [Evidence(key.split("::")[0], self.guarded[key], self.guarded[key], "", Confidence.INFERRED, "Visitors who are not logged in are sent here")]))

    def read_models(self) -> None:
        """Tables written as classes name each other in text: `db.relationship("Post")` and `db.ForeignKey("users.id")`."""
        classes, tables = defaultdict(list), defaultdict(list)
        for path, tree in self.trees.items():
            for c in ast.walk(tree) if not self.is_test(path) else ():
                if isinstance(c, ast.ClassDef) and is_table(c) and (key := f"{path}::{c.name}") in self.project.symbols:
                    said = next((_text(s.value) for s in c.body if isinstance(s, ast.Assign) and dotted(s.targets[0]) == "__tablename__"), None)
                    classes[self.home(path), c.name].append((key, Confidence.CONFIRMED))
                    tables[self.home(path), said or re.sub(r"(?<=[a-z0-9])(?=[A-Z])", "_", c.name).lower()].append((key, Confidence.CONFIRMED if said else Confidence.INFERRED))
                    self.models.add((self.home(path), c.name))
        for path, tree in self.trees.items() if classes else ():
            for n in ast.walk(tree):
                if isinstance(n, ast.Call) and n.args and (name := _text(n.args[0])) and (last := dotted(n.func).split(".")[-1]) in ("relationship", "ForeignKey"):
                    found = classes[self.home(path), name.split(".")[-1]] if last == "relationship" else tables[self.home(path), name.rpartition(".")[0]]
                    if len(found) == 1:
                        self.link(path, n.lineno, found[0][0], "Its rows are linked to the rows of this table" if last == "relationship" else f"A column points to the rows of this table: `{name}`", found[0][1])

    def read_page(self, path: str, text: str, shown_by: set[str]) -> None:
        for m in _LEADS.finditer(text):
            how, used = m[1].lower(), m[2]
            around = text[text.rfind("<", 0, m.start()):text.find(">", m.end())]
            said = re.search(r"""\bmethod\s*=\s*["']?(get|post)\b""", around, re.I) if how == "action" else None
            verb = said[1] if said else last if (last := how.split("-")[-1]) in _VERBS else "get"
            for r in self.answering(path, used, verb.upper()):
                self.link(path, text.count("\n", 0, m.start()) + 1, r.id, f"It answers the address `{used.replace(_ANY, '…')}`")
        for m in re.finditer(r"<form\b([^>]*)>", text, re.I):
            if not re.search(r"""\baction\s*=\s*(?!["']["'])""", m[1], re.I):
                verb = "POST" if re.search(r"""\bmethod\s*=\s*["']?post""", m[1], re.I) else "GET"
                for r in {r.id: r for r in self.routes if r.id in shown_by and verb in r.verbs}.values():
                    self.link(path, text.count("\n", 0, m.start()) + 1, r.id, "The form goes back to the page's own address, which this function answers")

    def read_script(self, path: str, text: str, start: int, end: int) -> None:
        """Addresses a script asks for: `fetch("/api/posts")`, or `save("POST", "/api/posts/" + id)` with a helper of its own."""
        for m in _WRITTEN.finditer(text, start, end):
            before, after = text[max(start, m.start() - 90):m.start()], text[m.end():m.end() + 200].split(";")[0]
            row = text[text.rfind("\n", 0, m.start()) + 1:m.start()]
            if _NOT_ASKED.search(before) or re.search(r"(?:^|[^:\"'`])//|^\s*/?\*", row) or re.match(r"\s*:", after) and not re.search(r"\?\s*$", before):
                continue  # compared with something, part of a longer text, in a comment, or the name of an entry
            used = m[2] + "".join(_ANY if a[1] is None else a[2] for a in _ADDED.finditer(m[3]))
            said = (re.search(r"""["'`](get|post|put|patch|delete)["'`]\s*,\s*$""", before, re.I)
                    or re.match(r"""\s*,\s*\{?[^;]*?\b(?:method|type)\s*:\s*["'`](get|post|put|patch|delete)\b""", after, re.I)
                    or re.search(r"(?:\b|_)(get|post|put|patch|delete)(?:[A-Z_]\w*)?\(\s*$", before))
            if not said and (helper := re.search(r"(?<![.\w$])(\w+)\(\s*$", before)):  # `send("/api/x")`, where `send` itself says "POST"
                said = re.search(rf"\b{helper[1]}\s*(?:=\s*)?(?:async\s*)?\(\s*(?P<at>\w+)[^)]*\)\s*(?:=>|\{{)[^\0]{{0,300}}?[\"'`](?P<verb>GET|POST|PUT|PATCH|DELETE)[\"'`]\s*,\s*(?P=at)\b", text)
                said = {1: said["verb"]} if said else None
            verb = said[1].upper() if said else "GET" if re.search(r"\b(?:fetch|axios)\(\s*$|\b(?:href|location)\s*=\s*$", before) else ""
            line, found = text.count("\n", 0, m.start()) + 1, self.answering(path, used, verb)
            if used == "/" and not verb:
                continue
            for r in found:
                rule = f"It answers the address `{used.replace(_ANY, '…')}`"
                if len(found) > 1:
                    self.link(path, line, r.id, rule + ", but the script doesn't say here whether it reads or sends", Confidence.POSSIBLE)
                else:
                    self.link(path, line, r.id, rule)
            maker = self.project.symbols.get(self.holder(path, line))
            if maker and maker.kind is SymbolKind.FUNCTION and re.search(rf"\b(?:return|(?:const|let|var)\s+\w+\s*=|{re.escape(maker.name)}\b[^;]*=>)\s*$", before):
                self.makers[maker.id] = used

    def read_makers(self) -> None:
        """A function that writes the start of an address, `companyPath(ticker, "prices")`: each use of it says the rest."""
        users = defaultdict(set)
        for edge in self.project.edges:
            if edge.dst in self.makers:
                users[edge.dst] |= {e.file for e in edge.evidence}
        for key, start in self.makers.items():
            name, own = self.project.symbols[key].name, self.project.texts[key.split("::")[0]]
            wants = re.search(rf"\b{re.escape(name)}\s*(?:=\s*(?:async\s*)?)?\(([^)]*,[^)]*)\)", own)  # there is room for the rest of the address
            for path in users[key]:
                text = self.project.texts[path]
                names = {name} | {m[1] for m in re.finditer(rf"\b(?:const|let|var|function)\s+(\w+)\s*(?:=\s*(?:async\s*)?)?\(?\s*(\w+)\s*\)?\s*(?:=>|\{{)[^;]{{0,200}}?\b{re.escape(name)}\([^()]*\b\2\s*\)", text)}
                for m in re.finditer(rf"(?<![\w.$])({'|'.join(map(re.escape, names))})\(([^()\n]*)\)", text):
                    line, rest = text.count("\n", 0, m.start()) + 1, re.search(r"""["'`]([\w/?=&.-]+)["'`]\s*$""", m[2])
                    if rest or wants and m[1] == name and "," not in m[2] and self.holder(path, line) != key:
                        used = start.rstrip("/") + "/" + rest[1].lstrip("/") if rest else start
                        for r in self.answering(path, used)[:1]:
                            self.link(path, line, r.id, f"It answers the address `{used.replace(_ANY, '…')}`, which `{name}` helps to write")

    # --- what a function gets from its visitor -------------------------------------------------

    def tell(self) -> None:
        texts, routes = self.project.texts, defaultdict(list)
        for r in self.routes:
            routes[r.id].append(r)
            words = self.project.says.get(file := r.id.split("::")[0], {}).get(r.line, "")
            if (m := re.search(r"(?:visits|requests) to `([^`]*)`", words)) and m[1] != r.address and r.address.endswith(m[1]):  # the start of the address was set somewhere else
                self.project.says[file][r.line] = words.replace(f"`{m[1]}`", f"`{r.address}`", 1) + f" The start, `{r.address.removesuffix(m[1])}`, was set for the whole group of pages."
        self.project.routes = {key: list(dict.fromkeys(r.address for r in found)) for key, found in routes.items()}
        for key, behavior in self.project.behavior.items():
            symbol = self.project.symbols.get(key)
            if not symbol or not symbol.file.endswith(".py"):
                continue
            first: list[tuple[int, str, int]] = []
            if found := routes.get(key):
                verbs = dict.fromkeys(v for r in found for v in r.verbs)
                address, others = joined([f"`{a}`" for a in self.project.routes[key]], "or"), joined([v for v in verbs if v != "GET"], "or")
                visit = f"a visit to {address}" + (f", or a form sent to it ({others})" if others else "") if "GET" in verbs else f"something sent to {address} ({others})"
                first.append((TAKES, visit + ", from someone who is logged in" * (key in self.guarded) + ".", found[0].line))
                kinds = {n: _KINDS.get(k.rstrip(":").split("(")[0], "text") for r in found for k, n in re.findall(r"<(\w+(?:\([^)]*\))?:)?(\w+)>", r.address)}
                for fact in [f for f in behavior.facts if f[0] == TAKES]:
                    names = re.findall(r"`(\w+)`", fact[1]) if re.fullmatch(r"`\w+`(?:(?:, | and )`\w+`)*\.|`\w+`: [^.]{,24}\.", fact[1]) else []
                    if inside := [n for n in names if n in kinds]:
                        behavior.facts.remove(fact)
                        first += [(TAKES, f"`{n}`: {kinds[n]}, taken from the address.", fact[2]) for n in inside]
                        if rest := [f"`{n}`" for n in names if n not in kinds]:
                            first.append((TAKES, f"{joined(rest, 'and')}.", fact[2]))
            home, code = self.home(symbol.file), self.source(key) if self.models else ""
            for m in _LOOKS.finditer(code):
                if (home, name := m[1] or m[2]) in self.models and (words := f"Looks up `{name}` in the database.") not in [f[1] for f in behavior.facts]:
                    behavior.facts.append((TOUCH, words, symbol.line + code.count("\n", 0, m.start())))
            asked: dict[str, dict[str, int]] = defaultdict(dict)
            body = "\n".join(texts[symbol.file].split("\n")[symbol.line - 1:symbol.end_line]) if "request." in texts[symbol.file] else ""
            for m in _ASKS.finditer(body):
                asked[m[1]].setdefault(f"`{m[2]}`", symbol.line + body.count("\n", 0, m.start()))
            first += [(TAKES, f"{joined(list(names), 'and')} from {_FROM[place]}.", min(names.values())) for place, names in asked.items()]
            behavior.facts[:] = first + [f for f in behavior.facts if f[1] != "Adds to `db.session`."]  # the database is what matters there

    # --- the database -------------------------------------------------------------------------

    def read_tables(self) -> None:
        tables: dict[tuple[str, str], list[str]] = defaultdict(list)
        points: list[tuple[str, int, str, str]] = []
        for path, text in self.project.texts.items():
            written = path.endswith(".py") and not self.is_test(path)
            for m in _TABLE.finditer(text) if path.endswith(".sql") or written else ():
                if written and (re.search(rf"\bALTER\s+TABLE\s+{m[1]}\s+RENAME\s+TO\b", text, re.I) or text[text.rfind("\n", 0, m.start()) + 1:].lstrip()[:1] == "#"):
                    continue  # only a step on the way to another table, or a comment
                depth, end = 1, m.end()
                while depth and end < len(text):
                    depth += {"(": 1, ")": -1}.get(text[end], 0)
                    end += 1
                line, key = text.count("\n", 0, m.start()) + 1, f"{path}::{m[1]}"
                if key in self.project.symbols:
                    if not written or self.project.symbols[key].kind is SymbolKind.TABLE:
                        continue
                    key += " table"  # a function has the same name
                keeps = []
                for entry in split(re.sub(r"--[^\n]*|[\"']\s*\n\s*[\"']", "", text[m.end():end - 1]), ","):
                    word = re.match(r"""["`\[]?(\w+)""", entry)
                    if word and word[1].upper() not in ("PRIMARY", "FOREIGN", "UNIQUE", "CONSTRAINT", "CHECK", "KEY", "INDEX"):
                        keeps.append(word[1])
                    if other := re.search(r"""\bREFERENCES\s+["`\[]?(\w+)""", entry, re.I):
                        column = re.search(r"""FOREIGN\s+KEY\s*\(\s*["`\[]?(\w+)""", entry, re.I)
                        points.append((key, line + text[m.start():end].count("\n", 0, text[m.start():end].find(other[0])), column[1] if column else word[1] if word else "", other[1]))
                self.project.symbols[key] = Symbol(key, SymbolKind.TABLE, m[1], m[1], path, line, line, text.count("\n", 0, end) + 1, path,
                                                   comment_above(text.split("\n"), line, ("--",)), keeps)
                tables[self.home(path), m[1].lower()].append(key)

        def closest(path: str, name: str) -> str:
            found = tables.get((self.home(path), name.lower()), [])
            return min(found, key=lambda k: (self.is_test(k), -len(commonpath([path, k]))), default="")

        for key, line, column, name in points:
            if target := closest(key.split("::")[0], name):
                if key != target:
                    self.project.edges.append(Edge(key, target, EdgeKind.REFERENCES, [Evidence(key.split("::")[0], line, line, "", Confidence.CONFIRMED, f"`{column}` points to a row of this table")]))
        for key, behavior in self.project.behavior.items() if tables else ():
            for label, words, line in behavior.facts:
                if label == TOUCH and (m := re.search(r"`(\w+)` table (?:in|from) the database", words)) and (target := closest(key.split("::")[0], m[1])):
                    self.project.edges.append(Edge(key, target, EdgeKind.REFERENCES, [Evidence(key.split("::")[0], line, line, "", Confidence.INFERRED, "The SQL names this table")]))


def join(project, is_test, is_side, holder) -> None:
    app = App(project, is_test, is_side, holder)
    app.read_routes()
    app.read_models()
    stories = read(app)
    app.read_links()
    app.read_makers()
    app.tell()
    app.read_tables()
    project.stories = stories.tell()
