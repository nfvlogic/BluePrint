"""What each feature looks like to the person using it, in the app's own words.

For every function that answers an address: the screen it shows and its title, the boxes a person fills in and the button
they press, how they get there, what is saved, what can stop them and where they end up. All of it is copied from the
code and the pages. Nothing is run and nothing is made up.

Flask's addresses are read by `flask.py`. Django's and Express's are read here and added to the same list, so links in
their pages lead to the right function too.
"""

from __future__ import annotations

import ast
import re
import warnings
from collections import Counter, defaultdict
from posixpath import basename, dirname, join, normpath

from .behavior import Behavior
from .collector import dotted
from .generic import JS
from .model import SymbolKind
from .phrases import split

_SCREENS = (".html", ".htm", ".jinja", ".jinja2", ".j2", ".ejs", ".hbs", ".handlebars")
_VARIABLE = re.compile(r"\{\{.*?\}\}|<%[=-].*?%>|\$\{[^}]*\}", re.S)
_LOGIC = re.compile(r"\{%.*?%\}|\{#.*?#\}|<%(?![=-]).*?%>|<!--.*?-->|<(script|style)\b.*?</\1>", re.S)
# What may stand inside a tag. Each character can be read only one way: with two, a tag left open takes forever.
_INSIDE = r"""(?:[^<>"']|<%(?:[^%]|%(?!>))*%>|"[^"]*"|'[^']*')*"""
_ATTRIBUTE = re.compile(r"""([\w-]+)\s*=\s*(?:"([^"]*)"|'([^']*)')""")
_GUARD = re.compile(r"(?i)\b(require[sd]?_?(log(ged)?_?in|auth\w*|user)|login_?required|is_?(auth\w*|logged_?in)|ensure_?(auth\w*|logged_?in)|check_?auth\w*|"
                    r"authenticate\w*|verify_?(token|jwt|user)|protect|jwt_?required|auth\.required|permission_required|staff_member_required|user_passes_test|LoginRequiredMixin|PermissionRequiredMixin)\b")
_OWNER = re.compile(r"abort\(\s*403|status(?:Code)?\s*(?:\(|=)\s*403|sendStatus\(\s*403|PermissionDenied|HttpResponseForbidden")
# A message written for the person: what is flashed, sent back with a refusal, or kept as the error to show.
_SAID = re.compile(r"""(?:(?<!\.)\bflash\(|\breq\.flash\(\s*["']\w+["']\s*,|\berror\s*=|\berrors\.\w+\s*=|\bmessages\.(?:error|warning)\(\s*request\s*,|ValidationError\(|\babort\(\s*4\d\d\s*,|"""
                   r"""status\(\s*4\d\d\s*\)\s*\.\s*(?:send|end)\(|status\(\s*[45]\d\d\s*\)[^;\n]*?\bmessage\s*:|\berror\s*:)\s*(?:_l?\()?\s*f?(["'`])((?:\\.|(?!\1)[^\n\\])+)\1""")
# A message can be good news or bad. Only one that reads like a complaint is listed as something that stops you.
_PROBLEM = re.compile(r"(?i)\bnot\b|n't\b|cannot|invalid|incorrect|required|wrong|already|\bmust\b|error|fail|denied|sorry|missing|\btoo\b|unable|sold out|in progress|expired|\bno\b|\bneeds?\b|forbidden|taken")
# "Only yours": the owner of a thing is compared with whoever is signed in.
_MINE = re.compile(r"""(?:author|owner|creator|user)(?:_id|Id)?\b[\w"'\]\[.]*(?:\.toString\(\))?\s*[!=]==?\s*[^\n]{0,40}?(?:g\.user|current_user|request\.user|session|req\.user)|"""
                   r"""(?:g\.user|current_user|request\.user|req\.session|req\.user)[\w"'\]\[.]*\s*[!=]==?\s*[^\n]{0,40}?(?:author|owner|creator)""")
_CALLS = {"reads": r"find(?!\w*And[A-Z])\w*|get|filter|all|exclude|order_by|count|aggregate|select_related|prefetch_related|values\w*|exists|first|last",
          "adds": r"create\w*|insert\w*|bulk_create|add",
          "changes": r"update\w*|findByIdAndUpdate|findOneAndUpdate|upsert|replaceOne",
          "removes": r"delete\w*|destroy|remove\w*|findByIdAndDelete|findOneAndDelete|findByIdAndRemove"}


