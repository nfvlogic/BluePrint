"""Popular add-ons for Flask in plain words: SQLAlchemy for the database, WTForms and Flask-WTF for forms.

`User.query.filter_by(email=email).first()` becomes "the first `User` with that `email`, or nothing if there is none".
A search with a step that isn't known here gets no words at all, because half of it would say something else.
"""

from __future__ import annotations

import ast
import re

from .collector import dotted
from .phrases import joined, kind, quoted

_SESSION = re.compile(r"(?:^|[._])[sS]ession$")
_SAME = {"scalars", "options", "execution_options", "unique", "mappings", "tuples", "select", "all", "execute"}  # steps that don't change what is found
_NONE, _ERROR = ", or nothing if there is none", ", or error 404 (not found) if there is none"
_ENDS = {"first": ("the first", _NONE), "one": ("the only", ""), "scalar_one": ("the only", ""), "one_or_none": ("the only", _NONE), "scalar_one_or_none": ("the only", _NONE),
         "scalar": ("the first", _NONE), "first_or_404": ("the first", _ERROR), "one_or_404": ("the only", _ERROR)}
SIGNS = {ast.Eq: "is", ast.NotEq: "is not", ast.Lt: "is less than", ast.Gt: "is more than", ast.LtE: "is at most", ast.GtE: "is at least", ast.Is: "is", ast.IsNot: "is not"}
_TESTS = {"like": "looks like", "ilike": "looks like", "contains": "contains", "icontains": "contains", "startswith": "starts with", "endswith": "ends with", "in_": "is in",
          "notin_": "is not in", "not_in": "is not in", "is_": "is", "is_not": "is not", "isnot": "is not"}


