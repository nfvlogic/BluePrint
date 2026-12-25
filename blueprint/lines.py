"""Explains code line by line, in plain words: "If `username` is empty or not set:", "Saves the changes in the database.".

Python is read from its syntax tree, other languages by pattern. A line that has no simple and true wording stays
without one, because the code itself is right next to it.
"""

from __future__ import annotations

import ast
import re

from .addons import SIGNS, column, inside, is_form, is_table, searched
from .behavior import _SQL, _message
from .collector import dotted
from .known import ACTIONS, CODES, DECORATORS, NAMED, OUTSIDE, RESULTS, SPECIAL
from .phrases import condition, joined, kind, quoted

_LITERAL = re.compile(r"""[rbuf]{0,2}(["'])((?:\\.|(?!\1).)+)\1""", re.S)
_EMPTY = {"None": "nothing", "null": "nothing", "nil": "nothing", "undefined": "nothing", "[]": "an empty list", "{}": "an empty dictionary", '""': "an empty text", "''": "an empty text"}
_TABLES = ("", "adds a row to {}", "changes {}", "deletes {}", "creates {}", "removes {}")


def plain(code: str) -> str:
    """A value inside a sentence: `None` is nothing, and `**given` is everything in `given`."""
    if code in _EMPTY:
        return _EMPTY[code]
    if m := re.fullmatch(r"\*\*?(\w+)|\.\.\.([^`]{1,40})|(\w+)\.\.\.", code):
        return f"everything in `{m[1] or m[2] or m[3]}`"
    words = quoted(re.sub(r"""^f(?=["'])""", "", code))
    return f"{words} ({CODES[code]})" if code in CODES else words


def known(table: dict[str, str], name: str, of: str, args: list[str]) -> str:
    """The meaning of a well-known call, or nothing when it isn't known or its inputs are too long to name."""
    literal = _LITERAL.fullmatch(args[0]) if args else None
    given = {"of": quoted(of), "text": f"`{literal[2]}`" if literal and len(literal[2]) < 60 else "", "all": joined([plain(a) for a in args], "and") if len(args) < 5 and all(map(plain, args)) else ""}
    given |= {str(i): plain(a) for i, a in enumerate(args)}
    name = name.removeprefix("flask.")
    parts = name.split(".")
    for key in [name, *("." + ".".join(parts[i:]) for i in range(1 if parts[0] else 0, len(parts)) if of or i)]:
        for exact in (f"{key}/{len(args)}", key):
            words = table.get(exact)
            if words and all(given.get(slot) for slot in re.findall(r"\{(\w+)\}", words)):
                return re.sub(r"\{(\w+)\}", lambda m: given[m[1]], words).replace(")` is set", ")` is true")
    return ""


_ORDER = {"<": "less than", ">": "more than", "<=": "at most", ">=": "at least"}
_TURNED = {"<": ">", ">": "<", "<=": ">=", ">=": "<="}
_AGAINST = {"<": ">=", ">": "<=", "<=": ">", ">=": "<"}


def _compared(m: re.Match) -> str:
    """`a < b` in words. A comparison that is part of something longer stays as it is."""
    code = re.sub(r""""[^"]*"|'[^']*'""", lambda t: "_" * len(t[0]), m[1])
    signs = [s for s in re.finditer(r"[<>]=?", code)]
    pieces = [m[1][a:b].strip() for a, b in zip([0, *[s.end() for s in signs]], [*[s.start() for s in signs], len(code)])]
    signs = [s[0] for s in signs]
    if not all(pieces) or re.search(r"[&|?]|=>|\b(?:and|or|if|for|in|not)\b", code) or any(p.count("(") != p.count(")") or p.count("[") != p.count("]") for p in pieces):
        return m[0]
    if len(pieces) == 2:
        sign = _AGAINST[signs[0]] if m[3] == " is false" else signs[0]
        return f"`{pieces[0]}` is {_ORDER[sign]} `{pieces[1]}`"
    if len(pieces) == 3 and m[3] != " is false":
        return f"`{pieces[1]}` is {_ORDER[_TURNED[signs[0]]]} `{pieces[0]}` and {_ORDER[signs[1]]} `{pieces[2]}`"
    return m[0]


def asks(text: str, strict: bool = False) -> str:
    """A condition in words, as it reads once the code before it has run. Nothing when it is too long for that."""
    return tested(condition(text, strict))


