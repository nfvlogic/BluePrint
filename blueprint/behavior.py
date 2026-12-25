"""Reads how a function behaves: what it takes, gives back, refuses, changes and touches.

Python is read from its syntax tree and other languages by pattern. The authors' own notes about a value come before
anything worked out from the code. Whatever can't be read for certain is left out, so silence never means "nothing".
"""

from __future__ import annotations

import ast
import re
from bisect import bisect_right
from dataclasses import dataclass, field

from .collector import FunctionNode, Scope, dotted
from .generic import _NEVER, JS, TYPED, WORDED, Source
from .known import ANSWERS, TOUCHES, USUALLY
from .model import Symbol, SymbolKind
from .phrases import condition, joined, kind, quoted, split, together, value, when, whole, without_nothing
from .words import sentences, tidy

TAKES, GIVES, STOPS, CHANGES, TOUCH = range(5)
Fact = tuple[int, str, int]  # which of the five, in words, and the line that shows it

_GROWS = set("append appendleft add extend insert push unshift setdefault".split())
_SHRINKS = set("pop popleft popitem remove discard clear splice shift".split())
_SQL = re.compile(r"""\s*(?:(SELECT)\b.*?\bFROM|(INSERT)(?:\s+OR\s+\w+)?\s+INTO|(UPDATE)|(DELETE)\s+FROM|(CREATE)\s+TABLE(?:\s+IF\s+NOT\s+EXISTS)?|(DROP)\s+TABLE(?:\s+IF\s+EXISTS)?)\s+["`\[]?(\w+)""", re.S)
_SQL_SAYS = ("Reads the `{}` table in the database.", "Adds to the `{}` table in the database.", "Changes the `{}` table in the database.",
             "Deletes from the `{}` table in the database.", "Creates the `{}` table in the database.", "Removes the `{}` table from the database.")


@dataclass(slots=True)
class Way:
    """One way out of a function: what comes out, and when."""

    line: int
    what: str
    when: str | None  # "" for always, None when the code is too tangled to say


@dataclass(slots=True)
class Behavior:
    facts: list[Fact] = field(default_factory=list)
    ways: list[Way] = field(default_factory=list)
    takes: list[str] = field(default_factory=list)  # the bare names of what it is given
    unfinished: bool = False  # it only says that another class must fill it in
    empty: bool = False
    runs: list[str] = field(default_factory=list)  # the names of everything it calls, in order

    def story(self) -> str:
        """The ways out as sentences: "If `x` is nothing, gives back `1`. Otherwise gives back `2`."."""
        if self.unfinished:
            return "Left open on purpose: a class that builds on this one fills it in."
        if self.empty:
            return "Does nothing: there is no code in it."
        if not 0 < len(self.ways) < 4 or any(w.when is None or not w.what for w in self.ways) or all(w.what == "nothing" for w in self.ways):
            return ""
        said = []
        for i, way in enumerate(self.ways):
            lead = f"If {way.when}, gives" if way.when else "Otherwise gives" if i and i == len(self.ways) - 1 else "Gives"
            said.append(f"{lead} back {way.what}.")
        return " ".join(said)


# --- what the authors say about each value ------------------------------------------------------

_PARAM = re.compile(r"^[ \t]*(?::param(?:eter)?(?: [^:\n]*?)? \*{0,2}(?P<a>\w+):|[@\\]param(?:\[\w+\])?\s*(?:\{(?P<type>[^}]*)\}+)?\s*(?:[\w|\\]+\s+(?=\$))?[\[$.]*(?P<b>\w+)(?:=[^\]\s]*)?\]?(?:\s*[-–:])?)[ \t]*(?P<text>.*(?:\n(?!\s*[:@\\]\w|\s*$|\s*\.\. ).*)*)", re.M)
_RETURN = re.compile(r"^[ \t]*(?::returns?:|[@\\]returns?\b\s*(?:\{(?P<type>[^}]*)\}+)?(?:\s*[-–:])?)[ \t]*(?P<text>.*(?:\n(?!\s*[:@\\]\w|\s*$|\s*\.\. ).*)*)", re.M)
_RAISE = re.compile(r"^[ \t]*(?::raises? :?(?:\w+:`)?[~.]?(?P<a>[\w.]+)`?:|[@\\]throws?\s+\{?(?P<b>[\w.]+)\}?)[ \t]*(?P<text>.*(?:\n(?!\s*[:@\\]\w|\s*$|\s*\.\. ).*)*)", re.M)


@dataclass(slots=True)
class Notes:
    params: dict[str, tuple[str, str]] = field(default_factory=dict)  # name -> (type, words)
    returns: tuple[str, str] = ("", "")
    raises: dict[str, str] = field(default_factory=dict)


def _said(text: str) -> str:
    """The first sentence of a note about one value."""
    text = tidy(text.replace("\n", " "))
    if not re.search(r"[a-zA-Z]{2}", text) or re.fullmatch(r"\W*(?:public|private|api|optional)\W*", text, re.I):
        return ""
    first = re.sub(r"(?:,? (?:e\.g|i\.e|such as|for example)\.?|[:,;])$", "", sentences(text)[0].strip(" -–:"))
    if len(first) > 200:
        first = first[:200].rsplit(" ", 1)[0] + "…"
    if first[:1].islower() and not re.match(r"\w*[A-Z_.(]", first.split()[0]):
        first = first[0].upper() + first[1:]
    return first if first[-1:] in ".!?…" else first + "."