def _plain(text: str) -> str:
    """What is left of a piece of page once the markup is gone. A value filled in while the app runs shows as `…`."""
    text = re.sub(r"""\{\{\s*_l?\(\s*(["'])(.*?)\1\s*\)\s*\}\}""", r"\2", text)
    text = _VARIABLE.sub("…", _LOGIC.sub(" ", text))
    text = re.sub(r"<svg.*?</svg>|<[^>]*>", " ", text, flags=re.S)
    text = re.sub(r"&(?:amp);", "&", re.sub(r"&(?!amp;)#?\w+;", " ", text))
    return " ".join(text.split()).strip(" :*-–|·»«›‹→←")[:70]


def _attributes(inside: str) -> dict[str, str]:
    return {m[1].lower(): m[2] if m[2] is not None else m[3] for m in _ATTRIBUTE.finditer(inside)}


class Screen:
    """One page: what it is called, its forms and its links."""

    def __init__(self, path: str, text: str):
        self.path, self.forms, self.links, self.headline = path, [], [], ""
        shown = re.sub(r"<!--.*?-->|\{#.*?#\}", " ", text, flags=re.S)
        self.title = ""
        for pattern in (r"\{%\s*block\s+title\s*%\}(.*?)\{%\s*endblock", r"<title[^>]*>(.*?)</title>", r"<h1[^>]*>(.*?)</h1>", r"<h2[^>]*>(.*?)</h2>"):
            for m in re.finditer(pattern, shown, re.S | re.I):
                said = _plain(m[1])
                if re.search(r"[A-Za-z]{2}", said):
                    self.title = said
                    break
            if self.title:
                break
        for m in re.finditer(r"<h[12][^>]*>(.*?)</h[12]>", shown, re.S | re.I):
            if re.search(r"[A-Za-z]{2}", said := _plain(m[1])):
                self.headline = said
                break
        if not self.title:
            self.title = basename(path).split(".")[0].replace("_", " ").replace("-", " ").capitalize()
        labels = {a["for"]: _plain(m[2]) for m in re.finditer(r"<label\b([^>]*)>(.*?)</label>", shown, re.S | re.I) if (a := _attributes(m[1])).get("for")}
        for m in re.finditer(rf"<form\b({_INSIDE})>(.*?)</form>", shown, re.S | re.I):
            body, fields, button = m[2], [], ""
            for f in re.finditer(rf"<(input|textarea|select)\b({_INSIDE})>", body, re.I):
                a = _attributes(f[2])
                kind = a.get("type", "text").lower()
                if kind in ("submit", "button"):
                    button = button or _plain(a.get("value", ""))
                    continue
                name = a.get("name", "")
                if not name or kind in ("hidden", "reset", "image") or re.search(r"csrf", name, re.I):
                    continue
                # The label is named for the box, or wraps around it.
                before = body[:f.start()]
                around = before[before.rfind("<label"):] if before.rfind("<label") > before.rfind("</label>") else ""
                label = labels.get(a.get("id", "")) or _plain(around) or a.get("aria-label") or a.get("placeholder") or name.replace("_", " ").capitalize()
                fields.append([name, _plain(label), kind if f[1].lower() == "input" else f[1].lower()])
            if said := re.search(r"<button\b[^>]*>(.*?)</button>", body, re.S | re.I):
                button = _plain(said[1]) or button
            a = _attributes(m[1])
            self.forms.append({"to": a.get("action", ""), "verb": a.get("method", "get").upper(), "fields": fields, "button": button, "line": shown.count("\n", 0, m.start()) + 1})
        for m in re.finditer(rf"<a\b({_INSIDE})>(.*?)</a>", shown, re.S | re.I):
            if to := _attributes(m[1]).get("href"):
                self.links.append((to, _plain(m[2])))