def tested(test: str) -> str:
    """The same for words that are already there."""
    if re.fullmatch(r"`[^`]*\.get\([^`]*\)`", test):
        return f"{test} is set"
    test = re.sub(r"`([^`]*?\s?([<>]=?)\s?[^`]*)`( is false| is true)?", _compared, test)
    test = re.sub(r"(\.get\([^`]*\)`) is (true|false)", lambda m: f"{m[1]} is {'set' if m[2] == 'true' else 'empty or not set'}", test)
    test = re.sub(r"`([\w.\[\]]+)` and `\1\.length` are set", r"`\1` is not empty", test)
    test = re.sub(r"`([^`\s]+)\.length`(,| and| or) `([^`\s]+)\.length` are (set|empty or not set)", lambda m: f"`{m[1]}`{m[2]} `{m[3]}` are {'not empty' if m[4] == 'set' else 'empty'}", test)
    test = re.sub(r"`([^`\s]+)\.empty` is (set|empty or not set)", lambda m: f"`{m[1]}` is {'empty' if m[2] == 'set' else 'not empty'}", test).replace(" named values", " a dictionary")
    test = re.sub(r"`([^`\s]+)\.length` is (set|empty or not set)", lambda m: f"`{m[1]}` is {'not empty' if m[2] == 'set' else 'empty'}", test)
    test = re.sub(r"`(?:len\(([^()`]+)\)|([\w$.\[\]]+)\.length)`", lambda m: f"the length of `{m[1] or m[2]}`", test)
    test = {"`err` is set": "something went wrong (`err` is set)", "`err` is empty or not set": "nothing went wrong"}.get(test, test)
    return f"{test} is true" if re.fullmatch(r"`[^`\s<>=]*`|`[^`]*\)`", test) else test.replace(" goes wrong", " went wrong")


def told(words: str, end: str = ".") -> str:
    """A finished sentence."""
    return words[:1].upper() + words[1:] + (end if words.rstrip("”")[-1:] not in ".:!?" else "")


def ran(name: str, args: list[str]) -> str:
    """A call that nothing more is known about."""
    given = [plain(a) if "*" in a or "..." in a else quoted(a) for a in args]
    if not quoted(name):
        return "runs several steps in a row"
    return f"runs {quoted(name)}" + (f" with {joined(given, 'and')}" if 0 < len(args) < 4 and all(given) and sum(map(len, given)) < 80 else "")


def waiting(does: str) -> str:
    """The same with `await` in front of it."""
    return f"waits for {does[5:]}" if does.startswith("runs ") else f"waits until it {does}" if does and not does.startswith("waits") else does


def takes(names: list[str], what: str = "a function") -> str:
    shown = [n if " " in n else f"`{n}`" for n in names[:4]] + ([f"{len(names) - 4} more"] if len(names) > 4 else [])
    return what + (f" that takes {joined(shown, 'and')}" if shown else "")