def notes(doc: str) -> Notes:
    """Read `:param x:`, `@param {type} x`, and the Args / Parameters sections of Google and NumPy."""
    found = Notes()
    for m in _PARAM.finditer(doc):
        found.params.setdefault(m["a"] or m["b"], (m["type"] or "", _said(m["text"])))
    if m := _RETURN.search(doc):
        found.returns = (m["type"] or "", _said(m["text"]))
    for m in _RAISE.finditer(doc):
        found.raises.setdefault((m["a"] or m["b"]).split(".")[-1], _said(m["text"]))
    for m in re.finditer(r"^([ \t]*)(Args|Arguments|Parameters|Returns|Raises):?[ \t]*\n(?:[ \t]*-{3,}[ \t]*\n)?((?:(?:\1[ \t]+\S.*|\1\w[^\n:]* : .*|[ \t]*)(?:\n|$))+)", doc, re.M):
        body, title = m[3], m[2]
        depth = min((len(line) - len(line.lstrip()) for line in body.split("\n") if line.strip()), default=0)
        for entry in re.split(rf"\n(?=[ \t]{{{depth}}}\S)", body) if depth else re.split(r"\n(?=\S)", body):
            if title == "Returns":
                text = re.sub(r"^\s*[\w\[\], .|]{1,40}:\s+", "", entry)
                found.returns = found.returns if any(found.returns) else ("", _said(text))
                break
            head = re.match(r"\s*\*{0,2}([\w.]+)\s*(?:\([^)]*\))?\s*:\s*(.*)", entry, re.S)
            if head and title == "Raises":
                found.raises.setdefault(head[1].split(".")[-1], _said(head[2]))
            elif head:
                numpy = re.match(r"[^\n]*\n(\s+.+)", head[2], re.S) if " : " in entry.split("\n")[0] else None
                found.params.setdefault(head[1], ("", _said(numpy[1] if numpy else head[2])))
    return found


def _takes(name: str, type_words: str, default: str, said: str) -> str:
    """One thing a function is given: what it is, whether it can be left out, and what the authors say about it."""
    optional = "can be left out" if default in ("None", "null", "nil", "undefined", "?") else f"{quoted(default)} if left out" if quoted(default) else "can be left out" if default else ""
    start = ", ".join(filter(None, [type_words, optional]))
    return f"`{name}`" + (f": {start}." if start else ":" if said else "") + (f" {said}" if said else "")


def _bundle(entries: list[tuple[str, str, int]]) -> list[Fact]:
    """Names that nothing more is known about share one line."""
    bare = [e for e in entries if e[1] == f"`{e[0]}`"]
    facts = [(TAKES, joined([f"`{n}`" for n, _, _ in bare], "and") + ".", bare[0][2])] if bare else []
    return facts + [(TAKES, text, line) for name, text, line in entries if text != f"`{name}`"]


def _refusals(found: list[tuple[int, str, str | None, str]], said: dict[str, str]) -> list[Fact]:
    """(line, error, when, message) as facts. Two places that say the same become one."""
    facts: dict[str, Fact] = {}
    notes_ = {name: said.pop(name, "") for name in {f[1] for f in found}}  # the code itself says when, which is more exact
    for line, name, when, message in found:
        why = "" if when else notes_[name]
        text = f"`{name}`" + (f" if {when}" if when else " in some cases" if when is None else "")
        text += f": “{message}”" if message else f": {why[0].lower() + why[1:]}" if why else "."
        facts.setdefault(text, (STOPS, text, line))
    return list(facts.values())


def _effects(calls: str, line_of) -> list[Fact]:
    return [(TOUCH, words, line_of(m.start())) for pattern, words in TOUCHES if (m := pattern.search(calls))]


def _tables(texts: list[tuple[str, int]]) -> list[Fact]:
    facts: dict[str, Fact] = {}
    for text, line in texts:
        if m := _SQL.match(text):
            which = next(i for i, word in enumerate(m.groups()[:6]) if word)
            tables = [m[7]] + (re.findall(r"\bJOIN\s+[\"`\[]?(\w+)", text) if not which else [])
            for table in tables:
                words = _SQL_SAYS[which].format(table)
                facts.setdefault(words, (TOUCH, words, line))
    return list(facts.values())


def _message(text: str) -> str:
    text = " ".join(text.split()).replace("`", "'")
    first = sentences(text)[0] if text else ""
    return "" if not re.search(r"[a-zA-Z]{3}", first) else first if len(first) <= 120 else first[:120].rsplit(" ", 1)[0] + "…"


# --- Python -----------------------------------------------------------------------------------