class Search:
    """A question to the database, read step by step. `end` is "" while nobody has asked for the answer yet."""

    def __init__(self, src):
        self.src, self.what, self.shown, self.size, self.id, self.end, self.changes = src, "", "", "", "", "", ""
        self.where: list[str] = []
        self.sets: list[str] = []
        self.more: list[str] = []
        self.counts = False

    def read(self, e: ast.expr) -> bool:
        """Follow the whole chain. False when a step isn't known."""
        chain: list[ast.Call] = []
        while isinstance(e, ast.Call) and isinstance(e.func, ast.Attribute):
            chain.insert(0, e)
            e = e.func.value
        root = self.src(e)
        if isinstance(e, ast.Attribute) and e.attr == "query" and dotted(e.value).split(".")[-1][:1].isupper():
            self.what = f"`{dotted(e.value).split('.')[-1]}`"
        elif isinstance(e, ast.Call) and dotted(e.func) in ("select", "delete", "update"):
            if not self.start(dotted(e.func), e):
                return False
        elif chain and (_SESSION.search(root) or root in ("db", "sa", "sqlalchemy")):
            first = chain.pop(0)
            if not self.start(first.func.attr, first):
                return False
        elif chain and quoted(root) and (chain[0].func.attr in ("filter_by", "first_or_404", "paginate") or chain[0].func.attr == "select" and not chain[0].args
                                         or chain[0].func.attr == "order_by" and not isinstance(chain[0].args[0] if chain[0].args else None, ast.Constant)):
            self.what = f"{'result' if isinstance(e, ast.Name) else 'item'} of {quoted(root)}"
        else:
            return False
        return bool(self.what) and all(self.step(c.func.attr, c) for c in chain)

    def start(self, name: str, c: ast.Call) -> bool:
        if not c.args:
            return False
        if name in ("get", "get_or_404") and len(c.args) == 2 and re.match(r"[A-Z]\w*[a-z]", dotted(c.args[0]).split(".")[-1]):  # not `session.get("name", None)`
            self.what = quoted(self.src(c.args[0]))
            return self.step(name, ast.Call(c.func, c.args[1:], c.keywords))
        if name in ("execute", "scalars", "scalar", "paginate", "first_or_404", "one_or_404"):
            asked = c.args[0]
            if isinstance(asked, ast.Name) and (name != "execute" or _SESSION.search(dotted(c.func.value))):
                self.what = f"result of `{asked.id}`"
            elif name != "execute" and isinstance(asked, ast.Call) and quoted(self.src(asked)) and "select" not in self.src(asked) and ".query" not in self.src(asked):
                self.what = f"result of {quoted(self.src(asked))}"  # a function that gives back a search
            elif not self.read(asked) or self.end:
                return False
            return (name in _SAME and (self.end or self.mark("rows"))) or self.step(name, ast.Call(c.func, c.args[1:], c.keywords))
        if name in ("delete", "update"):
            self.changes = name
        elif name not in ("select", "query"):
            return False
        return self.columns(c.args)

    def mark(self, end: str) -> bool:
        self.end = end
        return True

    def columns(self, asked: list[ast.expr]) -> bool:
        """`select(Post)` wants whole rows, `select(Post.id, func.count(Post.id))` only parts of them."""
        shown, models = [], []
        for a in asked:
            if isinstance(a, ast.Call) and dotted(a.func).endswith("func.count"):
                self.counts = len(asked) == 1
                shown.append("the count")
                models += [dotted(x).split(".")[0] for x in a.args if isinstance(x, (ast.Attribute, ast.Name))]
            elif isinstance(a, (ast.Name, ast.Attribute)) and (path := dotted(a)):
                *before, last = path.split(".")
                whole = last[:1].isupper()
                models.append(last if whole else before[-1] if before else "")
                shown.append("" if whole else f"the `{last}`")
            else:
                return False
        models = [m for m in dict.fromkeys(models) if m]
        self.what = joined([f"`{m}`" for m in models], "and") or ("row" if self.counts else "")
        self.shown = joined(shown, "and") if any(shown) and not self.counts else ""
        return bool(self.what) and all(shown if self.shown else [1])

    def step(self, name: str, c: ast.Call) -> bool:
        args, named = c.args, {k.arg: self.src(k.value) for k in c.keywords}
        given = [quoted(self.src(a)) for a in args]
        if name == "select_from" and args and self.counts:
            self.what = quoted(re.sub(r"(?:\.select\(\))?\.subquery\(\)$", "", self.src(args[0])))
            return bool(self.what)
        elif name in _SAME:
            self.end = self.end or ("rows" if name in ("all", "scalars") else "")
        elif name in ("filter_by", "filter", "where"):
            if name != "filter_by" and named or None in named:
                return False
            self.where += [f"with that `{k}`" if k == v else f"`{k}` is {self.short(v)}" for k, v in named.items()] + [self.test(a) for a in args]
        elif name == "order_by" and args:
            self.more.append(self.order(args))
            return bool(self.more[-1])
        elif name == "limit" and args and given[0]:
            self.size = given[0]
        elif name == "offset" and args and given[0]:
            self.more.append(f"leaving out the first {given[0]}")
        elif name in ("join", "outerjoin") and args and given[0]:
            self.more.append(f"together with {given[0]}")
        elif name == "group_by" and args and all(given):
            self.more.append(f"in groups with the same {joined([self.column(a) for a in args], 'and')}")
        elif name == "distinct" and not args:
            self.more.append("without repeats")
        elif name == "with_for_update" and not args:
            self.more.append("which nobody else can change for now")
        elif name in ("get", "get_or_404") and len(args) == 1 and given[0]:
            self.id, self.end = given[0], name
        elif name in _ENDS:
            self.end = name
        elif name == "count" and not args:
            self.counts, self.end = True, "scalar"
        elif name == "paginate":
            page, size = named.get("page", self.src(args[0]) if args else ""), named.get("per_page", self.src(args[1]) if len(args) > 1 else "")
            self.end, self.id = "paginate", f"page {quoted(page)}" if quoted(page) else "one page"
            self.more += [f"{quoted(size)} at a time"] if quoted(size) else []
        elif name in ("delete", "update") and not self.changes:
            self.changes = name
            self.sets = [f"`{k.value}`" if isinstance(k, ast.Constant) else self.column(k) for k in args[0].keys if k] if args and isinstance(args[0], ast.Dict) else []
        elif name == "values":
            self.sets = [f"`{k}`" for k in named if k]
        else:
            return False
        return True

    # --- the parts of a search ----------------------------------------------------------------

    def short(self, text: str) -> str:
        return {"None": "nothing", "True": "true", "False": "false"}.get(text) or quoted(text)

    def column(self, e: ast.expr) -> str:
        """`User.name` is just `name` when the search is about `User`."""
        path = dotted(e).split(".")
        return f"`{path[-1]}`" if len(path) > 1 and f"`{path[-2]}`" == self.what else quoted(self.src(e))

    def test(self, e: ast.expr) -> str:
        """One condition. Nothing when it has no simple wording."""
        match e:
            case ast.Compare(ops=[op], comparators=[other]) if type(op) in SIGNS:
                left, right = self.column(e.left), self.short(self.src(other))
                return left and right and f"{left} {SIGNS[type(op)]} {right}"
            case ast.Call(func=ast.Attribute(value=of, attr=name), args=[other]) if name in _TESTS:
                left, right, says = self.column(of), self.short(self.src(other)), _TESTS[name]
                if name.endswith("like") and isinstance(other, ast.JoinedStr) and [type(v) for v in other.values] == [ast.Constant, ast.FormattedValue, ast.Constant] and other.values[0].value == other.values[2].value == "%":
                    right, says = quoted(self.src(other.values[1].value)), "contains"
                return left and right and f"{left} {says} {right}"
            case ast.Call(args=parts) if parts and dotted(e.func).split(".")[-1] in ("or_", "and_"):
                tests = [self.test(p) for p in parts]
                return joined(tests, "or" if dotted(e.func).endswith("or_") else "and") if all(tests) and not any(re.search(r"` (?:or|and) |\b(?:or|and) `", t) for t in tests) else ""
            case ast.Attribute():
                return f"{self.column(e)} is true" if self.column(e) else ""
            case ast.UnaryOp(op=ast.Invert(), operand=ast.Attribute() as of):
                return f"{self.column(of)} is false" if self.column(of) else ""
        return ""

    def order(self, args: list[ast.expr]) -> str:
        said = []
        for a in args:
            down = False
            if isinstance(a, ast.Call):
                last = dotted(a.func).split(".")[-1] or (a.func.attr if isinstance(a.func, ast.Attribute) else "")
                if last in ("random", "rand"):
                    return "in an order picked by chance"
                if last not in ("desc", "asc"):
                    return ""
                down, a = last == "desc", a.args[0] if a.args else a.func.value
            name = f"`{a.value}`" if isinstance(a, ast.Constant) and isinstance(a.value, str) else self.column(a)
            if not name:
                return ""
            said.append(name + " from last to first" * down)
        return f"sorted by {', then by '.join(said)}"

    # --- all of it ----------------------------------------------------------------------------

    def tail(self) -> str:
        mixed = len(self.where) > 1 and any(re.search(r"` or |\bor `", w) for w in self.where)
        if not all(self.where) or len(self.where) > 4:
            words = f" that {'pass' if self.counts else 'passes'} {'a test' if len(self.where) == 1 else f'{len(self.where)} tests'}"
        elif len(self.where) == 1 and self.where[0].startswith("with that "):
            words = f" {self.where[0]}"
        else:
            tests = [re.sub(r"^with that (`\w+`)$", r"\1 is the given one", w) for w in self.where]
            words = f" where {', and where '.join(tests) if mixed else joined(tests, 'and')}" if tests else ""
        return words + "".join(f", {m}" for m in self.more)

    def noun(self) -> str:
        """What comes back."""
        if self.changes:
            return ""
        what = self.what
        many = f"{what} rows" if what[1:2].isupper() else f"rows of {what}" if what[0] == "`" else re.sub(r"^(\w+)", r"\1s", what)
        if self.counts:
            return f"the number of {many}{self.tail()}" + ("" if self.end else ", once somebody asks for it")
        if self.end.startswith("get"):
            return f"the {what} whose id is {self.id}{_ERROR if self.end[3:] else _NONE}"
        if self.end == "paginate":
            return f"{self.id} of the {many}{self.tail()}"
        if self.end in _ENDS:
            start, end = _ENDS[self.end]
            return f"{start} {what}{self.tail()}{end}"
        some = f"the first {self.size} of the {many}" if self.size else f"every {what}"
        return f"{'' if self.end else 'a search for '}{f'{self.shown} from ' if self.shown else ''}{some}{self.tail()}"

    def there(self, no: bool) -> str:
        """The same as a condition: `if User.query.filter_by(name=name).first():`."""
        if self.changes or self.counts or not self.end.startswith("get") and self.end not in _ENDS or "404" in self.end:
            return ""
        return f"there is {'no' if no else 'an' if self.what[0] == 'i' else 'a'} {self.what}" + (f" whose id is {self.id}" if self.id else self.tail())

    def action(self) -> str:
        """What changes in the database."""
        if self.changes == "update":
            return f"changes {joined(self.sets, 'and') + ' of ' if self.sets else ''}every {self.what}{self.tail()}, right in the database"
        return self.changes and f"deletes every {self.what}{self.tail()}, right in the database"