class Stories:
    def __init__(self, app):
        self.app, self.project = app, app.project
        self.screens = {p: Screen(p, t) for p, t in self.project.texts.items() if p.endswith(_SCREENS) and not app.is_test(p)}
        shared = Counter(s.title for s in self.screens.values())
        for s in self.screens.values():
            if shared[s.title] > 2:
                s.title = s.headline if s.headline and s.headline != s.title else basename(s.path).split(".")[0].replace("_", " ").capitalize()
        self.class_fields: dict[str, tuple[str, str]] = {}  # class-based views -> the boxes their settings ask for
        self.guards: set[str] = set()  # functions that only let signed-in people through
        self.shows: dict[str, str] = {}  # class-based views -> the page they show
        self.kinds: dict[str, tuple[str, str]] = {}  # class-based views -> what they do, and to which table
        self.after: dict[str, str] = {}  # class-based views -> where they send you
        self.handler: dict[str, str] = {}  # an Express address -> the function that does its work, when it is written elsewhere
        self.models: dict[str, list[str]] = {}  # what the app keeps: name -> what each one holds
        self.forms: dict[str, tuple[str, list, str]] = {}  # form classes -> their table, their boxes and their button
        self.trees: dict[str, ast.Module] = {}

    def tree(self, path: str) -> ast.Module | None:
        if path not in self.trees:
            try:
                with warnings.catch_warnings():
                    warnings.simplefilter("ignore")
                    self.trees[path] = ast.parse(self.project.texts[path])
            except (SyntaxError, ValueError, RecursionError, KeyError):
                self.trees[path] = None
        return self.trees[path]

    def source(self, key: str) -> str:
        s = self.project.symbols[key]
        return "\n".join(self.project.texts[s.file].split("\n")[s.line - 1:s.end_line])

    # --- what the app keeps -------------------------------------------------------------------

    def read_models(self) -> None:
        for symbol in self.project.symbols.values():
            if symbol.kind is SymbolKind.TABLE and symbol.tags:
                self.models[symbol.name] = list(symbol.tags)
        for path, text in self.project.texts.items():
            if self.app.is_test(path):
                continue
            if path.endswith(".py") and re.search(r"Model|Form|Base", text) and (tree := self.tree(path)):
                for c in (n for n in ast.walk(tree) if isinstance(n, ast.ClassDef)):
                    bases = [dotted(b) for b in c.bases]
                    values = {s.targets[0].id: s.value for s in c.body if isinstance(s, ast.Assign) and isinstance(s.targets[0], ast.Name)}
                    values |= {s.target.id: s.value for s in c.body if isinstance(s, ast.AnnAssign) and s.value and isinstance(s.target, ast.Name)}
                    calls = {name: dotted(v.func).split(".")[-1] for name, v in values.items() if isinstance(v, ast.Call)}
                    if any(b.split(".")[-1] in ("Model", "Base", "DeclarativeBase", "AbstractUser") for b in bases) and calls:
                        kept = [n for n, how in calls.items() if re.search(r"Field$|[Cc]olumn$|^column|ForeignKey|OneToOne|ManyToMany", how)]
                        if kept:
                            self.models.setdefault(c.name, kept)
                    elif any(b.endswith("Form") for b in bases):
                        self.form_class(c, values, calls)
            elif path.endswith(JS):
                bare = re.sub(r"(?<![:\\\"'`])//[^\n]*|/\*.*?\*/", " ", text, flags=re.S)
                for m in re.finditer(r"""(?:mongoose\.model|\.define|\bmodel)\(\s*["'](\w+)["']\s*,\s*(?:(\{)|new\s+(?:[\w.]+\.)?Schema\(|(\w+))""", bare):
                    at = m.start(2) if m[2] else m.end()
                    if m[3]:  # the schema was written under a name of its own
                        made = re.search(rf"\b{m[3]}\s*=\s*new\s+(?:[\w.]+\.)?Schema\(", bare)
                        at = made.end() if made else -1
                    self.models[m[1]] = self.entries(bare, at)
            elif path.endswith(".prisma"):
                for m in re.finditer(r"^model\s+(\w+)\s*\{(.*?)^\}", text, re.M | re.S):
                    self.models[m[1]] = re.findall(r"^\s+([a-z]\w*)\s", m[2], re.M)

    @staticmethod
    def entries(text: str, at: int) -> list[str]:
        """The names written directly inside the `{ … }` that starts at `at`, and no others."""
        if at < 0 or not text[at:].lstrip().startswith("{"):
            return []
        at, depth = text.index("{", at), 0
        for end in range(at, len(text)):
            depth += {"{": 1, "}": -1}.get(text[end], 0)
            if not depth:
                return [m[1] for piece in split(text[at + 1:end], ",") if (m := re.match(r"""\s*["']?(\w+)["']?\s*(?::|$)""", piece))]
        return []

    def form_class(self, c: ast.ClassDef, values: dict, calls: dict) -> None:
        """A form written as a class: Flask-WTF's and Django's."""
        fields, button, table = [], "", ""
        for name, how in calls.items():
            v = values[name]
            given = [*v.args[:1], *[k.value for k in v.keywords if k.arg == "label"]]
            given = [a.args[0] if isinstance(a, ast.Call) and a.args and dotted(a.func).split(".")[-1] in ("_", "_l", "lazy_gettext", "gettext", "gettext_lazy") else a for a in given]
            said = next((a.value for a in given if isinstance(a, ast.Constant) and isinstance(a.value, str)), "")
            if how == "SubmitField":
                button = said or "Submit"
            elif how.endswith("Field") and how != "HiddenField":
                fields.append([name, said or name.replace("_", " ").capitalize(), "password" if how == "PasswordField" else "text"])
        for meta in (s for s in c.body if isinstance(s, ast.ClassDef) and s.name == "Meta"):
            for s in (s for s in meta.body if isinstance(s, ast.Assign)):
                if dotted(s.targets[0]) == "model":
                    table = dotted(s.value).split(".")[-1]
                elif dotted(s.targets[0]) == "fields" and isinstance(s.value, (ast.List, ast.Tuple)):
                    fields += [[e.value, e.value.replace("_", " ").capitalize(), "text"] for e in s.value.elts if isinstance(e, ast.Constant)]
        self.forms[c.name] = table, fields, button

    # --- Django's addresses -------------------------------------------------------------------

    def django(self) -> None:
        from .flask import Route

        modules = [p for p, t in self.project.texts.items() if p.endswith(".py") and "urlpatterns" in t and "django" in t and not self.app.is_test(p)]
        entries: dict[str, list] = {}
        spaces: dict[str, str] = {}
        included: set[str] = set()
        for path in modules:
            if not (tree := self.tree(path)):
                continue
            entries[path] = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and dotted(n.func).split(".")[-1] in ("path", "re_path") and len(n.args) > 1]
            if named := re.search(r"""^app_name\s*=\s*["'](\w+)["']""", self.project.texts[path], re.M):
                spaces[path] = named[1] + ":"

        def module(name: str, near: str) -> str:
            wanted = name.replace(".", "/") + ".py"
            found = [p for p in entries if ("/" + p).endswith("/" + wanted)]
            return max(found, key=lambda p: len(p) - len(p.lstrip(near)), default="")

        for path, calls in entries.items():
            for n in calls:
                if isinstance(n.args[1], ast.Call) and dotted(n.args[1].func).split(".")[-1] == "include" and n.args[1].args:
                    if isinstance(target := n.args[1].args[0], ast.Constant):
                        included.add(module(str(target.value), path))

        def walk(path: str, prefix: str, space: str, seen: tuple) -> None:
            for n in entries[path]:
                if not (isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str)):
                    continue
                rule = prefix + n.args[0].value.lstrip("^").rstrip("$")
                view = n.args[1]
                if isinstance(view, ast.Call) and dotted(view.func).split(".")[-1] == "include":
                    if view.args and isinstance(view.args[0], ast.Constant) and (child := module(str(view.args[0].value), path)) and child not in seen:
                        walk(child, rule, spaces.get(child, space), (*seen, child))
                    continue
                as_class = isinstance(view, ast.Call) and dotted(view.func).endswith(".as_view")
                named = dotted(view.func).removesuffix(".as_view") if as_class else dotted(view)
                found = [self.project.symbols[t] for line in range(view.lineno, (view.end_lineno or view.lineno) + 1) for t in self.app.named[path, line] if t in self.project.symbols]
                found = [s for s in found if s.name == named.split(".")[-1] and s.kind in (SymbolKind.FUNCTION, SymbolKind.CLASS)]
                if not found:
                    continue
                key = found[0].id
                name = next((str(k.value.value) for k in n.keywords if k.arg == "name" and isinstance(k.value, ast.Constant)), "")
                verbs = self.class_view(key) if found[0].kind is SymbolKind.CLASS else ("GET", "POST") if re.search(r"request\.POST|request\.method\s*==\s*.POST|require_POST", self.source(key)) else ("GET",)
                self.app.routes.append(Route("/" + rule, verbs, key, n.lineno, space + name, self.app.home(path)))

        for path in entries:
            if path not in included:
                walk(path, "", spaces.get(path, ""), (path,))

    def class_view(self, key: str) -> tuple[str, ...]:
        """A class that Django turns into a page: its parent says what it does, and its settings say to what."""
        code = self.source(key)
        head = code.split(":\n")[0]
        model = (re.search(r"\bmodel\s*=\s*(\w+)", code) or re.search(r"\bqueryset\s*=\s*(\w+)\.", code) or ["", ""])[1]
        kind = next((k for k in ("Create", "Update", "Delete", "List", "Detail") if f"{k}View" in head), "")
        if not model and (form := re.search(r"\bform_class\s*=\s*(\w+)", code)):
            model = self.forms.get(form[1], ("",))[0]
        self.kinds[key] = kind, model
        if kind in ("Create", "Update") and (said := re.search(r"""\bfields\s*=\s*(\[[^\]]*\]|\([^)]*\)|["']__all__["'])""", code)):
            self.class_fields[key] = said[1], model
        if said := re.search(r"""\bsuccess_url\s*=\s*(?:reverse_lazy\()?\s*["']([^"']+)["']""", code):
            self.after[key] = said[1]
        if _GUARD.search(head):
            self.guards.add(key)
        app = basename(dirname(key.split("::")[0]))
        ends = {"Create": "_form", "Update": "_form", "Delete": "_confirm_delete", "List": "_list", "Detail": "_detail"}.get(kind)
        name = said[1] if (said := re.search(r"""\btemplate_name\s*=\s*["']([^"']+)["']""", code)) else f"{app}/{model.lower()}{ends}.html" if model and ends else ""
        if page := self.page(name, key.split("::")[0]):
            self.shows[key] = page
        self.project.behavior.setdefault(key, Behavior())
        return ("GET", "POST") if kind in ("Create", "Update", "Delete") else ("GET",)

    # --- Express's addresses ------------------------------------------------------------------

    def express(self) -> None:
        """A router's addresses start where the app puts it: `app.use("/notes", notes)`."""
        from .flask import Route

        scripts = {p: t for p, t in self.project.texts.items() if p in self.project.code and p.endswith(JS) and not self.app.is_test(p)}
        mounts: dict[str, tuple] = {}  # a router's file -> who puts it in place, where, and behind which check
        checks: dict[str, list] = defaultdict(list)  # file -> (object, place in the file, start of the addresses) behind a sign-in check
        for path, text in scripts.items():
            brought = {m[1] or m[3]: m[2] or m[4] for m in re.finditer(r"""(?:const|let|var)\s+(\w+)\s*=\s*require\(\s*["'](\.[^"']+)["']|import\s+(\w+)\s+from\s+["'](\.[^"']+)["']""", text)}
            for m in re.finditer(r"^[ \t]*(\w+)\.use\(", text, re.M):
                depth, end = 1, m.end()
                while depth and end < len(text):
                    depth += {"(": 1, ")": -1}.get(text[end], 0)
                    end += 1
                args = [a.strip(" \n[]") for a in split(text[m.end():end - 1], ",")]
                prefix = args.pop(0).strip("\"'`").rstrip("/") if args and args[0][:1] in "\"'`" else ""
                child, others = "", []
                for arg in args:
                    wanted = (inline[1] if (inline := re.fullmatch(r"""require\(\s*["'](\.[^"']+)["']\s*\)""", arg)) else brought.get(arg, ""))
                    base = normpath(join(dirname(path), wanted)) if wanted else ""
                    found = next((c for c in (base, *(base + e for e in JS), *(f"{base}/index{e}" for e in JS)) if base and c in scripts), "")
                    if found and not _GUARD.search(arg):
                        child = found
                    else:
                        others.append(arg)
                guarded = any(self.asks(a) for a in others)
                if child:
                    mounts[child] = path, prefix, guarded, m[1], m.start()
                elif guarded:
                    checks[path].append((m[1], m.start(), prefix))

        def start(path: str, seen: tuple = ()) -> str:
            if path not in mounts or path in seen:
                return ""
            parent, prefix = mounts[path][:2]
            return start(parent, (*seen, path)) + prefix

        def behind(path: str, owner: str, place: int, address: str, seen: tuple = ()) -> bool:
            """Was a sign-in check put in front: earlier in the same file, or where the router was put in place?"""
            if any(o == owner and at < place and (address + "/").startswith(prefix + "/") for o, at, prefix in checks[path]):
                return True
            if path not in mounts or path in seen:
                return False
            parent, prefix, guarded, above, at = mounts[path]
            return guarded or behind(parent, above, at, prefix or "/", (*seen, path))

        for symbol in list(self.project.symbols.values()):
            if symbol.kind is not SymbolKind.ROUTE or symbol.file not in scripts:
                continue
            # A front end asks with the same words, `api.get("/users")`. Only a file that serves is read as one.
            if not re.search(r"""["'](express|fastify|koa[\w/-]*|@koa/router|hono|restify)["']|\(\s*req(uest)?\s*,\s*res""", scripts[symbol.file]):
                continue
            verb, _, address = symbol.name.partition(" ")
            text = scripts[symbol.file]
            lines = text.split("\n")
            code = "\n".join(lines[symbol.line - 1:symbol.end_line])
            rest = code.split(address, 1)[-1] if address in lines[symbol.line - 1] else code
            head = re.split(r"=>|\bfunction\b", rest)[0]
            place = sum(len(x) + 1 for x in lines[:symbol.line - 1])
            above = list(re.finditer(r"^[ \t]*(\w+)\s*\.(?:route\(|get|post|put|patch|delete)", "\n".join(lines[:symbol.line]), re.M | re.I))
            owner = above[-1][1] if above else ""
            if self.asks(head) or behind(symbol.file, owner, place, address):
                self.guards.add(symbol.id)
            address = (start(symbol.file) + address.rstrip("/")) or "/"
            written = re.sub(r":(\w+)\??", r"<\1>", address)
            self.app.routes.append(Route(written, (verb,), symbol.id, symbol.line, f"{verb} {written}", self.app.home(symbol.file)))
            if "=>" not in rest and "function" not in rest:  # the work is done by a function written elsewhere
                if named := re.search(r"(?:^|[,.\s])(\w+)\s*\)\s*;?\s*$", rest):
                    found = [t for t in self.app.named[symbol.file, symbol.line] if t.endswith((f"::{named[1]}", f".{named[1]}"))]
                    if len(found) == 1:
                        self.handler[symbol.id] = found[0]

    @staticmethod
    def asks(code: str) -> bool:
        """Does this name a sign-in check? `passport.authenticate("local")` is the signing in itself."""
        # `passport.authenticate("google")` signs you in. Only checking a token you already have is a check.
        return bool(_GUARD.search(re.sub(r"""authenticate\(\s*["'](?!jwt|bearer)[\w-]+["']""", "", code)))

    @staticmethod
    def done(code: str, said: re.Match) -> bool:
        """Is this said right after a change was saved? Then it reports success, whatever its words."""
        return "flash" in said[0] and bool(re.search(r"commit\(\)|\.save\(", "\n".join(code[:said.start()].split("\n")[-3:])))

    def landing(self, code: str) -> str:
        """The address a function sends you to when all goes well, or nothing when the code doesn't settle it."""
        found = []
        for m in re.finditer(r"""\bredirect\(\s*(?:url_for\(\s*)?(?:(["'`])([^"'`]+)\1)?""", code):
            before = "\n".join(code[:m.start()].split("\n")[-4:])
            # Turning someone away: after a complaint, or because they are already signed in or sent nothing usable.
            last = "\n".join(before.split("\n")[-3:])
            done = bool(re.search(r"commit\(|\.save\(|\.create\(", before))
            if not done and _PROBLEM.search(" ".join(x[2] for x in _SAID.finditer(last))) or re.search(r"is_authenticated|\bnot\b[^\n]*(validate|is_valid)", "\n".join(before.split("\n")[-2:])):
                continue
            found.append((done, m[2] or ""))
        saved = [to for done, to in found if done]
        return saved[0] if saved else found[-1][1] if found else ""

    # --- the stories --------------------------------------------------------------------------

    def page(self, name: str, near: str) -> str:
        if not name:
            return ""
        wanted = [name] if "." in basename(name) else [name + e for e in _SCREENS]
        found = [p for p in self.screens for w in wanted if ("/" + p).endswith("/" + w)]
        return max(found, key=lambda p: (len(p) - len(p.lstrip(dirname(near))), -len(p)), default="")

    def rendered(self, key: str, code: str) -> str:
        if key in self.shows:
            return self.shows[key]
        for m in re.finditer(r"""(?:render_template\(|\.render\(|render\(\s*request\s*,|TemplateResponse\(\s*(?:request\s*,)?|template_name\s*=)\s*["'`]([^"'`]+)["'`]""", code):
            if page := self.page(m[1].lstrip("/"), key.split("::")[0]):
                return page
        return ""

    def leads(self, to: str, page: str, verb: str = "") -> list[str]:
        """The functions an address in a page stands for, however it is written."""
        home = self.app.home(page)
        if named := re.search(r"""(?:url_for\(\s*|\{%\s*url\s+)["']([\w.:-]+)["']""", to):
            name = named[1]
            if name.startswith("."):
                name = basename(dirname(page)) + name
            return [r.id for r in self.app.routes if r.home == home and r.endpoint == name][:1]
        to = _VARIABLE.sub("1", to)
        return [r.id for r in self.app.answering(page, to, verb)][:1] if to.startswith("/") else []

    def calls(self, key: str) -> list[str]:
        """The function itself and the ones it calls to get its work done, two steps deep."""
        found = [key]
        for _ in range(2):
            for e in [e for part in found for e in self.uses.get(part, ())]:
                s = self.project.symbols.get(e.dst)
                if s and e.dst not in found and s.kind in (SymbolKind.FUNCTION, SymbolKind.METHOD) and e.dst not in self.route_ids:
                    found.append(e.dst)
        return found

    def guarded(self, symbol) -> bool:
        """Is there a sign-in check written above the function?"""
        lines = self.project.texts[symbol.file].split("\n")
        top = symbol.line - 1
        while top and lines[top - 1].lstrip().startswith("@"):
            top -= 1
        return any(line.lstrip().startswith("@") and _GUARD.search(line) for line in lines[top:symbol.line + 3])

    def database(self, part: str, code: str, path: str) -> list:
        """What is read and saved, for the kinds of database code the other readers don't put into words."""
        found, first = [], self.project.symbols[part].line
        tables = {n.lower(): n for n in self.models}
        for verb, names in _CALLS.items():
            if path.endswith(".py"):
                pattern = rf"\b([A-Z]\w*)\.objects(?:\.\w+\([^()]*\))*?\.({names})\("
            else:
                pattern = rf"\b(?:prisma|db)\.(\w+)\.({names})\(|\b([A-Z]\w*)\.({names})\("
            for m in re.finditer(pattern, code):
                said = next(g for g in m.groups() if g)
                if name := tables.get(said.lower()):
                    found.append([verb, name, first + code.count("\n", 0, m.start())])
        if path.endswith(".py"):
            for m in re.finditer(r"get_(?:object|list)_or_404\(\s*(\w+)", code):
                if m[1] in self.models:
                    found.append(["reads", m[1], first + code.count("\n", 0, m.start())])
            for m in re.finditer(r"(\w+)\.(save|delete)\(\s*\)", code):
                made = re.search(rf"\b{m[1]}\s*=\s*(\w+)\s*(\()?", code)
                if not made:
                    continue
                kind, line = made[1], first + code.count("\n", 0, m.start())
                if kind in self.forms and m[2] == "save" and (table := self.forms[kind][0]):
                    found.append(["changes" if re.search(rf"{kind}\([^)]*instance\s*=", code) else "adds", table, line])
                elif kind in self.models and made[2]:
                    found.append(["adds" if m[2] == "save" else "removes", kind, line])
                elif got := re.search(rf"\b{m[1]}\s*=\s*(?:get_object_or_404\(\s*(\w+)|(\w+)\.objects)", code):
                    if (table := got[1] or got[2]) in self.models:
                        found.append(["changes" if m[2] == "save" else "removes", table, line])
            for m in re.finditer(r"session\.(add|delete)\(\s*(\w+)\s*\)", code):
                made = re.search(rf"\b{m[2]}\s*=\s*(?:([A-Z]\w*)\(|(?:db\.session\.get\w*|db\.first_or_404|db\.session\.scalar)\([^\n]*?\b([A-Z]\w*)\b)", code)
                if made and (table := made[1] or made[2]) in self.models:
                    found.append(["adds" if m[1] == "add" else "removes", table, first + code.count("\n", 0, m.start())])
            if "User" in self.models and "session.commit(" in code and (m := re.search(r"\bcurrent_user\.\w+\s*=[^=]", code)):
                found.append(["changes", "User", first + code.count("\n", 0, m.start())])
        else:
            for m in re.finditer(r"\bnew\s+([A-Z]\w*)\(", code):
                if m[1] in self.models and ".save(" in code:
                    found.append(["adds", m[1], first + code.count("\n", 0, m.start())])
        return found

    def saved(self, code: str) -> dict[str, list[str]]:
        """Which details a command in SQL writes down: `INSERT INTO post (title, body)`."""
        found = {}
        for m in re.finditer(r"INSERT(?:\s+OR\s+\w+)?\s+INTO\s+(\w+)\s*\(([\w\s,\"'`]+)\)", code, re.I):
            found[m[1]] = re.findall(r"\w+", m[2])
        for m in re.finditer(r"""UPDATE\s+(\w+)\s+SET\s+(.+?)(?:\sWHERE|["'`]\s*[,)])""", code, re.I | re.S):
            found[m[1]] = re.findall(r"(\w+)\s*=", m[2])
        return found

    def tell(self) -> dict[str, dict]:
        routes = defaultdict(list)
        for r in self.app.routes:
            if not self.app.is_side(r.id.split("::")[0]) or len({x.home for x in self.app.routes}) == 1:
                routes[r.id].append(r)
        self.route_ids, self.uses = set(routes), defaultdict(list)
        for e in self.project.edges:
            self.uses[e.src].append(e)
        shown = {}
        for key, found in routes.items():
            work = self.handler.get(key, key)
            if work in self.project.symbols:
                shown[key] = self.rendered(work, self.source(work)) if key not in self.shows else self.shows[key]
        # How people get from one screen to another: every link, and every form that says where it goes.
        ways, forms = defaultdict(list), defaultdict(list)
        for path, screen in self.screens.items():
            if re.search(r"(^|/)e?mails?/", path):
                continue  # a letter the app sends is not a screen you are on
            for to, said in screen.links:
                for key in self.leads(to, path):
                    ways[key].append([path, said])
            for form in screen.forms:
                for key in self.leads(form["to"], path, form["verb"]) if form["to"] and form["to"] != "#" else []:
                    forms[key].append((path, form))
        stories = {}
        for key, found in routes.items():
            work = self.handler.get(key, key)
            if work not in self.project.symbols:
                continue
            symbol, code = self.project.symbols[work], self.source(work)
            path, parts = symbol.file, self.calls(work)
            whole = "\n".join(self.source(p) for p in parts)
            page = shown.get(key, "")
            screen = self.screens.get(page)
            verbs = list(dict.fromkeys(v for r in found for v in r.verbs))
            if any(f["verb"] == "POST" for _, f in forms.get(key, [])) and "POST" not in verbs:
                verbs.append("POST")  # a form sends to it, even though the function never says so
            sends = any(v != "GET" for v in verbs)
            # The form that sends to this function: one that names it, or one on its own page.
            own = [f for f in screen.forms if f["to"] in ("", "#") or key in self.leads(f["to"], page, f["verb"])] if screen else []
            pick = [(p, f) for p, f in forms.get(key, []) if f["verb"] != "GET" or not sends]
            if not own and not pick and sends:  # an Express page shows the form at the same address
                for other, answer in routes.items():
                    if other != key and answer[0].address == found[0].address and (there := self.screens.get(shown.get(other, ""))):
                        own, page, screen = [f for f in there.forms if f["to"] in ("", "#")], shown[other], there
                        ways[key] += ways.get(other, [])
            form_page, form = (page, own[0]) if own else pick[0] if pick else ("", None)
            fields = [list(f) for f in form["fields"]] if form else []
            button = form["button"].rstrip(".") if form else ""
            kinds = [n for n in self.forms if re.search(rf"\b{n}\(", code)] or ([m[1]] if (m := re.search(r"\bform_class\s*=\s*(\w+)", code)) and m[1] in self.forms else [])
            if kinds and not fields:
                _, fields, said = self.forms[kinds[0]]
                button = button or said
            if not fields and key in self.class_fields:
                wanted, table = self.class_fields[key]
                names = self.models.get(table, []) if "__all__" in wanted else re.findall(r"\w+", wanted)
                fields = [[n, n.replace("_", " ").capitalize(), "text"] for n in names if n != "id"]
            if not fields and sends:
                asked = re.findall(r"req\.body\.(\w+)|request\.(?:form|POST)(?:\.get\(|\[)\s*[\"'](\w+)", code)
                asked = [a or b for a, b in asked]
                for m in re.finditer(r"\{([\w\s,]+)\}\s*=\s*req\.body", code):
                    asked += re.findall(r"\w+", m[1])
                fields = [[n, n.replace("_", " ").capitalize(), "password" if "password" in n.lower() else "text"] for n in dict.fromkeys(asked)
                          if not re.search("csrf", n, re.I) and n.lower() not in {m.lower() for m in self.models}]
            goes, sent = "", self.after.get(key) or self.landing(code)
            if sent:
                targets = self.leads(f"url_for('{sent}')" if not sent.startswith("/") else sent, path)
                if not sent.startswith("/") and not targets:
                    other = self.app.other.get((self.app.home(path), sent))
                    targets = [r.id for r in self.app.routes if r.endpoint == sent][:1] or ([r.id for r in self.app.answering(path, other, "GET")] if other else [])
                goes = next((self.screens[shown[t]].title for t in targets if shown.get(t)), sent if sent.startswith("/") else "")
            does = [d + [p] for p in parts for d in self.database(p, self.source(p), self.project.symbols[p].file)]
            kind, model = self.kinds.get(key, ("", ""))
            if model and (verb := {"Create": "adds", "Update": "changes", "Delete": "removes", "List": "reads", "Detail": "reads"}.get(kind)):
                does.append([verb, model, symbol.line, work])
            origin = []
            for place, said in ways.get(key, []):
                title = self.screens[place].title if not re.match(r"_|base|layout|navbar|header|footer|404|500", basename(place)) else ""
                if [title, said] not in origin and place != form_page:
                    origin.append([title, said])
            says = [re.sub(r"\$?\{[^}]*\}|%\(\w+\)s|%s", "…", m[2]).strip() for m in _SAID.finditer(whole) if not self.done(whole, m)]
            stories[key] = {
                "a": found[0].address, "v": verbs, "work": work,
                "g": key in self.guards or key in self.app.guarded or path.endswith(".py") and self.guarded(symbol),
                "own": bool(_OWNER.search(whole)), "mine": bool(_OWNER.search(whole) and _MINE.search(whole)), "page": screen.title if screen else "", "file": page or form_page,
                "fields": [[n, label, kind_] for n, label, kind_ in fields], "button": button if sends or form else "",
                "on": self.screens[form_page].title if form_page else "", "from": sorted(origin, key=lambda o: o[0].startswith("Delete"))[:4],
                "says": list(dict.fromkeys(s for s in says if len(s) > 3 and re.search(r"[A-Za-z]{2}", s) and _PROBLEM.search(s)))[:5],
                "to": goes, "does": does, "writes": self.saved(whole), "kind": kind,
                "keeps": {d[1]: self.models.get(d[1], []) for d in does},
            }
        return stories


def read(app) -> Stories:
    """Before links are followed: what is kept, and the addresses of Django and Express."""
    stories = Stories(app)
    stories.read_models()
    stories.django()
    stories.express()
    return stories