class PythonReader:
    """Follows one function from top to bottom, keeping track of the conditions that lead to each way out."""

    def __init__(self, node: FunctionNode, lines: list[str], symbol: Symbol, scope: Scope, class_doc: str = ""):
        self.node, self.lines, self.symbol, self.scope = node, lines, symbol, scope
        self.found = Behavior()
        self.refusals: list[tuple[int, str, str | None, str]] = []
        self.yields: list[ast.expr | None] = []
        self.caught: set[str] = set()
        said = notes(symbol.doc)
        if node.name == "__init__" and not said.params:
            said = notes(class_doc)
        own = list(self._own(node))
        a = node.args
        every = [*a.posonlyargs, *a.args, *a.kwonlyargs]
        first = every[0].arg if every and symbol.kind is SymbolKind.METHOD and "@staticmethod" not in symbol.tags else ""
        self.me = first
        names = {p.arg for p in [*every, a.vararg, a.kwarg] if p}
        stored = {n.id for n in own if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del))}
        shared = {n for g in own if isinstance(g, (ast.Global, ast.Nonlocal)) for n in g.names}
        self.same = frozenset(names - stored - {first})
        self.mine = (stored - shared) - names | {p.arg for p in (a.vararg, a.kwarg) if p}  # names that only mean something inside this function
        self.made = {n.name: f"a new {'class' if isinstance(n, ast.ClassDef) else 'function'}, `{n.name}`" for n in own if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
        assigned: dict[str, list[ast.expr | None]] = {}
        for n in own:
            if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name) or isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name):
                assigned.setdefault((n.targets[0] if isinstance(n, ast.Assign) else n.target).id, []).append(n.value)
        times = [n.id for n in own if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)]
        self.once = {name: v[0] for name, v in assigned.items() if len(v) == 1 and v[0] and times.count(name) == 1 and name in self.mine}
        self._inputs(every, first, said)
        ended = self._flow(node.body, ())
        self._results(ended, said)
        self.found.facts += _refusals(self.refusals, said.raises)
        self.found.facts += [(STOPS, f"`{name}`: {why[0].lower() + why[1:]}", symbol.line) for name, why in said.raises.items() if why]
        self._changes(own, shared)
        calls = sorted(((n, dotted(n.func)) for n in own if isinstance(n, ast.Call)), key=lambda c: (c[0].lineno, c[0].col_offset))
        self.found.runs = list(dict.fromkeys(name for _, name in calls if name))
        written = {id(n.value) for n in own if isinstance(n, ast.Subscript) and isinstance(n.ctx, ast.Store)}
        calls += [(n, dotted(n)) for n in own if isinstance(n, ast.Attribute) and n.attr == "environ" and id(n) not in written]
        for node_, name in calls:
            text = name + "(" + (")" if isinstance(node_, ast.Call) and not node_.args else "") if isinstance(node_, ast.Call) else name
            if not name and isinstance(node_, ast.Call) and isinstance(node_.func, ast.Attribute):
                text = f".{node_.func.attr}("
            for fact in _effects(text, lambda _, n=node_: n.lineno):
                if fact[1] not in {f[1] for f in self.found.facts}:
                    self.found.facts.append(fact)
        texts = [(n.value, n.lineno) for n in own if isinstance(n, ast.Constant) and isinstance(n.value, str) and n.value[:200].lstrip()[:6].isupper()]
        self.found.facts += _tables(texts)

    @staticmethod
    def _own(node: ast.AST):
        """Everything in the function, without the functions and classes defined inside it."""
        waiting = list(node.body)
        while waiting:
            child = waiting.pop()
            yield child
            if not isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
                waiting.extend(ast.iter_child_nodes(child))

    def _source(self, node: ast.AST) -> str:
        first, last = node.lineno, node.end_lineno
        if first == last:
            return self.lines[first - 1].encode()[node.col_offset:node.end_col_offset].decode("utf-8", "replace")
        parts = [self.lines[first - 1].encode()[node.col_offset:].decode("utf-8", "replace"), *self.lines[first:last - 1],
                 self.lines[last - 1].encode()[:node.end_col_offset].decode("utf-8", "replace")]
        return " ".join(re.sub(r"\s#\s.*$", "", p).strip() for p in parts)

    def _inputs(self, every: list[ast.arg], first: str, said: Notes) -> None:
        a = self.node.args
        positional = [*a.posonlyargs, *a.args]
        defaults = dict(zip([p.arg for p in positional[len(positional) - len(a.defaults):]], a.defaults))
        defaults |= {p.arg: d for p, d in zip(a.kwonlyargs, a.kw_defaults) if d}
        entries = []
        for p in every:
            if p.arg in (first, "self"):
                continue
            self.found.takes.append(p.arg)
            noted, words = said.params.get(p.arg, ("", ""))
            default = self._source(defaults[p.arg]) if p.arg in defaults else ""
            type_text = self._source(p.annotation).strip("\"'") if p.annotation else noted
            type_words = kind(without_nothing(type_text) if default == "None" else type_text)
            entries.append((p.arg, _takes(p.arg, type_words, default, words), p.lineno))
        for p, words in ((a.vararg, "any number of values"), (a.kwarg, "any values given by name")):
            if p:
                noted = said.params.get(p.arg, ("", ""))[1]
                many = kind(self._source(p.annotation), True) if p.annotation else ""
                if words.startswith("any number") and many and many != "nothing":
                    words = f"any number of {many}".removesuffix(" of any kind")
                self.found.takes.append(p.arg)
                entries.append((p.arg, _takes(p.arg, words, "", noted), p.lineno))
        self.found.facts += _bundle(entries)

    def _flow(self, body: list[ast.stmt], given: tuple[str, ...]) -> bool:
        """Walk the statements in order. The answer says whether the end of the block can never be reached."""
        for s in body:
            if isinstance(s, ast.Return):
                self._way(s.lineno, s.value, given)
                return True
            if isinstance(s, ast.Raise):
                self._refuse(s, given)
                return True
            if isinstance(s, (ast.Continue, ast.Break)):
                return True
            if isinstance(s, ast.Expr) and isinstance(s.value, (ast.Yield, ast.YieldFrom)):
                self.yields.append(s.value.value)
            if isinstance(s, ast.If):
                test = self._source(s.test)
                ended = self._flow(s.body, (*given, condition(test)))
                # After a block that always leaves, "else" adds nothing: whoever gets here didn't meet the condition.
                other = self._flow(s.orelse, given if ended else (*given, condition(test, no=True))) if s.orelse else False
                if ended and other:
                    return True
            elif isinstance(s, (ast.For, ast.AsyncFor, ast.While)):
                self._flow(s.body, given)
                self._flow(s.orelse, given)
                forever = isinstance(s, ast.While) and isinstance(s.test, ast.Constant) and s.test.value
                if forever and not any(isinstance(n, ast.Break) for n in ast.walk(s)):
                    return True
            elif isinstance(s, (ast.With, ast.AsyncWith)):
                if self._flow(s.body, given):
                    return True
            elif isinstance(s, (ast.Try, ast.TryStar)):
                ended = self._flow(s.body, given)
                ended = self._flow(s.orelse, given) or ended
                for h in s.handlers:
                    names = [dotted(t).split(".")[-1] for t in (h.type.elts if isinstance(h.type, ast.Tuple) else [h.type])] if h.type else []
                    self.caught |= {h.name} if h.name else set()
                    what = joined([f"`{n}`" for n in names if n not in ("Exception", "BaseException")]) if all(names) else ""
                    ended = self._flow(h.body, (*given, f"{what} happens" if what else "something goes wrong")) and ended
                if self._flow(s.finalbody, given) or ended:
                    return True
            elif isinstance(s, ast.Match):
                subject, ends, rest = quoted(self._source(s.subject)), [], False
                for case in s.cases:
                    rest = isinstance(case.pattern, ast.MatchAs) and not case.pattern.pattern and not case.guard
                    pattern = "" if case.guard else quoted(self._source(case.pattern))
                    ends.append(self._flow(case.body, given if rest and all(ends) else (*given, f"{subject} matches {pattern}" if subject and pattern and not rest else "")))
                if rest and all(ends):
                    return True
        return False

    def _way(self, line: int, what: ast.expr | None, given: tuple[str, ...]) -> None:
        if isinstance(what, ast.IfExp) and len(given) < 2:
            self._way(line, what.body, (*given, condition(self._source(what.test))))
            self._way(line, what.orelse, given)
            return
        built = self.once.get(what.id) if isinstance(what, ast.Name) else None  # `rv = X()`, then `return rv` further down
        what = built or what
        text = self._source(what) if what else "None"
        words = self.made.get(text) or value(text, self.same)
        if built and (maker := dotted(built.func).split(".")[-1] if isinstance(built, ast.Call) else ""):
            words = f"a new `{maker}`" if maker[0].isupper() else {"dict": "named values it collects", "list": "a list it collects", "set": "a set it collects"}.get(maker, words)
        elif isinstance(what, ast.Call) and not quoted(text) and dotted(what.func).split(".")[-1][:1].isupper():
            words = f"a new `{dotted(what.func).split('.')[-1]}`"
        elif built and isinstance(built, (ast.Dict, ast.List, ast.Set, ast.Constant)):
            words = {ast.Dict: "named values it collects", ast.List: "a list it collects"}.get(type(built), "")
        if isinstance(what, ast.Name) and text in self.mine - self.same and text not in self.made:
            words = ""  # the name of a step inside the function says nothing outside it
        if text == self.me and self.me in ("cls", "mcs"):
            words = "the class itself"
        self.found.ways.append(Way(line, words, when(list(given))))

    def _refuse(self, s: ast.Raise, given: tuple[str, ...]) -> None:
        made = s.exc.func if isinstance(s.exc, ast.Call) else s.exc
        name = dotted(made).split(".")[-1] if made else ""
        if not name or name in self.caught or not name[0].isupper():
            return  # passes on an error that was made somewhere else
        message = ""
        if isinstance(s.exc, ast.Call) and s.exc.args:
            message = self._text(s.exc.args[0])
        why = when(list(given))
        if why == "" and (self.found.ways or self.refusals):
            why = "none of the cases above fits"
        if name == "NotImplementedError" and not given and len([b for b in self.node.body if not (isinstance(b, ast.Expr) and isinstance(b.value, ast.Constant))]) == 1:
            self.found.unfinished = True
            return
        self.refusals.append((s.lineno, name, why, _message(message)))

    def _text(self, node: ast.expr) -> str:
        """The words of a message, with the values it fills in left as `{name}`."""
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return node.value
        if isinstance(node, ast.JoinedStr):
            return "".join(str(v.value) if isinstance(v, ast.Constant) else "{" + self._source(v.value) + "}" for v in node.values)
        if isinstance(node, ast.BinOp):
            return self._text(node.left) + (self._text(node.right) if isinstance(node.op, ast.Add) else "")
        if isinstance(node, ast.Call) and node.args and (dotted(node.func) in ("_", "gettext", "ngettext") or isinstance(node.func, ast.Attribute) and node.func.attr == "format"):
            return self._text(node.func.value if isinstance(node.func, ast.Attribute) else node.args[0])
        return ""

    def _results(self, ended: bool, said: Notes) -> None:
        node, found = self.node, self.found
        declared = kind(self._source(node.returns)) if node.returns else kind(said.returns[0]) if said.returns[0] else ""
        words = said.returns[1]
        giving = any(w.what != "nothing" for w in found.ways)
        if self.yields or any(isinstance(n, (ast.Yield, ast.YieldFrom)) for n in self._own(node)):
            found.ways = []
            each = value(self._source(self.yields[0]), self.same) if len(self.yields) == 1 and self.yields[0] else ""
            fixture = any(t.endswith(("fixture", "contextmanager")) for t in self.symbol.tags)
            text = f"{each or 'a value'}, and cleans up afterwards" if fixture else f"values, one at a time{f': {each}' if each else ''}"
            found.facts.append((GIVES, f"{text}.{f' {words}' if words else ''}", node.returns.lineno if node.returns else node.lineno))
            return
        if found.unfinished:
            return
        if not giving:
            found.ways = []
            if not node.returns or declared == "nothing":
                stub = all(isinstance(b, (ast.Pass, ast.Expr)) and not (isinstance(b, ast.Expr) and isinstance(b.value, ast.Call)) for b in node.body)
                found.empty = stub and not self.symbol.doc
                if not stub and not ended:
                    found.facts.append((GIVES, "nothing.", node.lineno))
                return
        elif not ended and not (node.returns and "nothing" not in declared):
            found.ways.append(Way(node.end_lineno or node.lineno, "nothing", ""))
        if declared or words:
            found.facts.append((GIVES, f"{declared}." * bool(declared) + (" " if declared and words else "") + words, node.returns.lineno if node.returns else node.lineno))

    def _changes(self, own: list[ast.AST], shared: set[str]) -> None:
        sets: dict[str, int] = {}
        moves: dict[tuple[str, str], int] = {}

        def outside(node: ast.expr) -> str:
            """The text of a place that still exists when the function is done, such as `self.items`."""
            root = node
            while isinstance(root, (ast.Attribute, ast.Subscript)):
                root = root.value
            return quoted(self._source(node)) if isinstance(root, ast.Name) and root.id not in self.mine else ""

        for n in sorted((n for n in own if hasattr(n, "lineno")), key=lambda n: (n.lineno, n.col_offset)):
            if isinstance(n, (ast.Attribute, ast.Subscript)) and isinstance(n.ctx, ast.Store) and (place := outside(n)):
                sets.setdefault(place, n.lineno)
            elif isinstance(n, (ast.Attribute, ast.Subscript)) and isinstance(n.ctx, ast.Del) and (place := outside(n)):
                moves.setdefault(("Removes", place), n.lineno)
            elif isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store) and n.id in shared:
                sets.setdefault(f"`{n.id}`", n.lineno)
            elif isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in _GROWS | _SHRINKS:
                place = outside(n.func.value)
                if place and place != f"`{self.me}`" and not self._is_module(n.func.value):
                    moves.setdefault(("Empties" if n.func.attr == "clear" else "Adds to" if n.func.attr in _GROWS else "Takes from", place), n.lineno)
        self.found.facts += _moved(sets, moves)


    def _is_module(self, node: ast.expr) -> bool:
        """`os.remove(…)` calls a function of `os`, it doesn't take anything out of it."""
        name, scope = dotted(node).split(".")[0], self.scope
        while scope:
            if name in scope.bindings:
                return any(b.kind == "import" or b.kind == "from" and not b.module or b.kind in ("class", "def") for b in scope.bindings[name])
            scope = scope.parent
        return not self.me or name != self.me