def searched(e: ast.expr, src) -> Search | None:
    found = Search(src)
    try:
        return found if isinstance(e, ast.Call) and found.read(e) else None
    except (AttributeError, IndexError):  # written in a way that this file doesn't know
        return None


# --- tables written as classes -------------------------------------------------------------------

_KINDS = {"Integer": "a whole number", "BigInteger": "a whole number", "SmallInteger": "a whole number", "String": "text", "Unicode": "text", "Text": "text of any length", "UnicodeText": "text of any length",
          "Boolean": "true or false", "DateTime": "a date and time", "TIMESTAMP": "a date and time", "Date": "a date", "Time": "a time of day", "Interval": "a length of time", "Float": "a number",
          "Double": "a number", "Numeric": "an exact number, such as a price", "JSON": "a group of named values (JSON)", "JSONB": "a group of named values (JSON)", "LargeBinary": "raw data, such as a file",
          "Enum": "one of a few fixed values", "Uuid": "a unique id", "UUID": "a unique id"}
_MAPPED = re.compile(r"(?:\w+\.)*(Mapped|WriteOnlyMapped|DynamicMapped)\[(.*)\]$", re.S)


def _named(c: ast.Call) -> dict[str | None, ast.expr]:
    return {k.arg: k.value for k in c.keywords}