class PythonLines:
    """Goes through one file from top to bottom. `says` holds the words for each line that has some."""

    def __init__(self, text: str, tree: ast.Module):
        self.lines = text.split("\n")
        self.says: dict[int, str] = {}
        self.fields: dict[int, str] = {}  # the lines of a class that stands for a table or a form
        self.forms = "validate_on_submit" in text  # Flask-WTF, whose forms fill themselves in
        self.brought = {n.asname or n.name: f"{s.module}.{n.name}" for s in ast.walk(tree) if isinstance(s, ast.ImportFrom) and not s.level for n in s.names}
        self.block(tree.body, "file")

    def src(self, node: ast.AST) -> str:
        first, last = node.lineno, node.end_lineno
        if first == last:
            return self.lines[first - 1].encode()[node.col_offset:node.end_col_offset].decode("utf-8", "replace")
        parts = [self.lines[first - 1].encode()[node.col_offset:].decode("utf-8", "replace"), *self.lines[first:last - 1],
                 self.lines[last - 1].encode()[:node.end_col_offset].decode("utf-8", "replace")]
        return re.sub(r"\s*([(\[]) | ?,? ([)\]])", r"\1\2", " ".join(re.sub(r"(^|\s)#\s.*$|\\$", "", p.strip()).strip() for p in parts))

    # --- values -------------------------------------------------------------------------------

    def call(self, e: ast.Call) -> tuple[str, str, list[str]]:
        """(its name, what stands before the last dot, its inputs)"""
        named = [(k.arg, self.src(k.value)) for k in e.keywords]
        args = [self.src(a) for a in e.args] + [(v if k == v else f"{k}={v}") if k else f"**{v}" for k, v in named]
        of = self.src(e.func.value) if isinstance(e.func, ast.Attribute) else ""
        return dotted(e.func) or ("super()" * (of == "super()") + f".{e.func.attr}" if isinstance(e.func, ast.Attribute) else ""), of, args

    def database(self, e: ast.expr) -> tuple[int, str] | None:
        """(which kind of work, on what) of a call that carries SQL."""
        while isinstance(e, ast.Call) and isinstance(e.func, ast.Attribute):
            if e.func.attr in ("execute", "executemany") and e.args and isinstance(e.args[0], ast.Constant) and isinstance(text := e.args[0].value, str) and (m := _SQL.match(text)):
                which = next(i for i, word in enumerate(m.groups()[:6]) if word)
                tables = [f"`{t}`" for t in dict.fromkeys([m[7], *(re.findall(r"\bJOIN\s+[\"`\[]?(\w+)", text) if not which else [])])]
                words = f"the {joined(tables, 'and')} table{'s' if len(tables) > 1 else ''}"
                needs = re.search(r"\sWHERE\s+([\w.]+)\s*=\s*\?\s*(?:$|;|ORDER|LIMIT)", text)
                given = e.args[1].elts if len(e.args) > 1 and isinstance(e.args[1], (ast.Tuple, ast.List)) else []
                if needs and text.count("?") == len(given) and (value := quoted(self.src(given[text[:needs.start(1)].count("?")]))):
                    words += f" with that {value}" if value == f"`{needs[1]}`" else f", where `{needs[1]}` is {value}"
                elif re.search(r"\sWHERE\s", text):
                    words += ", picked by its `WHERE` part"
                if order := re.search(r"\sORDER\s+BY\s+([\w.]+)(\s+DESC)?\s*(?:$|;|LIMIT)", text):
                    words += f", sorted by `{order[1]}`{' from last to first' if order[2] else ''}"
                return which, words
            e = e.func.value
        return None

    def noun(self, e: ast.expr | None) -> str:
        """What a value is, in words that fit after "keeps" or "gives back". Nothing when it has to be run to know."""
        if e is None:
            return "nothing"
        text = self.src(e)
        short = quoted(text)
        match e:
            case ast.Constant(value=None):
                return "nothing"
            case ast.Constant(value=str(s)):
                return ("an empty text" if not s else f"the text {short}" if short else "a longer text")
            case ast.JoinedStr():
                return f"the text {quoted(text[1:])}, with its values filled in" if short and text[0] == "f" else "a text with values filled in"
            case ast.List(elts=[]):
                return "an empty list"
            case ast.Dict(keys=[]):
                return "an empty dictionary"
            case ast.List() | ast.Tuple() | ast.Set() if not short:
                return f"{'a list' if isinstance(e, ast.List) else 'a group'} of {len(e.elts)} values"
            case ast.Dict() if not short:
                names = [self.src(k) for k in e.keys if k]
                return f"a dictionary with {joined([quoted(n) for n in names], 'and')}" if len(names) < 5 and all(map(quoted, names)) and len(names) == len(e.keys) else f"a dictionary with {len(e.keys)} entries"
            case ast.ListComp() | ast.SetComp() | ast.GeneratorExp():
                each, item = self.each(e.generators), quoted(self.src(e.elt))
                item, same = item or "one item", self.src(e.elt) == self.src(e.generators[0].target)
                lead = "a list" if isinstance(e, ast.ListComp) else "a list without repeats" if isinstance(e, ast.SetComp) else "a series"
                return each and (f"{lead} with every {each[9:]}" if same else f"{lead} with {item} {each}")
            case ast.DictComp():
                each, k, v = self.each(e.generators), quoted(self.src(e.key)), quoted(self.src(e.value))
                return each and k and v and f"a dictionary with {v} under {k}, {each}"
            case ast.IfExp():
                a, b, test = self.some(e.body), self.some(e.orelse), asks(self.src(e.test))
                return a and b and test and f"{a}{',' if ', ' in a else ''} if {test}, otherwise {b}"
            case ast.BoolOp(op=ast.Or(), values=[first, ast.Call(args=[code, *_]) as last]) if dotted(last.func).split(".")[-1] == "abort" and self.noun(first):
                return f"{self.noun(first).removesuffix(', or nothing if there is none')}, or error {plain(self.src(code))} if there is none"
            case ast.BoolOp(op=ast.Or()) if not isinstance(e.values[0], (ast.Compare, ast.UnaryOp, ast.BoolOp)):
                *first, last = ways = [self.some(v) for v in e.values]
                return f"{joined(first, 'or')}{', whichever is set first' * (len(first) > 1)}, or {last} if {'none is set' if len(first) > 1 else 'that is empty'}" if all(ways) and len(set(ways)) == len(ways) and not any(", " in w for w in ways) else ""
            case ast.BoolOp(op=ast.And()) if len(e.values) == 2 and isinstance(e.values[1], (ast.Name, ast.Attribute, ast.Subscript)):
                test = asks(self.src(e.values[0]))
                return test and quoted(self.src(e.values[1])) and f"{quoted(self.src(e.values[1]))}, but only if {test}"
            case ast.Compare() | ast.UnaryOp(op=ast.Not()) | ast.BoolOp():
                test = self.found(e) or asks(text)
                return f"whether {test}" if test else ""
            case ast.Await():
                return self.noun(e.value)
            case ast.Lambda():
                gives = self.noun(e.body)
                return takes([a.arg for a in e.args.args], "a small function") + (f"{' and' if e.args.args else ' that'} gives back {gives}" if gives else "")
            case ast.Subscript(slice=ast.Constant()):
                return known(RESULTS, f"{dotted(e.value)}[]", "" if isinstance(e.value, ast.Name) else self.src(e.value), [self.src(e.slice)]) or short
            case ast.Call():
                name, of, args = self.call(e)
                if work := self.database(e):
                    row = {"fetchone": "the first row", "fetchall": "every row"}.get(name.rpartition(".")[2], "what it finds")
                    return f"{row} in {work[1]}" if not work[0] else ""
                last = name.rpartition(".")[2]
                if (found := searched(e, self.src)) and (words := found.noun()):
                    return words
                if self.forms and last.endswith("Form") and last[:1].isupper() and all(k.arg == "obj" for k in e.keywords) and not e.args:
                    return f"a new `{last}`, filled in with what the visitor sent" + (f", or else with what is in {quoted(self.src(e.keywords[0].value)) or 'an object'}" if e.keywords else ", if anything was sent")
                if last == "Table" and "Column(" in self.src(e) and (table := _LITERAL.fullmatch(args[0])):
                    return f"the table `{table[2]}` in the database, written without a class"
                if last in ("any", "all") and len(e.args) == 1 and isinstance(e.args[0], ast.GeneratorExp):
                    each, test = self.each(e.args[0].generators), asks(self.src(e.args[0].elt))
                    return each and test and f"whether {test}, for {'any' if last == 'any' else 'every'} {each[9:]}"
                if last in ("get", "post", "put", "patch", "delete", "open") and args and re.match(r"""["']/""", args[0]) and quoted(args[0]):
                    return f"the answer to a {'visit' if last in ('get', 'open') else last.upper() + ' request'} to `{args[0][1:-1]}`"
                if said := known(RESULTS, name, of, args):
                    return said
                if last[:1].isupper() and not last.isupper() and quoted(last):
                    given = [plain(a) for a in args]
                    return f"a new `{last}`" + (f", made with {joined(given, 'and')}" if 0 < len(given) < 4 and all(given) and sum(map(len, given)) < 70 else "")
                return ""
        return short

    def found(self, test: ast.expr) -> str:
        """A condition that asks the database whether something is there."""
        no = isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not)
        e = test.operand if no else test
        if isinstance(e, ast.Compare) and isinstance(e.ops[0], (ast.Is, ast.IsNot)) and self.src(e.comparators[0]) == "None":
            no, e = no ^ isinstance(e.ops[0], ast.Is), e.left
        elif isinstance(e, ast.Compare) and not no and (search := searched(e.left, self.src)) and search.counts and (than := quoted(self.src(e.comparators[0]))):
            return f"{search.noun()} {SIGNS[type(e.ops[0])]} {than}" if type(e.ops[0]) in SIGNS else ""
        search = searched(e, self.src)
        return search.there(no) if search else ""

    def some(self, e: ast.expr) -> str:
        """The same, when saying that it is the result of a call is good enough."""
        return self.noun(e) or (f"what `{name}(…)` gives back" if isinstance(e, ast.Call) and (name := dotted(e.func)) else "")

    def one(self, target: ast.expr) -> str:
        """The name that a loop gives to each thing: one, or several at once."""
        return joined([quoted(self.src(t)) for t in target.elts], "and") if isinstance(target, ast.Tuple) else quoted(self.src(target))

    def each(self, loops: list[ast.comprehension]) -> str:
        if len(loops) > 1 or not (over := self.series(loops[0].iter)) or not (name := self.one(loops[0].target)):
            return ""
        tests = [asks(self.src(t)) for t in loops[0].ifs]
        return f"for each {name} in {over}" + (f" if {' and '.join(tests)}" if tests and all(tests) else " that passes a test" if tests else "")

    def series(self, e: ast.expr) -> str:
        """What a loop goes through."""
        return quoted(self.src(e)) if isinstance(e, (ast.Name, ast.Attribute, ast.Subscript)) else self.noun(e).removeprefix("a search for ") or quoted(self.src(e))

    def run(self, e: ast.expr) -> str:
        """What a call does, when that is all there is to say about it."""
        if isinstance(e, ast.Await):
            does = self.run(e.value)
            return waiting(does)
        if not isinstance(e, ast.Call):
            return ""
        name, of, args = self.call(e)
        if (work := self.database(e)) and work[0]:
            some = "rows in " if re.search(r", where | with that |`WHERE`", work[1]) else "every row in " if "VALUES" not in self.src(e).upper() else ""
            return _TABLES[work[0]].format((some if work[0] in (2, 3) else "") + work[1])
        if (found := searched(e, self.src)) and (words := found.action()):
            return words
        if name.startswith("super()."):
            return f"runs `{name[8:]}` of the class this one builds on"
        return known(ACTIONS, name, of, args) or self.logs(name, args) or ran(name if name[:1] != "." else self.src(e.func), args)

    @staticmethod
    def logs(name: str, args: list[str]) -> str:
        if not re.search(r"(?:^|[._])log(?:ger|ging)?\.(?:debug|info|warn|warning|error|exception|critical)$", name, re.I):
            return ""
        return "writes a note to the log" + (f": {quoted(args[0])}" if args and quoted(args[0]) else "")

    def answer(self, e: ast.expr | None) -> str:
        """`return` in a web app is an answer to the visitor."""
        if not isinstance(e, ast.Call):
            return ""
        name, args = self.call(e)[0].rpartition(".")[2], e.args
        first = args[0] if args else None
        text = first.value if isinstance(first, ast.Constant) and isinstance(first.value, str) else ""
        if name == "render_template" and text:
            given = [f"`{k.arg}`" for k in e.keywords if k.arg]
            return f"answers with the page `{text}`" + (f", filled in with {joined(given, 'and')}" if 0 < len(given) < 6 else "")
        if name == "redirect" and first:
            to = self.noun(first)
            return f"sends the visitor on to {to.replace('the web address of ', '')}" if to else "sends the visitor on to another page"
        return "answers with JSON data" if name == "jsonify" else ""

    # --- statements ---------------------------------------------------------------------------

    def put(self, line: int, words: str) -> None:
        if words and line:
            self.says[line] = f"{self.says[line]} {words}" if line in self.says else words

    def block(self, body: list[ast.stmt], where: str) -> None:
        for i, s in enumerate(body):
            if not i and isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant) and isinstance(s.value.value, str):
                self.put(s.lineno, f"A note from the authors about this {where}." if where in ("file", "class", "function") else "")
                continue
            self.statement(s, where)
            self.inside(s)

    def word(self, mark: str, after: int, before: int) -> int:
        """The line of an `else:` or `finally:`, which the syntax tree leaves out."""
        return next((n for n in range(before, after - 1, -1) if re.match(rf"\s*{mark}\b", self.lines[n - 1])), 0)

    def inside(self, s: ast.stmt) -> None:
        """Inputs that stand on a line of their own, in a call or a dictionary spread over several lines."""
        if isinstance(s, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) or s.end_lineno == s.lineno or s.lineno in self.fields:
            return
        for e in ast.walk(s) if isinstance(s, (ast.Expr, ast.Assign, ast.AnnAssign, ast.Return)) else ():
            if isinstance(e, ast.Call) and dotted(e.func).split(".")[-1] == "Table":  # a table without a class
                for c in e.args[1:]:
                    if isinstance(c, ast.Call) and dotted(c.func).split(".")[-1] == "Column" and c.args and isinstance(c.args[0], ast.Constant) and c.lineno not in self.says:
                        self.put(c.lineno, column(str(c.args[0].value), ast.Call(c.func, c.args[1:], c.keywords), "", self.src, self.src(e).count("primary_key")))
            pairs = [(k.lineno, k.col_offset, f"`{k.arg}`", k.value) for k in e.keywords if k.arg] if isinstance(e, ast.Call) else \
                [(k.lineno, k.col_offset, quoted(self.src(k)), v) for k, v in zip(e.keys, e.values) if k] if isinstance(e, ast.Dict) else []
            for line, at, name, v in pairs:
                if line > s.lineno and name and line not in self.says and not self.lines[line - 1].encode()[:at].strip() and not isinstance(v, ast.Constant) and (gives := self.noun(v)) and gives != quoted(self.src(v)):
                    self.put(line, f"{name}: {gives}.")

    def sets(self, target: ast.expr, value: ast.expr) -> str:
        """Keeping a value under a name."""
        place, text = quoted(self.src(target)), self.src(value)
        gives = self.noun(value)
        if text == f"not {self.src(target)}" and place:
            return f"switches {place}: from true to false, or from false to true"
        if isinstance(value, ast.BoolOp) and isinstance(value.op, ast.Or) and len(value.values) == 2 and self.src(value.values[0]) == self.src(target) and place and (other := self.some(value.values[1])):
            return f"sets {place} to {other}, but only if {place} is empty or not set"
        if isinstance(target, ast.Tuple) and isinstance(value, ast.Tuple) and len(target.elts) == len(value.elts) < 5 and all(nouns := [self.noun(v) for v in value.elts]):
            if len(set(nouns)) == 1:
                return f"sets {self.one(target)} to {nouns[0]}"
            return "sets " + joined([f"{quoted(self.src(t))} to {n}" for t, n in zip(target.elts, nouns)], "and")
        if isinstance(target, (ast.Tuple, ast.List)):
            names = joined([quoted(self.src(t)) for t in target.elts], "and")
            return f"splits {gives} into {names}" if gives else f"{self.run(value) or 'works out some values'} and splits the result into {names}"
        if not place:
            place = "a longer name"
        if isinstance(target, ast.Subscript) and (over := dotted(target.value)):
            key = quoted(self.src(target.slice))
            if over == "session" and key and (what := gives or "the result"):
                return f"remembers {what} about this visitor, as {key}"
            if over.endswith(".config") and key and gives:
                return f"sets the app's setting `{key.strip('`').strip(chr(34) + chr(39))}` to {gives}"
        if isinstance(target, ast.Attribute) and target.attr in ("login_view", "login_message") and isinstance(value, ast.Constant):
            return f"sends visitors who have to log in first to {quoted(text)}" if target.attr == "login_view" else f"tells visitors who have to log in first: {quoted(text) or 'a message'}"
        if isinstance(target, ast.Attribute) and dotted(target.value) == "g" and gives:
            return f"sets {place} to {gives}, for the rest of this visit"
        if gives:
            return f"works out {gives}, and keeps the answer as {place}" if gives.startswith("whether") else f"sets {place} to {gives}"
        waits = isinstance(value, ast.Await)
        if isinstance(value.value if waits else value, ast.Call):
            return f"{self.run(value)} and keeps the result as {place}"
        return f"works out {quoted(text) or 'a value'} and keeps it as {place}"

    def statement(self, s: ast.stmt, where: str) -> None:
        line, put = s.lineno, self.put
        if line in self.fields and not isinstance(s, ast.FunctionDef):
            return put(line, self.fields[line])
        match s:
            case ast.FunctionDef() | ast.AsyncFunctionDef():
                self.define(s, where)
            case ast.ClassDef():
                self.decorated(s, "class")
                bases = [quoted(self.src(b)) for b in s.bases]
                error = any(re.search(r"(?:Error|Exception)`$", b) for b in bases)
                table, form = is_table(s), is_form(s)
                self.fields |= inside(s, self.src)
                what = "" if error else ": a table in the database, where every object is one row" if table else ": a form for a page, with a line for each part" if form else ": a plan for making objects"
                put(line, f"Makes {'a new kind of error' if error else 'a class'} named `{s.name}`{what}" + (f". It builds on {joined(bases, 'and')}." if all(bases) and bases else "."))
                self.block(s.body, "class")
            case ast.Import() | ast.ImportFrom():
                put(line, self.imports(s))
            case ast.Assign():
                if len(s.targets) == 1:
                    put(line, told(self.sets(s.targets[0], s.value)))
                elif gives := self.noun(s.value):
                    put(line, f"Sets {joined([quoted(self.src(t)) for t in s.targets], 'and')} to {gives}.")
            case ast.AnnAssign():
                sort = kind(self.src(s.annotation))
                put(line, told(self.sets(s.target, s.value)) if s.value else f"Says that `{self.src(s.target)}` holds {sort}." if sort else "")
            case ast.AugAssign():
                place, gives = quoted(self.src(s.target)), self.noun(s.value) or "the result of " + (quoted(self.src(s.value)) or "a calculation")
                words = {ast.Add: "adds {1} to {0}", ast.Sub: "takes {1} away from {0}", ast.Mult: "multiplies {0} by {1}", ast.Div: "divides {0} by {1}", ast.BitOr: "adds {1} to {0}"}.get(type(s.op))
                put(line, told(words.format(place, gives)) if words and place else "")
            case ast.Return():
                put(line, "Stops here, with nothing to give back." if not s.value else self.returns(s.value))
            case ast.Raise():
                put(line, self.stops(s))
            case ast.Expr():
                put(line, self.expression(s.value, where))
            case ast.Assert():
                test = asks(self.src(s.test))
                put(line, f"Makes sure that {test}." if test else "Makes sure that this is true.")
            case ast.If():
                self.choice(s, "If")
            case ast.For() | ast.AsyncFor():
                put(line, self.loop(s))
                self.block(s.body, "loop")
                self.other(s, "If the loop got to its end:")
            case ast.While():
                forever = isinstance(s.test, ast.Constant) and s.test.value
                test = asks(self.src(s.test))
                put(line, "Again and again, until something stops it:" if forever else f"Again and again, as long as {test}:" if test else "Again and again, as long as this is true:")
                self.block(s.body, "loop")
                self.other(s, "When the loop is over:")
            case ast.With() | ast.AsyncWith():
                put(line, self.using(s))
                self.block(s.body, "block")
            case ast.Try() | ast.TryStar():
                self.attempt(s)
            case ast.Match():
                put(line, f"Depending on {self.series(s.subject)}:" if self.series(s.subject) else "")
                for case in s.cases:
                    pattern, first = quoted(self.src(case.pattern)), case.pattern.lineno
                    test = asks(self.src(case.guard)) if case.guard else ""
                    put(first, "In any other case:" if pattern == "`_`" and not test else f"If it is {pattern}{f' and {test}' if test else ''}:" if pattern else "")
                    self.block(case.body, "block")
            case ast.Pass():
                put(line, "Does nothing.")
            case ast.Break():
                put(line, "Leaves the loop.")
            case ast.Continue():
                put(line, "Goes on with the next one.")
            case ast.Delete():
                put(line, f"Removes {joined([quoted(self.src(t)) for t in s.targets], 'and')}.")
            case ast.Global() | ast.Nonlocal():
                put(line, f"Uses the {joined([f'`{n}`' for n in s.names], 'and')} from outside this function, instead of making a new one.")

    def define(self, s: ast.FunctionDef | ast.AsyncFunctionDef, where: str) -> None:
        self.decorated(s, "function")
        a = s.args
        names = [p.arg for p in [*a.posonlyargs, *a.args, *a.kwonlyargs] if p.arg not in ("self", "cls")]
        names += [f"{many} (`{p.arg}`)" for p, many in ((a.vararg, "any number of values"), (a.kwarg, "any named values")) if p]
        if where == "class" and s.name in SPECIAL:
            words = SPECIAL[s.name].replace("a {owner}", "an object of this class").replace("{owner}", "object of this class")
            words += takes(names, "").replace(" that", " It", 1) + "." * bool(names)
        else:
            words = takes(names, f"Makes a {'check' if s.name.startswith('test_') else 'function'} named `{s.name}`") + "."
        self.put(s.lineno, words)
        self.put(s.lineno, self.fields.get(s.lineno, ""))
        self.block(s.body, "function")

    def decorated(self, s: ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef, what: str) -> None:
        for d in s.decorator_list:
            name, of, args = self.call(d) if isinstance(d, ast.Call) else (dotted(d), "", [])
            given = {k.arg: k.value for k in d.keywords} if isinstance(d, ast.Call) else {}
            last, words = name.rpartition(".")[2], ""
            if last in ("route", "get", "post", "put", "patch", "delete") and "." in name and args and quoted(args[0]):
                ways = [str(getattr(w, "value", "")) for w in getattr(given.get("methods"), "elts", [])] or (["GET"] if last == "route" else [last.upper()])
                page = f"`{args[0].strip(chr(34) + chr(39))}`"
                words = f"The function below answers visits to {page}" + (", and forms sent to it" if "POST" in ways else "") if "GET" in ways else f"The function below answers {joined(ways, 'and')} requests to {page}"
            words = words or DECORATORS.get(self.brought.get(name, ""), "") or known(DECORATORS, name, of or name.rpartition(".")[0], args)
            self.put(d.lineno, told(words or (f"Passes the {what} below through {quoted(name)}, which can add to what it does" if quoted(name) else "")))

    def imports(self, s: ast.Import | ast.ImportFrom) -> str:
        names = [f"`{n.name}`" + (f" (called `{n.asname}` here)" if n.asname and n.asname != n.name else "") for n in s.names]
        shown = joined([*names[:4], *([f"{len(names) - 4} more"] if len(names) > 4 else [])], "and")
        if isinstance(s, ast.Import):
            about = NAMED.get(s.names[0].name) or OUTSIDE.get(s.names[0].name.split(".")[0], "") if len(names) == 1 else ""
            return f"Brings in {shown}" + (f": {about[0].lower() + about[1:]}" if about else ".")
        if s.module == "__future__":
            return "Switches on a newer way of reading types." if s.names[0].name == "annotations" else f"Switches on a newer part of Python: {shown}."
        if s.names[0].name == "*":
            return f"Brings in everything that `{'.' * s.level}{s.module or ''}` offers."
        if s.level:
            place = {1: "this folder", 2: "the folder above"}.get(s.level, "a folder further up")
            return f"Brings in {shown} from " + (f"`{s.module.replace('.', '/')}` in {place}." if s.module else f"{place}.")
        about = NAMED.get(f"{s.module}.{s.names[0].name}", "") if len(names) == 1 else ""
        about = about or ("" if ":" in OUTSIDE.get(s.module, ":") else OUTSIDE[s.module])
        return f"Brings in {shown} from `{s.module}`" + (f": {about[0].lower() + about[1:]}" if about else ".")

    def returns(self, value: ast.expr) -> str:
        if said := self.answer(value):
            return told(said)
        if isinstance(value, ast.Tuple) and len(value.elts) == 2 and isinstance(code := value.elts[1], ast.Constant) and isinstance(code.value, int) and 200 <= code.value < 600:
            what = self.answer(value.elts[0]) or f"answers with {self.noun(value.elts[0]) or 'the result'}"
            return told(f"{what}, with the code {plain(str(code.value))}")
        if isinstance(value, ast.Name) and value.id == "self":
            return "Gives back itself, so more calls can follow."
        gives = self.noun(value)
        return f"Gives back {gives}." if gives else told(f"{self.run(value) or 'works out ' + (quoted(self.src(value)) or 'a value')} and gives back the result")

    def stops(self, s: ast.Raise) -> str:
        if not s.exc:
            return "Passes the same error on."
        made = s.exc.func if isinstance(s.exc, ast.Call) else s.exc
        name = dotted(made).rpartition(".")[2]
        if name == "NotImplementedError":
            return "Stops here: a class that builds on this one has to fill this in."
        if not name[:1].isupper():
            return f"Stops with the error {quoted(self.src(s.exc))}." if quoted(self.src(s.exc)) else "Stops with an error."
        first = s.exc.args[0] if isinstance(s.exc, ast.Call) and s.exc.args else None
        text = first.value if isinstance(first, ast.Constant) and isinstance(first.value, str) else \
            "".join(str(v.value) if isinstance(v, ast.Constant) else "{" + self.src(v.value) + "}" for v in first.values) if isinstance(first, ast.JoinedStr) else ""
        message = _message(text)
        return f"Stops with the error `{name}`" + (f": “{message}”" if message else ".")

    def expression(self, e: ast.expr, where: str) -> str:
        if isinstance(e, ast.Constant):
            return "There is no code here." if e.value is ... else ""
        if isinstance(e, (ast.Yield, ast.YieldFrom)):
            gives = self.noun(e.value) or "the result"
            return f"Hands over {gives}, and waits here until the work with it is done." if isinstance(e, ast.Yield) else f"Hands over everything in {gives}, one by one."
        return told(self.run(e)) if self.run(e) else ""

    def choice(self, s: ast.If, lead: str) -> None:
        text = self.src(s.test)
        special = {"__name__ == \"__main__\"": "When this file is started by itself:", "__name__ == '__main__'": "When this file is started by itself:"}.get(text) or \
            ("Only for tools that check types, not when the code runs:" if text.endswith("TYPE_CHECKING") else "")
        if not special and (there := self.found(s.test)):
            special = f"{lead} {there}:"
        if not special and isinstance(s.test, ast.Call):
            name, _, args = self.call(s.test)
            if name.endswith("check_password_hash") and len(args) == 2:
                special = f"{lead} {quoted(args[1])} is the right password:"
        if not special and isinstance(s.test, ast.UnaryOp) and isinstance(s.test.op, ast.Not) and isinstance(s.test.operand, ast.Call) and self.call(s.test.operand)[0].endswith("check_password_hash"):
            special = f"{lead} {quoted(self.call(s.test.operand)[2][1])} is the wrong password:"
        first = next((n for n in ast.walk(s.test) if isinstance(n, ast.NamedExpr)), None)
        if first and first.lineno == s.lineno and lead == "If" and re.match(r"(?:not )?\(*" + re.escape(self.src(first)), text):  # `if (found := look()) is None:`
            text = text.replace(f"({self.src(first)})", self.src(first.target)).replace(self.src(first), self.src(first.target))
            lead = f"{told(self.sets(first.target, first.value))} If"
        test = asks(text) or tested(quoted(text))
        self.put(s.lineno, special or (f"{lead} {test}:" if test else f"{lead} this is true:"))
        self.block(s.body, "block")
        if len(s.orelse) == 1 and isinstance(s.orelse[0], ast.If) and self.lines[s.orelse[0].lineno - 1].lstrip().startswith("elif"):
            self.choice(s.orelse[0], "Otherwise, if")
        else:
            self.other(s, "Otherwise:")

    def other(self, s: ast.If | ast.For | ast.AsyncFor | ast.While, words: str) -> None:
        if s.orelse:
            if line := self.word("else", s.body[-1].end_lineno, s.orelse[0].lineno):
                self.put(line, words)
            self.block(s.orelse, "block")

    def loop(self, s: ast.For | ast.AsyncFor) -> str:
        target, over = self.one(s.target), self.series(s.iter)
        if isinstance(s.iter, ast.Call):
            name, of, args = self.call(s.iter)
            two = [quoted(self.src(t)) for t in s.target.elts] if isinstance(s.target, ast.Tuple) and len(s.target.elts) == 2 else []
            if name == "enumerate" and two and quoted(args[0]):
                return f"For each {two[1]} in {quoted(args[0])}, counting along with {two[0]}:"
            if name.endswith(".items") and two and quoted(of):
                return f"For each {two[0]} and its {two[1]} in {quoted(of)}:"
            if name == "zip" and two and len(args) == 2 and all(map(quoted, args)):
                return f"For each {two[0]} in {quoted(args[0])}, together with its {two[1]} in {quoted(args[1])}:"
        return f"For each {target or 'one'} in {over or 'this series'}:"

    def using(self, s: ast.With | ast.AsyncWith) -> str:
        said = []
        for item in s.items:
            e, name = item.context_expr, f" as {quoted(self.src(item.optional_vars))}" if item.optional_vars else ""
            called, _, args = self.call(e) if isinstance(e, ast.Call) else ("", "", [])
            if re.search(r"(?i)(?:^|[._])lock$", self.src(e)):
                return f"Holds {quoted(self.src(e))}, so that only one piece of work is in here at a time:"
            if called.endswith(("pytest.raises", "assertRaises")) and args:
                return f"Makes sure that the lines inside stop with the error {quoted(args[0])}:"
            if called.endswith("suppress") and args:
                return f"Ignores {joined([quoted(a) for a in args], 'and')} if it happens inside:"
            said.append(f"{self.noun(e) or quoted(self.src(e)) or 'this'}{name}")
        return f"With {joined(said, 'and')}, until the lines inside are done:"

    def attempt(self, s: ast.Try) -> None:
        self.put(s.lineno, "Tries this, because it may go wrong:" if s.handlers else "Does this, and goes on to `finally` even if it goes wrong:")
        self.block(s.body, "block")
        for h in s.handlers:
            errors = [quoted(self.src(t)) for t in (h.type.elts if isinstance(h.type, ast.Tuple) else [h.type])] if h.type else []
            anything = not errors or errors[0] in ("`Exception`", "`BaseException`")
            named = f", called `{h.name}` here" if h.name else ""
            self.put(h.lineno, f"If {'anything goes wrong' if anything else f'the error {joined(errors)} happens'}{named}:")
            self.block(h.body, "block")
        last = s.handlers[-1].body[-1].end_lineno if s.handlers else s.body[-1].end_lineno
        if s.orelse:
            self.put(self.word("else", last, s.orelse[0].lineno), "If nothing went wrong:")
            self.block(s.orelse, "block")
            last = s.orelse[-1].end_lineno
        if s.finalbody:
            self.put(self.word("finally", last, s.finalbody[0].lineno), "In the end, whatever happened:")
            self.block(s.finalbody, "block")