def _moved(sets: dict[str, int], moves: dict[tuple[str, str], int]) -> list[Fact]:
    facts = []
    if sets:
        names = list(sets)
        facts.append((CHANGES, f"Sets {joined(names[:6], 'and') if len(names) < 7 else ', '.join(names[:6]) + f' and {len(names) - 6} more'}.", min(sets.values())))
    for verb in dict.fromkeys(v for v, _ in moves):
        places = [p for v, p in moves if v == verb]
        facts.append((CHANGES, f"{verb} {joined(places[:5], 'and')}.", min(line for (v, _), line in moves.items() if v == verb)))
    return facts


# --- other languages --------------------------------------------------------------------------

_NESTED = re.compile(r"(?:=>|\bfunction\b[^{}()]*\([^{}]*?\)|\bfunc\s*\([^{}]*?\)[^{}\n]*?)\s*\{")
_MOVES = re.compile(rf"(?<![\w$.])((?:\w+)(?:\.\w+)*)\.({'|'.join(sorted(_GROWS | _SHRINKS))})\(")
_SETS = re.compile(r"(?<![\w$.\])])([A-Za-z_$][\w$]*(?:(?:\.|->)[\w$]+|\[[^\]\n]+\])+)[ \t]*(?:(?:[-+*/|&?]|\|\||\?\?|&&)?=(?![=>])|\+\+|--)")