def _last(e: ast.expr) -> str:
    return dotted(e.func if isinstance(e, ast.Call) else e).split(".")[-1]


def column(name: str, c: ast.Call | None, sort: str, src, keys: int = 1) -> str:
    """`db.Column(db.String(80), unique=True)`: what it holds, and the rules it follows."""
    rules, named = [], _named(c) if c else {}
    for a in c.args if c else ():
        kind_, inside = _last(a), a.args if isinstance(a, ast.Call) else []
        if kind_ == "ForeignKey" and inside:
            to = inside[0].value if isinstance(inside[0], ast.Constant) else src(inside[0])
            rules.append(f"It points to a row of the `{str(to).rpartition('.')[0]}` table.")
        elif kind_ in _KINDS:
            size = inside[0] if inside else _named(a).get("length") if isinstance(a, ast.Call) else None
            sort = (f"text of at most {src(size)} characters" if _KINDS[kind_] == "text" and size and quoted(src(size)) else _KINDS[kind_]) + ", or nothing" * sort.endswith("or nothing")
    says = lambda key, value: isinstance(e := named.get(key), ast.Constant) and e.value is value  # noqa: E731
    if says("primary_key", True):
        rules.insert(0, "It tells the rows apart: no two have the same one." if keys < 2 else "It is part of what tells the rows apart.")
    if says("unique", True):
        rules.append("No two rows can have the same one.")
    if says("nullable", False) and not says("primary_key", True):
        rules.append("It can't be left out.")
    if says("index", True):
        rules.append("The database keeps it in order, so it can be found fast.")
    if (first := named.get("default") or named.get("server_default")) and quoted(src(first)):
        given = isinstance(first, ast.Constant)
        words = re.sub(r"^lambda: ", "", src(first))
        rules.append(f"If left out, it is {'an empty text' if first.value == '' else quoted(words)}." if given else f"If left out, it is filled in with {quoted(words)}.")
    return " ".join([f"Each row has `{name}`{f': {sort}' if sort else ''}.", *rules])


def _leads(name: str, c: ast.Call, note: str, home: ast.ClassDef, src) -> str:
    """`posts = db.relationship("Post")`: from one row to the rows that belong with it."""
    named, mapped = _named(c), _MAPPED.match(note)
    inner = mapped[2] if mapped else ""
    other = c.args[0].value if c.args and isinstance(c.args[0], ast.Constant) else src(c.args[0]) if c.args else re.sub(r"^.*\[|[\"'\]]|\s*\|\s*None|\s", "", inner)
    if not isinstance(other, str) or not re.fullmatch(r"[\w.]+", other):
        return ""
    other = other.split(".")[-1]
    keys = [str(a.args[0].value) for a in ast.walk(home) if isinstance(a, ast.Call) and _last(a) == "ForeignKey" and a.args and isinstance(a.args[0], ast.Constant)]
    plain = lambda text: re.sub(r"(?:es|s)$", "", text.lower().replace("_", ""))  # noqa: E731
    many = mapped[1] != "Mapped" or bool(re.match(r"(?:\w+\.)*(?:[lL]ist|[sS]et|Sequence)\[", inner)) if mapped else None
    if many is None:
        single = isinstance(named.get("uselist"), ast.Constant) and not named["uselist"].value
        many = False if single or any(plain(k.split(".")[0]) == plain(other) for k in keys) and "secondary" not in named else True if not keys or "secondary" in named else None
    words = f"From a `{home.name}`, `{name}` leads to " + {True: f"every `{other}` that belongs with it", False: f"its `{other}`", None: f"the linked `{other}`"}[many]
    if "secondary" in named and quoted(src(named["secondary"])):
        words += f", with the links kept in the table {quoted(src(named['secondary']))}"
    words += "."
    back = named.get("backref") or named.get("back_populates")
    back = back.args[0] if isinstance(back, ast.Call) and back.args else back
    if isinstance(back, ast.Constant):
        words += f" The way back is called `{back.value}`."
    if isinstance(cascade := named.get("cascade"), ast.Constant) and re.search(r"\ball\b|\bdelete\b", str(cascade.value)):
        words += " Deleting this row deletes them too." if many else " Deleting this row deletes it too."
    return words


def is_table(c: ast.ClassDef) -> bool:
    return any(dotted(b).split(".")[-1] in ("Model", "Base", "DeclarativeBase") for b in c.bases) and any(_last(n) in ("Column", "mapped_column", "relationship") for n in ast.walk(c) if isinstance(n, ast.Call))


def is_form(c: ast.ClassDef) -> bool:
    return any(re.search(r"Form$", dotted(b)) for b in c.bases) and any(re.search(r"\wField$", _last(s.value)) for s in c.body if isinstance(s, ast.Assign) and isinstance(s.value, ast.Call))


# --- forms ----------------------------------------------------------------------------------------