_PLAIN = {"true", "false", "null", "nil", "undefined", "this", "self"}


class PatternReader:
    """Reads one function of a language other than Python. Whatever doesn't look familiar is left out."""

    def __init__(self, source: Source, symbol: Symbol):
        self.source, self.symbol, self.path = source, symbol, source.path
        self.code, self.text, self.pairs = source.code, source.text, source.pairs
        self.strict = not self.path.endswith((*JS, ".rb", ".php", ".lua", ".ex", ".exs"))
        self.found = Behavior()
        self.said = notes(symbol.doc)
        starts = source.starts
        self.begin = starts[symbol.line - 1]
        self.stop = starts[symbol.end_line] - 1 if symbol.end_line < len(starts) else len(self.code)
        shape = self._shape()
        if not shape:
            return
        opened, body, end, arrow = shape
        self.body, self.end, self.arrow = body, end, arrow
        self.nested = [] if arrow else [(m.end(), self.pairs.get(m.end() - 1, end)) for m in _NESTED.finditer(self.code, body + 1, end)]
        self.blocks = sorted((a, b) for a, b in self.pairs.items() if body <= a and b <= end and self.code[a] == "{")
        self.names = self._inputs(opened) if opened >= 0 and symbol.kind is not SymbolKind.ROUTE else set()
        self._refusals()
        self._results(opened)
        self._changes()
        if self.path.endswith(JS):
            self._hands_over()
        ran = re.compile(r"(?<![\w$.])([A-Za-z_$][\w$]*(?:\.[\w$]+)*)\s*\(").finditer(self.code, body + 1, end)
        self.found.runs = list(dict.fromkeys(m[1] for m in ran if m[1] not in _NEVER | _PLAIN | {"func", "make", "require"}))
        self.found.empty = not self.arrow and not symbol.doc and not self.code[body + 1:end].strip() and not self.path.endswith(WORDED)
        self._answers()
        calls = self.code[body:end]
        if self.path.endswith(JS):
            calls = re.sub(r"(?<![\w.$])open(?=\()", "    ", calls)  # in a browser this is a window, or a function of their own
        self.found.facts += _effects(calls, lambda at: self._line(body + at))
        if re.search(r"\b(?:SELECT|INSERT|UPDATE|DELETE|CREATE|DROP)\s", self.text[body:end]):  # quoted text is blank in `code`, but its quotes still show
            texts = re.compile(r"([\"'`])[^\"'`]*\1").finditer(self.code, body, end)
            self.found.facts += _tables([(self.text[m.start() + 1:m.end() - 1], self._line(m.start())) for m in texts])

    def _hands_over(self) -> None:
        """JavaScript often gives its result to a function it was given, instead of giving it back."""
        given = "|".join(re.escape(n) for n in self.names)
        calls: dict[str, int] = {}
        for m in re.compile(rf"(?<![\w$.])(?:{given})\(").finditer(self.code, self.body, self.end) if given else ():
            text = quoted(self.text[m.start():self.pairs.get(m.end() - 1, m.end()) + 1])
            if text and not re.search(r"\(\s*new\s", text):
                calls.setdefault(text, self._line(m.start()))
        if calls:
            self.found.facts = [f for f in self.found.facts if f[1] != "nothing."]
            self.found.facts += [(GIVES, f"runs {text}, " + ("which passes the work on to the next step." if text == "`next()`" else "a function it was given."), line) for text, line in list(calls.items())[:3]]

    def _answers(self) -> None:
        """What a web page or service sends back to the visitor."""
        for pattern, named, plain in ANSWERS:
            for m in list(pattern.finditer(self.code, self.body, self.end))[:3]:
                inside = self.text[m.end():self.pairs.get(m.end() - 1, m.end())]
                name = re.match(r"\s*(?:[\w.]+\s*,\s*)?([\"'`])([^\"'`{}]+)\1", inside)
                fact = (TOUCH, named.format(name[2]) if named and name else plain, self._line(m.start()))
                if fact[1] not in {f[1] for f in self.found.facts}:
                    self.found.facts.append(fact)

    def _line(self, at: int) -> int:
        return bisect_right(self.source.starts, at)

    def _shape(self) -> tuple[int, int, int, bool] | None:
        """(where the inputs open or -1, where the body starts, where it ends, is it a single expression)"""
        code, begin, stop = self.code, self.begin, self.stop
        if self.symbol.kind is SymbolKind.ROUTE:
            m = re.compile(r"(?:function\b[^({]*\([^)]*\)|=>)\s*(\{)").search(code, begin, stop)
            return (-1, m.start(1), self.pairs.get(m.start(1), stop), False) if m else None
        if self.path.endswith(".go"):
            head = re.compile(r"\s*func\s*(?:\([^)]*\)\s*)?[\w.]*(?:\[[^\]]*\])?\s*(\()").match(code, begin)
            opened = head.start(1) if head else -1
        else:
            single = re.compile(r"[^\n(]*?(?:=|:)\s*(?:async\s+)?([\w$]+)\s*(?==>)").match(code, begin)
            opened = single.start(1) if single else code.find("(", begin, stop)
            if self.path.endswith(".rb") and "\n" in code[begin:opened if opened >= 0 else stop]:
                opened = -1
        if self.path.endswith(WORDED):
            first = code.find("\n", begin)
            return (opened, first, code.rfind("\n", first, stop), False) if 0 <= first < stop else None
        if opened < 0:
            return None
        after = self.pairs.get(opened, opened) + 1 if code[opened] == "(" else re.compile(r"[\w$]+").match(code, opened).end()
        brace = code.find("{", after, stop + 1)
        arrow = re.compile(r"\s*(?::[^=\n{]+)?=>\s*").match(code, after)
        if arrow and code[arrow.end():arrow.end() + 1] != "{":
            return opened, arrow.end(), stop, True
        if self.path.endswith((".ts", ".tsx")) and brace >= 0 and re.search(r":\s*$", code[after:brace]):  # `f(): { a: string } {`
            brace = code.find("{", self.pairs.get(brace, brace) + 1, stop + 1)
        if brace < 0 or brace not in self.pairs:
            return None
        return opened, brace, self.pairs[brace], False

    # --- inputs ------------------------------------------------------------------------------

    def _inputs(self, opened: int) -> set[str]:
        close = self.pairs.get(opened, opened) if self.code[opened] == "(" else -1
        inside = self.text[opened + 1:close] if close > 0 else re.compile(r"[\w$]+").match(self.code, opened)[0]
        inside = re.sub(r"/\*.*?\*/|//[^\n]*", "", inside, flags=re.S)
        entries, names, line = [], set(), self._line(opened)
        pieces = [p for p in split(inside, ",", True) if p]
        if self.path.endswith(".go"):  # `a, b string` gives both the same type
            typed, last = [], ""
            for piece in reversed(pieces):
                name, _, its = piece.partition(" ")
                last = its or last
                typed.append((name, last if last else "", ""))
            read = [t if t[1] else ("", t[0], "") for t in reversed(typed)]
        else:
            read = [self._input(p) for p in pieces]
        for name, type_text, default in read:
            if name in ("self", "this", "_", "") or type_text in ("self",):
                if type_text.startswith("{"):  # `{ a, b }` picks named values out of one object
                    picked = [n for n in re.findall(r"(?:^|,)\s*([\w$]+)", type_text[1:-1])]
                    names |= set(picked)
                    if picked:
                        entries.append(("", f"an object with {joined([f'`{n}`' for n in picked[:8]], 'and')}{' and more' if len(picked) > 8 else ''}.", line))
                continue
            names.add(name)
            noted, words = self.said.params.get(name, ("", ""))
            type_words = kind(type_text or noted) if type_text or noted else ""
            if noted.endswith("="):
                default = default or "?"
            if not type_words and not words and name in USUALLY:
                type_words = f"usually {USUALLY[name]}"
            self.found.takes.append(name)
            entries.append((name, _takes(name, type_words, default, words), line))
        self.found.facts += _bundle(entries)
        return names

    def _input(self, piece: str) -> tuple[str, str, str]:
        """(name, type, default) of one input."""
        piece = re.sub(r"^(?:@[\w.]+(?:\([^)]*\))?\s+)+", "", piece)
        left, *rest = split(piece, r"(?<![=!<>])=(?![=>])")
        default = rest[0] if rest else ""
        if left.startswith(("{", "[")):
            return "", left.split("}")[0] + "}" if left[0] == "{" else "", default
        if self.path.endswith(TYPED):
            m = re.match(r"(.*?[\s*&>\]])(\w+)(\[\])?$", left, re.S)
            return (m[2], m[1] + (m[3] or ""), default) if m else ("", "", "")
        if self.path.endswith(".php"):
            m = re.match(r"(.*?)[&.]*\$(\w+)$", left, re.S)
            return (m[2], m[1].strip(), default) if m else ("", "", "")
        name, _, type_text = left.partition(":")
        words = re.findall(r"[\w$]+", name)
        if not words:
            return "", "", ""
        if "?" in name:
            default = default or "?"
        if name.strip().startswith("..."):
            type_text = "..." + (re.sub(r"\[\]$", "", type_text.strip()) or "any")
        elif self.path.endswith(".rb") and _ and type_text.strip():
            type_text, default = "", type_text
        return words[-1], type_text.strip() if self.path.endswith((*JS, ".rs", ".kt", ".swift", ".scala")) else "", default

    # --- when something happens --------------------------------------------------------------

    def _hidden(self, at: int) -> bool:
        return any(a <= at < b for a, b in self.nested)

    @property
    def _back(self) -> dict[int, int]:
        if not self.source.back:
            self.source.back.update({b: a for a, b in self.pairs.items()})
        return self.source.back

    def _leaves(self, opened: int) -> bool:
        """Does a block always end by leaving the function, so that nothing after it runs?"""
        inside, depth = [], 0
        for char in self.code[opened + 1:self.pairs.get(opened, opened)]:
            depth -= char in ")]}"
            if not depth:
                inside.append(char)
            depth += char in "([{"
        steps = [line for line in re.split(r"[;\n]", "".join(inside)) if line.strip()]
        return bool(steps and re.match(r"\s*(?:return|throw|panic)\b", steps[-1]))

    def _before(self, at: int) -> tuple[list[str], str | None] | None:
        """What must be true to get past the point `at`: the tests that failed first, in an if / else if / else, and the
        test right here ("" when there is none). None when it isn't clear."""
        code, end = self.code, at
        while end and code[end - 1].isspace():
            end -= 1
        test, start = "", end
        if self.path.endswith((".go", ".rs", ".swift")):
            line = code.rfind("\n", 0, at) + 1
            m = re.match(r"\s*(\}\s*else\s+)?if\s+(?:[^;{]*;\s*)?(.+?)\s*$", code[line:at])
            if m:
                test, start = self.text[line + m.start(2):line + m.end(2)], line + (m.end(1) or 0)
            elif not re.search(r"\belse\s*$", code[line:at]):
                return None if re.search(r"\b(?:if|match|select|guard)\b", code[line:at]) else ([], "")
        elif code[end - 1:end] == ")":
            opened = self._back.get(end - 1, -1)
            lead = re.search(r"(?:^|\W)(if|catch)\s*$", code[max(0, opened - 30):opened]) if opened >= 0 else None
            if not lead:
                return [], ""
            if lead[1] == "catch":
                return ["something goes wrong"], ""
            test, start = self.text[opened + 1:end - 1], max(0, opened - 30) + lead.start(1)
        earlier = re.search(r"\}\s*else\s*$", code[max(0, start - 200):start])
        if not earlier:
            return ([], test) if not re.search(r"\belse\s*$", code[max(0, start - 200):start]) else None
        opened = self._back.get(max(0, start - 200) + earlier.start(), -1)
        before = self._before(opened) if opened >= 0 else None
        if not before or not before[1]:
            return None
        failed = [] if self._leaves(opened) else [condition(before[1], self.strict, no=True)]
        return [*before[0], *failed], test

    def _needs(self, at: int) -> list[str] | None:
        found = self._before(at)
        return None if found is None else [*found[0], *([condition(found[1], self.strict)] if found[1] else [])]

    def _case(self, opened: int, at: int) -> list[str] | None:
        """Which cases of a `switch` lead to the point `at`."""
        head = re.search(r"\bswitch\b\s*(.*?)\s*$", self.code[max(0, opened - 200):opened])
        subject = self.text[max(0, opened - 200) + head.start(1):max(0, opened - 200) + head.end(1)].strip("() ")
        if ":=" in subject:
            return None
        go, before, names = self.path.endswith(".go"), opened + 1, []
        labels = [m for m in re.compile(r"^[ \t]*(?:case\s+(.+?)|(default))\s*:(?=\s|$)", re.M).finditer(self.code, opened, at)]
        if not labels:
            return None
        for i, m in enumerate(labels):  # labels right above each other share what follows them
            between = self.code[before:m.start()].strip()
            if i and between and not go and not re.search(r"(?:^|[;\n}])\s*(?:break|return\b[^;\n]*|throw\b[^;\n]*|continue)\s*;?$", between):
                return None  # the case above runs on into this one
            names = [m] if between or not i else [*names, m]
            before = m.end()
        if any(m[2] for m in names):
            leaving = all(re.search(r"(?:^|[;\n}])\s*(?:return|throw|panic)\b[^;\n]*;?$", self.code[a.end():b.start()].strip()) for a, b in zip(labels, labels[1:]) if self.code[a.end():b.start()].strip())
            return [] if leaving and len(names) == 1 else None
        words = [self.text[m.start(1):m.end(1)] for m in names]
        if go:
            words = [w for word in words for w in split(word, ",")]
        said = [(f"{quoted(subject)} is {quoted(w)}" if quoted(subject) and quoted(w) else "") if subject else condition(w, True) for w in words]
        return [together(said, "or")] if all(said) else None

    def _when(self, at: int) -> str | None:
        """The conditions that lead to a line, from the outside in."""
        if self.path.endswith(WORDED):
            start, stop = self.code.rfind("\n", 0, at) + 1, self.code.find("\n", at)
            line = self.code[start:stop]
            if m := re.search(r"\s(if|unless)\s+(.+)$", line):
                return condition(self.text[start + m.start(2):stop], no=m[1] == "unless") or None
            first = re.search(r"^[ \t]*(?=\S)", self.code[self.body + 1:self.end], re.M)
            return "" if first and len(line) - len(line.lstrip()) <= len(first[0]) else None
        found: list[str] = []
        for a, b in self.blocks:
            if a == self.body or not a < at < b:
                continue
            needs = self._case(a, at) if re.search(r"\bswitch\b[^{}\n]*$", self.code[max(0, a - 200):a]) else self._needs(a)
            if needs is None:
                return None
            found += needs
        start = max(self.code.rfind(c, 0, at) for c in ";{}\n")
        if not self.path.endswith(".go") and self.code[start + 1:at].strip():  # `if (x) return`, without brackets
            if (needs := self._needs(at)) is None:
                return None
            found += needs
        elif not self.path.endswith(".go") and re.search(r"(?:\)|\belse)\s*$", self.code[max(0, at - 200):at]):  # the same, over two lines
            if (needs := self._needs(at)) is None:
                return None
            found += needs
        return when(found)

    # --- results -----------------------------------------------------------------------------

    def _expression(self, at: int) -> str:
        """The value after `return`, up to the end of its statement."""
        i, code = at, self.code
        while i < self.end:
            if code[i] in "([{" and i in self.pairs:
                i = self.pairs[i]
            elif code[i] in ";}" or code[i] == "\n" and not re.search(r"[,(\[{.?:&|+=]\s*$", code[max(at, i - 40):i] or " ") and not re.match(r"\s*(?:[.?:+]|&&|\|\|)", code[i:i + 80]):
                break
            i += 1
        return self.text[at:i].strip()

    def _results(self, opened: int) -> None:
        found, code, said = self.found, self.code, self.said.returns
        declared = self._declared_result(opened) if opened >= 0 else ""
        if self.arrow:
            found.ways = [Way(self._line(self.body), self._result(self.text[self.body:self.end].rstrip("; \n")), "")]
        elif not self.path.endswith(WORDED):
            for m in re.compile(r"(?<![\w$.])return\b").finditer(code, self.body, self.end):
                if self._hidden(m.start()):
                    continue
                text, why = self._expression(m.end()), self._when(m.start())
                choice = split(text, r"\?(?![.?])") if self.path.endswith((*JS, *TYPED, ".php")) else [text]
                if len(choice) == 2 and len(split(choice[1], ":")) == 2 and why is not None and " and " not in why:
                    test = condition(choice[0], self.strict)
                    yes, no = split(choice[1], ":")
                    found.ways.append(Way(self._line(m.start()), self._result(yes), None if not test else f"{why} and {test}" if why else test))
                    found.ways.append(Way(self._line(m.start()), self._result(no), why))
                else:
                    if self.path.endswith(".go") and "err" in split(text, ","):
                        continue  # passing on an error is said once, by the type of the result
                    found.ways.append(Way(self._line(m.start()), self._result(text), why))
            # Only a closing `return` at the outermost level shows that every way out was seen.
            last = found.ways and found.ways[-1]
            if last and last.when != "":
                last.when = None
        giving = any(w.what != "nothing" for w in found.ways)
        if not giving:
            found.ways = []
        words = said[1]
        if declared or words:
            text = f"{declared}." * bool(declared) + (" " if declared and words else "") + words
            found.facts.append((GIVES, text, self._line(opened)))
        elif not giving and opened >= 0 and not self.arrow and self.path.endswith((*JS, ".go")) and self.symbol.name != "constructor":
            found.facts.append((GIVES, "nothing.", self.symbol.line))

    def _result(self, text: str) -> str:
        """What comes out, in words. A name made inside the function says nothing outside it, so it is left out."""
        if re.fullmatch(r"[a-z_$][\w$]*", text) and text not in self.names | _PLAIN:
            if re.search(rf"\bfunction\s+{re.escape(text)}\b", self.code[self.body:self.end]):
                return f"a new function, `{text}`"
            declared = re.search(rf"\b(?:const|let|var|auto|final)\s+{re.escape(text)}\b", self.code[self.body:self.end])
            if declared or not any(s.name == text and s.parent == self.path for s in self.source.symbols):
                return ""
        if self.path.endswith(".go") and len(split(text, ",")) > 1:
            return ""
        return value(text, self.same())

    def same(self) -> set[str]:
        return {n for n in self.names if not re.search(rf"(?<![\w$.]){re.escape(n)}\s*(?:[-+*/|&?]{{0,2}}=(?![=>])|\+\+|--|:=)", self.code[self.body:self.end])}

    def _declared_result(self, opened: int) -> str:
        """What the first line promises to give back."""
        close = self.pairs.get(opened, opened)
        after = self.text[close + 1:self.body].strip() if not self.arrow else self.text[close + 1:self.body].split("=>")[0].strip()
        if self.path.endswith(".go"):
            outs = split(after[1:-1], ",", True) if whole(after) else [after] if after else []
            types = [re.sub(r"^\w+\s+(?=[\w*\[.])", "", o) if whole(after) else o for o in outs]
            words = [kind(t) for t in types if t]
            if types and types[-1] == "error":
                words[-1] = "an error if something went wrong"
            if not all(words) or len(words) < 2:
                return "".join(words)
            return f"{words[0]}, and {words[1]}" if words[-1].startswith("an error if") and len(words) == 2 else f"{len(words)} values: {', then '.join(words)}"
        if self.path.endswith(TYPED):
            head = self.code[self.begin:opened].split()
            return kind(" ".join(head[:-1])) if len(head) > 1 and self.symbol.name in head[-1] else ""
        if m := re.match(r"(?::|->)\s*([^{=]+)", after.rstrip("=> ")):
            return kind(m[1].split(" where ")[0])
        noted = self.said.returns[0]
        return kind(noted) if noted else ""

    # --- errors and changes ------------------------------------------------------------------

    def _refusals(self) -> None:
        if self.path.endswith(".go"):
            pattern = r"(?<![\w.])(?P<name>panic)\("
        elif self.path.endswith((".rb", ".ex", ".exs")):
            pattern = r"(?<![\w.])raise\s+(?P<name>[A-Z][\w:]*)"
        elif self.path.endswith(".rs"):
            pattern = r"\b(?P<name>panic|unimplemented|todo)!\("
        else:
            pattern = r"(?:(?<![\w$.])throw\s+(?:new\s+)?|(?<![\w$.])(?:next|cb|callback|done|fn|reject)\(\s*new\s+)(?P<name>[A-Z][\w.$]*|createError)\b"
        found = []
        for m in re.compile(pattern).finditer(self.code, self.body, self.end):
            if self._hidden(m.start()):
                continue
            tail = self.text[m.end():self.code.find("\n", m.end()) if "\n" in self.code[m.end():self.end] else self.end]
            text = re.search(r"([\"'`])((?:\\.|(?!\1).)*)\1((?:\s*\+)?)", tail)
            message = _message(re.sub(r"\$\{", "{", text[2])) if text else ""
            why = self._when(m.start())
            if why == "" and (found or re.search(r"(?<![\w$.])return\b", self.code[self.body:m.start()])):
                why = "none of the cases above fits"
            found.append((self._line(m.start()), m["name"].split(".")[-1], why, message))
        self.found.facts += _refusals(found, self.said.raises)
        self.found.facts += [(STOPS, f"`{name}`: {why[0].lower() + why[1:]}", self.symbol.line) for name, why in self.said.raises.items() if why]

    def _changes(self) -> None:
        lasting = {"this", "self", "exports", "module"} | self.names
        if self.path.endswith(".go") and (receiver := re.match(r"\s*func\s*\(\s*(\w+)", self.code[self.begin:self.begin + 200])):
            lasting.add(receiver[1])
        sets: dict[str, int] = {}
        moves: dict[tuple[str, str], int] = {}
        for m in _SETS.finditer(self.code, self.body, self.end):
            place = quoted(self.text[m.start(1):m.end(1)])
            if re.split(r"\W", m[1])[0] in lasting and place and not self._hidden(m.start()):
                sets.setdefault(place, self._line(m.start()))
        for m in _MOVES.finditer(self.code, self.body, self.end):
            if m[1].split(".")[0] in lasting and m[1] not in ("this", "self", "module") and not self._hidden(m.start()):
                verb = "Empties" if m[2] == "clear" else "Adds to" if m[2] in _GROWS else "Takes from"
                moves.setdefault((verb, f"`{m[1]}`"), self._line(m.start()))
        self.found.facts += _moved(sets, moves)