_BOXES = {"StringField": "A text box", "PasswordField": "A box for a password, which hides what is typed", "TextAreaField": "A large box for longer text", "BooleanField": "A tick box", "SubmitField": "The button that sends the form",
          "SelectField": "A list to choose one thing from", "SelectMultipleField": "A list to choose several things from", "RadioField": "A few options, of which one can be picked", "IntegerField": "A box for a whole number",
          "DecimalField": "A box for a number", "FloatField": "A box for a number", "DateField": "A box for a date", "DateTimeField": "A box for a date and time", "DateTimeLocalField": "A box for a date and time",
          "TimeField": "A box for a time", "EmailField": "A box for an email address", "URLField": "A box for a web address", "TelField": "A box for a phone number", "SearchField": "A search box",
          "FileField": "A button to pick a file", "MultipleFileField": "A button to pick several files", "HiddenField": "A value that is sent along without being shown"}


def _rule(v: ast.expr, src) -> str:
    """What a validator wants."""
    name, named = _last(v), _named(v) if isinstance(v, ast.Call) else {}
    args = [src(a) for a in v.args] if isinstance(v, ast.Call) else []
    low, high = (src(named[k]) if k in named else args[i] if i < len(args) else "" for i, k in enumerate(("min", "max")))
    between = f"from {low} to {high}" if low and high else f"at least {low}" if low else f"at most {high}" if high else ""
    if name in ("Length", "NumberRange") and between:
        return f"It has to be {between}{' characters long' if name == 'Length' else ''}."
    if name == "EqualTo" and args:
        return f"It has to be the same as `{args[0].strip(chr(34) + chr(39))}`."
    return {"DataRequired": "It has to be filled in.", "InputRequired": "It has to be filled in.", "Optional": "It can stay empty.", "Email": "It has to look like an email address.",
            "URL": "It has to look like a web address.", "Regexp": "It has to fit a pattern.", "FileRequired": "A file has to be picked."}.get(name) or (f"It is checked with {quoted(src(v))}." if quoted(src(v)) else "")


def field(c: ast.Call, name: str, src) -> str:
    named = _named(c)
    label = named.get("label") or (c.args[0] if c.args else None)
    if isinstance(label, ast.Call) and label.args:
        label = label.args[0]  # `_l("Name")`, which can be translated
    shown = f", shown as “{label.value}”" if isinstance(label, ast.Constant) and isinstance(label.value, str) and label.value else ""
    checks = named.get("validators") or (c.args[1] if len(c.args) > 1 else None)
    box = _BOXES.get(_last(c)) or f"A part of the form made with `{_last(c)}`"
    return " ".join([f"{box}{shown}. Its name is `{name}`.", *(_rule(v, src) for v in (checks.elts if isinstance(checks, (ast.List, ast.Tuple)) else []))]).strip()


def inside(c: ast.ClassDef, src) -> dict[int, str]:
    """Words for the lines of a class that stands for a table or a form."""
    says: dict[int, str] = {}
    table, form = is_table(c), is_form(c)
    keys = sum(isinstance(n, ast.keyword) and n.arg == "primary_key" for n in ast.walk(c))
    for s in c.body if table or form else ():
        target = s.targets[0] if isinstance(s, ast.Assign) else s.target if isinstance(s, ast.AnnAssign) else None
        note, made = src(s.annotation) if isinstance(s, ast.AnnAssign) else "", getattr(s, "value", None)
        if form and isinstance(s, ast.FunctionDef) and s.name.startswith("validate_"):
            says[s.lineno] = f"The form runs this function by itself, to check what was typed in `{s.name[9:]}`."
        if not isinstance(target, ast.Name):
            continue
        name, last = target.id, _last(made) if isinstance(made, ast.Call) else ""
        if form and re.search(r"\wField$", last):
            says[s.lineno] = field(made, name, src)
        elif table and last == "relationship":
            says[s.lineno] = _leads(name, made, note, c, src)
        elif table and (last in ("Column", "mapped_column") or not made and _MAPPED.match(note)):
            own = _MAPPED.match(note)
            says[s.lineno] = column(name, made, kind(own[2]) if own else "", src, keys)
        elif table and name == "__tablename__" and isinstance(made, ast.Constant):
            says[s.lineno] = f"The table is called `{made.value}` in the database."
    return {line: words for line, words in says.items() if words}
