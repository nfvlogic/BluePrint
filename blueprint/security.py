"""A quick look for risky code, sorted by the OWASP Top 10 of 2025.

It reads the code and never runs it. It can point at lines worth a second look; it can't show that an app is secure, and
some of what it points at will turn out to be fine. Checks, examples and copied-in code are left out.
"""

from __future__ import annotations

import ast
import json
import re
import warnings
from posixpath import basename

_EACH = 25  # findings kept for each rule; the rest are only counted

# The ten areas: what each means in everyday words, and what is looked for.
AREAS = [
    ("A01", "Broken access control", "People can see or change things they shouldn't. Like a hotel where any key opens any room.",
     "Actions that change data without a sign-in check, forms without protection from other sites, and files, redirects or web requests steered by what a visitor typed."),
    ("A02", "Security misconfiguration", "The app is set up carelessly. Like leaving the workshop door open with the tools inside.",
     "Debug mode, access opened to every website or network, weakened cookie settings, and password files saved in git."),
    ("A03", "Software supply chain failures", "Code written by others can change under your feet, or be tampered with.",
     "Packages with no fixed version, and scripts loaded from another website without a fingerprint to check them."),
    ("A04", "Cryptographic failures", "Secrets are protected too weakly. Like a lock that opens with a paper clip.",
     "Old ways of scrambling, switched-off certificate checks, and guessable random numbers used for secrets."),
    ("A05", "Injection", "What a visitor types is mistaken for a command. Like a note to the kitchen that also says “and open the safe”.",
     "Database commands, system commands and page content built by gluing text together, and code run from text."),
    ("A06", "Insecure design", "Something is missing from the plan itself, not just from one line.",
     "Only one thing can be spotted from code: sign-in with no limit on how often someone may try."),
    ("A07", "Authentication failures", "It is too easy to pretend to be someone else.",
     "Keys and passwords written into the code, and passwords compared as plain text."),
    ("A08", "Software or data integrity failures", "The app trusts data that could have been tampered with.",
     "Ways of loading data that can run hidden code."),
    ("A09", "Security logging and alerting failures", "If someone breaks in, nobody would notice.",
     "Passwords written into logs, and apps with a sign-in that keep no log at all."),
    ("A10", "Mishandling of exceptional conditions", "When something goes wrong, the app carries on blindly or says too much.",
     "Errors that are silently ignored, and error details shown to visitors."),
]

HIGH, MEDIUM, LOW = 0, 1, 2
# name -> (area, how serious, what was found, why it matters, how to fix it)
RULES = {
    "open-action": ("A01", HIGH, "An action that changes things has no sign-in check", "Anyone who knows the address could use it, without ever signing in.",
                    "Check who is asking before doing anything, for example with a `@login_required` line above the function."),
    "no-sign-in": ("A01", MEDIUM, "The app changes things but has no sign-in at all", "Whoever can reach the app can use these. That is fine for a tool only you run, not for one other people can reach.",
                   "Before putting it online, add sign-in and check it on each of these."),
    "no-csrf": ("A01", MEDIUM, "A form has no protection from other websites", "Another website could send this form for a visitor who is signed in here, without them noticing.",
                "Turn on CSRF protection, such as `CSRFProtect` from Flask-WTF, and put its token in every form."),
    "file-from-visitor": ("A01", HIGH, "A file is chosen by what the visitor sends", "A visitor could ask for a file they shouldn't get, by putting `../` in the name.",
                          "Use `send_from_directory`, or pick the file from a list you control."),
    "open-redirect": ("A01", MEDIUM, "The visitor decides where they are sent next", "A link to your app could quietly lead people to a harmful website.",
                      "Only send people to addresses inside your own app."),
    "fetch-from-visitor": ("A01", HIGH, "The server fetches an address the visitor chose", "A visitor could make your server reach private machines on its own network (SSRF).",
                           "Allow only the addresses you expect."),
    "debug": ("A02", HIGH, "Debug mode is switched on", "Flask's debugger can let a visitor run code on your computer when something goes wrong.",
              "Remove `debug=True`, and switch debugging on only while you develop."),
    "cors": ("A02", MEDIUM, "Every website may call this app", "A page from anywhere can read its answers in a visitor's browser.", "Name the websites that are allowed."),
    "all-networks": ("A02", LOW, "The app listens to the whole network", "Others on the same Wi-Fi can reach it.", "Use `127.0.0.1` unless others are meant to connect."),
    "cookie": ("A02", MEDIUM, "A cookie protection is switched off", "The sign-in cookie becomes easier to steal.", "Keep `Secure` and `HttpOnly` switched on."),
    "secret-in-git": ("A02", HIGH, "A file that usually holds passwords is saved in git", "Everyone who can see the repository can see it, including its older versions.",
                      "Remove it from git, add it to `.gitignore`, and change the passwords inside."),
    "unpinned": ("A03", LOW, "A package has no fixed version", "A new version could arrive that breaks the app or carries something harmful.",
                 "Write the exact version, or commit a lock file."),
    "outside-script": ("A03", MEDIUM, "A script from another website is loaded unchecked", "If that website is broken into, its code runs inside your pages.",
                       "Add an `integrity` fingerprint, or keep a copy of the script with your app."),
    "weak-hash": ("A04", MEDIUM, "An old way of scrambling is used (MD5 or SHA-1)", "It can be undone or faked with today's computers. It is not safe for passwords.",
                  "For passwords use `generate_password_hash` or bcrypt. For fingerprints use SHA-256."),
    "no-certificate": ("A04", HIGH, "Certificate checking is switched off", "Someone in the middle could read or change what is sent.", "Leave certificate checking on."),
    "guessable": ("A04", MEDIUM, "A secret is made with ordinary random numbers", "Ordinary random numbers can be predicted.",
                  "Use the `secrets` module in Python, or `crypto.getRandomValues` in a browser."),
    "sql": ("A05", HIGH, "A database command is built by gluing text together", "If any piece comes from a visitor, they can rewrite the command and read or delete data (SQL injection).",
            "Keep the command fixed and pass values separately, with `?` or `%s`."),
    "shell": ("A05", HIGH, "A system command is built from text", "If a visitor's text gets in, they can run their own commands on the computer.",
              "Pass the command as a list and leave out `shell=True`."),
    "eval": ("A05", HIGH, "Text is run as code", "Whoever controls the text controls the program.", "Read the value with a parser, such as `json.loads`, in place of running it."),
    "unescaped": ("A05", MEDIUM, "Text is put into a page without being made harmless", "A visitor's text could run as a script in other people's browsers (cross-site scripting).",
                  "Let the template escape it, use `textContent`, or clean it first."),
    "no-limit": ("A06", LOW, "Sign-in has no limit on tries", "A program can try thousands of passwords.", "Slow down or block repeated attempts, for example with Flask-Limiter."),
    "secret-in-code": ("A07", HIGH, "A key or password is written in the code", "Anyone who sees the code has it, and it stays in the history.",
                       "Read it from the environment or from a file git ignores, and change the old one."),
    "plain-password": ("A07", HIGH, "A password is compared as plain text", "It suggests passwords are stored readable.", "Store only a scrambled copy and check it with `check_password_hash` or bcrypt."),
    "unsafe-load": ("A08", HIGH, "Data is loaded in a way that can run code", "A file or message made by an attacker can run code as it is opened.",
                    "Use JSON, or `yaml.safe_load`."),
    "logged-secret": ("A09", MEDIUM, "A password or token is written to a log", "Logs are kept and read by more people than should know it.", "Leave secrets out of what you log."),
    "no-log": ("A09", LOW, "Nothing is logged, though people can sign in", "A break-in would leave no trace to notice.", "Log sign-ins, failures and errors with the `logging` module."),
    "ignored-error": ("A10", LOW, "An error is silently ignored", "Something can fail, even a safety check, and nobody finds out.", "Handle the error, or at least log it."),
    "error-shown": ("A10", MEDIUM, "Error details are sent to the visitor", "They can reveal how the app works inside.", "Show a plain message, and log the details."),
}

_SIDE = re.compile(r"(^|/)(tests?|testdata|specs?|__tests__|e2e|docs?|examples?|samples|demos?|bench\w*|archive)/|(^|/)(test_[^/]*|conftest\.py)$|[._-](test|spec)\.\w+$")
_SECRET_NAME = re.compile(r"(secret|passw(or)?d|api[_-]?key|access[_-]?key|auth[_-]?token|private[_-]?key)", re.I)
_PLACEHOLDER = re.compile(r"^$|^(your|my)[_ -]|change[_ -]?me|example|placeholder|^x+$|^\*+$|^<.*>$|\$\{|\{\{|^(password|passwd|secret|token|admin|none|null)$", re.I)
_KEYS = re.compile(r"AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{30,}|sk-(?:ant-|proj-)?[A-Za-z0-9_-]{32,}|xox[baprs]-[A-Za-z0-9-]{20,}|-----BEGIN [A-Z ]*PRIVATE KEY-----")
_GUARD = re.compile(r"login_required|jwt_required|requires?_(auth|login)|admin_required|roles?_(required|accepted)|permission|token_required|auth\.login", re.I)
_CHECKS_WHO = re.compile(r"current_user|session\.get\(|session\[|\bg\.user\b|abort\(\s*40[13]|verify_jwt|check_auth|authenticate|check_password")
_OPEN_BY_DESIGN = re.compile(r"log_?in|log_?out|sign_?(in|up|out)|regist|reset|forgot|webhook|health", re.I)


class _Look:
    def __init__(self):
        self.found: list[tuple[str, str, int]] = []  # rule, file, line
        self.seen: set[tuple[str, str, int]] = set()

    def add(self, rule: str, path: str, line: int) -> None:
        if (rule, path, line) not in self.seen:
            self.seen.add((rule, path, line))
            self.found.append((rule, path, line))


def _name(node: ast.AST) -> str:
    if isinstance(node, ast.Attribute):
        return f"{_name(node.value)}.{node.attr}".lstrip(".")
    return node.id if isinstance(node, ast.Name) else ""


def _harmless(node: ast.AST | None, names: dict, loop: frozenset = frozenset(), depth: int = 0) -> bool:
    """Is this piece made only of what is written in the code, such as a run of `?` marks or a list of column names?"""
    if depth > 6 or node is None:
        return False
    again = lambda n, extra=frozenset(): _harmless(n, names, loop | extra, depth + 1)  # noqa: E731
    if _fixed(node) and not isinstance(node, (ast.Tuple, ast.List)):
        return True
    if isinstance(node, ast.Name):
        return node.id in loop or node.id in names and again(names[node.id])
    if isinstance(node, (ast.Tuple, ast.List)):
        return all(again(e) for e in node.elts)
    if isinstance(node, ast.BinOp):
        return again(node.left) and again(node.right) or isinstance(node.op, ast.Mult) and (again(node.left) or again(node.right))
    if isinstance(node, ast.IfExp):
        return again(node.body) and again(node.orelse)
    if isinstance(node, ast.JoinedStr):
        return all(again(v.value) for v in node.values if isinstance(v, ast.FormattedValue))
    if isinstance(node, (ast.GeneratorExp, ast.ListComp)):
        over = node.generators[0]
        return again(over.iter) and again(node.elt, frozenset(n.id for n in ast.walk(over.target) if isinstance(n, ast.Name)))
    if isinstance(node, ast.Call):
        if _name(node.func) == "len":
            return True
        if isinstance(node.func, ast.Attribute) and node.func.attr == "join" and node.args:
            return again(node.args[0])
    return False


def _glued(node: ast.AST | None, names: dict) -> bool:
    """Is this text put together from pieces that aren't all written in the code?"""
    if isinstance(node, ast.Name):
        node = names.get(node.id)
    if isinstance(node, ast.JoinedStr):
        return not _harmless(node, names)
    if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Mod)):
        return not _harmless(node.right, names) or _glued(node.left, names)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "format":
        return not all(_harmless(a, names) for a in [*node.args, *(k.value for k in node.keywords)])
    return False


def _fixed(node: ast.AST) -> bool:
    """A value written in the code: a text, a number, or a name in capitals that stands for one."""
    if isinstance(node, (ast.Tuple, ast.List)):
        return all(_fixed(e) for e in node.elts)
    return isinstance(node, ast.Constant) or _name(node).split(".")[-1].isupper()


def _from_visitor(node: ast.AST, names: dict) -> bool:
    for n in ast.walk(node):
        if isinstance(n, ast.Name) and n.id in names and names[n.id] is not None:
            n = names[n.id]
        if any(_name(inner).startswith("request.") for inner in ast.walk(n) if isinstance(inner, ast.Attribute)):
            return True
    return False


def _python(look: _Look, path: str, text: str, app: dict) -> None:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            tree = ast.parse(text)
    except (SyntaxError, ValueError, RecursionError):
        return
    lines = text.split("\n")
    guards_file = any(isinstance(f, ast.FunctionDef) and any("before_request" in _name(d) for d in f.decorator_list)
                      and _CHECKS_WHO.search("\n".join(lines[f.lineno - 1:f.end_lineno])) for f in ast.walk(tree))
    functions = [f for f in ast.walk(tree) if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))]
    for scope in [tree, *functions]:
        inner = scope.body if scope is tree else list(ast.walk(scope))
        names = {t.id: n.value for n in inner if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)}
        for n in ast.walk(scope) if scope is not tree else (m for s in scope.body if not isinstance(s, (ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)) for m in ast.walk(s)):
            if isinstance(n, ast.Call):
                _call(look, path, n, names)

    for f in functions:
        routes = [d for d in f.decorator_list if isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and d.func.attr in ("route", "get", "post", "put", "patch", "delete")]
        if not routes:
            continue
        body = "\n".join(lines[f.lineno - 1:f.end_lineno])
        verbs = {d.func.attr.upper() for d in routes} | {str(e.value).upper() for d in routes for k in d.keywords if k.arg == "methods" and isinstance(k.value, (ast.List, ast.Tuple)) for e in k.value.elts if isinstance(e, ast.Constant)}
        guarded = guards_file or any(_GUARD.search(ast.unparse(d)) for d in f.decorator_list) or _CHECKS_WHO.search(body)
        if verbs & {"POST", "PUT", "PATCH", "DELETE"} and not guarded and not _OPEN_BY_DESIGN.search(f.name):
            app["open"].append((path, f.lineno))
        if re.search(r"log_?in|sign_?in", f.name, re.I) and "POST" in verbs:
            app["login"].append((path, f.lineno))
        for n in ast.walk(f):
            if isinstance(n, ast.ExceptHandler) and n.name:
                for r in ast.walk(n):
                    if isinstance(r, ast.Return) and r.value and re.search(rf"(str|repr)\(\s*{n.name}\s*\)|\{{{n.name}(![rs])?\}}|traceback\.", ast.unparse(r.value)):
                        look.add("error-shown", path, r.lineno)

    for n in ast.walk(tree):
        if isinstance(n, ast.ExceptHandler) and all(isinstance(s, ast.Pass) or isinstance(s, ast.Expr) and isinstance(s.value, ast.Constant) for s in n.body):
            if n.type is None or _name(n.type) in ("Exception", "BaseException"):
                look.add("ignored-error", path, n.lineno)
        elif isinstance(n, (ast.Assign, ast.AnnAssign)) and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str):
            for t in n.targets if isinstance(n, ast.Assign) else [n.target]:
                key = t.slice.value if isinstance(t, ast.Subscript) and isinstance(t.slice, ast.Constant) else _name(t).split(".")[-1]
                _secret(look, path, n.lineno, str(key), n.value.value)
        elif isinstance(n, ast.keyword) and n.arg and isinstance(n.value, ast.Constant) and isinstance(n.value.value, str):
            _secret(look, path, n.value.lineno, n.arg, n.value.value)
        elif isinstance(n, ast.Dict):
            for k, v in zip(n.keys, n.values):
                if isinstance(k, ast.Constant) and isinstance(v, ast.Constant) and isinstance(k.value, str) and isinstance(v.value, str):
                    _secret(look, path, v.lineno, k.value, v.value)
        elif isinstance(n, ast.Compare) and len(n.ops) == 1 and isinstance(n.ops[0], (ast.Eq, ast.NotEq)):
            a, b = n.left, n.comparators[0]
            words = [(_name(x) or (str(x.slice.value) if isinstance(x, ast.Subscript) and isinstance(x.slice, ast.Constant) else "")).lower() for x in (a, b)]
            if any(re.search(r"passw(or)?d$|^pwd$", w) for w in words) and not any(isinstance(x, ast.Constant) for x in (a, b)) and not any(re.search(r"confirm|repeat|again|password2|new_", w) for w in words):
                look.add("plain-password", path, n.lineno)


def _secret(look: _Look, path: str, line: int, key: str, value: str) -> None:
    if not _SECRET_NAME.search(key) or re.search(r"(url|uri|path|file|field|name|label|header|param|regex|pattern|message|error|prompt|hint|title|text|env|var)s?$", key, re.I):
        return
    # Even a stand-in such as "dev" is worth knowing about when it is the key that signs sign-ins.
    if key.upper() == "SECRET_KEY" or len(value) >= 6 and not _PLACEHOLDER.search(value) and " " not in value:
        look.add("secret-in-code", path, line)


def _call(look: _Look, path: str, n: ast.Call, names: dict) -> None:
    called, last = _name(n.func), _name(n.func).split(".")[-1] or (n.func.attr if isinstance(n.func, ast.Attribute) else "")
    given = {k.arg: k.value for k in n.keywords if k.arg}
    first = n.args[0] if n.args else None
    off = lambda key: isinstance(given.get(key), ast.Constant) and given[key].value is False  # noqa: E731
    on = lambda key: isinstance(given.get(key), ast.Constant) and given[key].value is True  # noqa: E731

    if last in ("execute", "executemany", "executescript", "raw") and first is not None:
        target = first.args[0] if isinstance(first, ast.Call) and _name(first.func) == "text" and first.args else first
        if _glued(target, names):
            look.add("sql", path, n.lineno)
    if called in ("os.system", "os.popen") and first is not None and (_glued(first, names) or not _fixed(first)):
        look.add("shell", path, n.lineno)
    if called.startswith("subprocess.") and on("shell") and first is not None and not _fixed(first):
        look.add("shell", path, n.lineno)
    if called in ("eval", "exec") and first is not None and not _fixed(first):
        look.add("eval", path, n.lineno)
    if last in ("render_template_string", "Markup") and first is not None and not _fixed(first) and (_glued(first, names) or _from_visitor(first, names)):
        look.add("unescaped", path, n.lineno)
    if called in ("pickle.load", "pickle.loads", "marshal.loads", "marshal.load", "yaml.unsafe_load", "dill.loads", "jsonpickle.decode"):
        look.add("unsafe-load", path, n.lineno)
    if called == "yaml.load" and not any("Safe" in ast.unparse(a) for a in [*n.args[1:], *given.values()]):
        look.add("unsafe-load", path, n.lineno)
    if called in ("hashlib.md5", "hashlib.sha1") and not off("usedforsecurity"):
        look.add("weak-hash", path, n.lineno)
    if off("verify") and last in ("get", "post", "put", "patch", "delete", "request", "Session", "Client", "AsyncClient") or called == "ssl._create_unverified_context":
        look.add("no-certificate", path, n.lineno)
    if called.startswith("random.") and last in ("choice", "choices", "randint", "randrange", "random", "sample"):
        look.seen_random = True
    if last == "run" and on("debug") or last == "run_simple" and on("use_debugger"):
        look.add("debug", path, n.lineno)
    if last == "run" and isinstance(given.get("host"), ast.Constant) and given["host"].value == "0.0.0.0":
        look.add("all-networks", path, n.lineno)
    if last == "CORS" and not ({"origins", "resources"} & set(given)) or given.get("origins") is not None and isinstance(given["origins"], ast.Constant) and given["origins"].value == "*":
        look.add("cors", path, n.lineno)
    if last == "send_file" and first is not None and _from_visitor(first, names):
        look.add("file-from-visitor", path, n.lineno)
    if called == "open" and first is not None and _from_visitor(first, names) and not re.search(r"secure_filename|basename", ast.unparse(names.get(_name(first)) or first)):
        look.add("file-from-visitor", path, n.lineno)
    if last == "redirect" and first is not None and _from_visitor(first, names) and "url_for" not in ast.unparse(first):
        look.add("open-redirect", path, n.lineno)
    if (called.startswith(("requests.", "httpx.")) and last in ("get", "post", "put", "patch", "delete", "head") or last == "urlopen") and first is not None and _from_visitor(first, names):
        base = names.get(_name(first), first)
        # A fixed website with a visitor's word on the end can't be steered elsewhere.
        if not (isinstance(base, ast.JoinedStr) and base.values and isinstance(base.values[0], ast.Constant) and re.match(r"https?://[^/]+/", str(base.values[0].value))):
            look.add("fetch-from-visitor", path, n.lineno)
    if last in ("print", "debug", "info", "warning", "error", "exception", "critical") and (called == "print" or re.search(r"log", called, re.I)):
        for a in n.args:
            if any(re.search(r"^(password|passwd|pwd|secret|api_key|token|access_token)$", _name(x).split(".")[-1], re.I) for x in ast.walk(a) if isinstance(x, (ast.Name, ast.Attribute))):
                look.add("logged-secret", path, n.lineno)


def _lines(look: _Look, path: str, text: str) -> None:
    """Checks made line by line, for JavaScript, web pages and settings."""
    script = path.endswith((".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".vue", ".svelte", ".html", ".htm"))
    page = path.endswith((".html", ".htm", ".jinja", ".jinja2", ".j2"))
    for n, line in enumerate(text.split("\n"), 1):
        if _KEYS.search(line):
            look.add("secret-in-code", path, n)
        if len(line) > 1000:  # packed code tells nothing a person could act on
            continue
        bare = line.lstrip()
        if bare.startswith(("//", "*", "/*", "<!--")):
            continue
        if page and re.search(r"\{\{[^}]*\|\s*safe\b", line):
            look.add("unescaped", path, n)
        if page and (m := re.search(r"<script\b[^>]*\bsrc\s*=\s*[\"'](?:https?:)?//(?!localhost|127\.)[^>]*>", line)) and "integrity=" not in m[0]:
            look.add("outside-script", path, n)
        if path.endswith(".py"):
            if re.search(r"Access-Control-Allow-Origin[\"']\s*[\]:,=]+\s*[\"']\*", line):
                look.add("cors", path, n)
            if re.search(r"SESSION_COOKIE_(SECURE|HTTPONLY)[\"'\]]*\s*[=:]\s*False", line):
                look.add("cookie", path, n)
            if re.search(r"(DEBUG[\"'\]]*\s*=\s*True\b)", line) and re.search(r"config|^DEBUG", bare):
                look.add("debug", path, n)
            if getattr(look, "seen_random", False) and re.search(r"(token|secret|password|otp|session|nonce|salt|api_?key)\w*\s*=.*\brandom\.", line, re.I):
                look.add("guessable", path, n)
        if not script:
            continue
        hole = re.search(r"(?:\.(?:inner|outer)HTML\s*\+?=|insertAdjacentHTML\s*\([^,]*,|document\.write(?:ln)?\s*\()(.*)", line)
        if hole and re.search(r"\$\{|[\"'`]\s*\+\s*[A-Za-z_]|\+\s*[\"'`]|^\s*[A-Za-z_][\w.\[\]]*\s*;?\s*$", hole[1]) and not re.search(r"\b(esc|escape\w*|sanitize\w*|DOMPurify|encode\w*|rich)\b", hole[1], re.I):
            look.add("unescaped", path, n)
        if re.search(r"dangerouslySetInnerHTML|\bv-html\s*=", line):
            look.add("unescaped", path, n)
        if re.search(r"(?<![\w.$])eval\s*\(\s*[^\"'`)\s]|new\s+Function\s*\([^)]*[A-Za-z_$][\w$]*\s*[,)+]", line):
            look.add("eval", path, n)
        if re.search(r"[\"'`]\s*(SELECT\b[^\"'`]*\bFROM|INSERT\s+INTO|UPDATE\s+\w+\s+SET|DELETE\s+FROM)\b.*(\$\{|[\"'`]\s*\+\s*[A-Za-z_])", line):
            if re.search(r"\.(query|execute|exec|prepare|all|run|raw)\s*\(", line):
                look.add("sql", path, n)
        if re.search(r"rejectUnauthorized\s*:\s*false", line):
            look.add("no-certificate", path, n)
        if re.search(r"\b(exec|execSync)\s*\(\s*(`[^`]*\$\{|[\"'][^\"']*[\"']\s*\+)", line):
            look.add("shell", path, n)
        if re.search(r"(token|secret|password|otp|sessionid|nonce|api_?key)\w*\s*[=:].*Math\.random", line, re.I):
            look.add("guessable", path, n)
        if re.search(r"origin\s*:\s*[\"']\*[\"']|Access-Control-Allow-Origin[\"']\s*,\s*[\"']\*|\bcors\(\s*\)", line):
            look.add("cors", path, n)
        if re.search(r"httpOnly\s*:\s*false|secure\s*:\s*false.*cookie|cookie.*secure\s*:\s*false", line, re.I):
            look.add("cookie", path, n)
        if re.search(r"catch\s*(\([^)]*\))?\s*\{\s*\}", line):
            look.add("ignored-error", path, n)
        if re.search(r"console\.\w+\([^)\"'`]*\b(password|passwd|apiKey|accessToken|secret)\b", line):
            look.add("logged-secret", path, n)
        if (m := re.search(r"\b(\w*(?:secret|password|api_?key|access_?key|auth_?token|private_?key)\w*)[\"']?\s*[=:]\s*([\"'])([^\"']{6,})\2", line, re.I)) and not re.search(r"[=!]=", line) and not re.search(r"\?\s*[\"']?$", line[:m.start()]):
            _secret(look, path, n, m[1], m[3])


def _packages(look: _Look, texts: dict[str, str], files: list[str]) -> None:
    locked = any(basename(f) in ("uv.lock", "poetry.lock", "Pipfile.lock", "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "bun.lockb") for f in files)
    for path, text in texts.items():
        if re.fullmatch(r"requirements[\w.-]*\.txt", basename(path)) and not locked and not re.search(r"dev|test|doc", basename(path)):
            for n, line in enumerate(text.split("\n"), 1):
                word = line.split("#")[0].strip()
                if word and not word.startswith("-") and "==" not in word and "@" not in word:
                    look.add("unpinned", path, n)
        elif basename(path) == "package.json" and not locked:
            try:
                needed = json.loads(text).get("dependencies", {})
            except (ValueError, AttributeError):
                continue
            for name, version in needed.items() if isinstance(needed, dict) else ():
                if not re.fullmatch(r"\d+\.\d+\.\d+[\w.+-]*", str(version)):
                    look.add("unpinned", path, next((n for n, line in enumerate(text.split("\n"), 1) if f'"{name}"' in line), 1))


def check(files: list[str], texts: dict[str, str], tracked: set[str]) -> list[tuple[str, str, int]]:
    """Every finding as (rule, file, line), the most serious first. `tracked` are the files git holds."""
    look = _Look()
    own = {p: t for p, t in texts.items() if not _SIDE.search(p) and not re.search(r"\.(md|rst|txt|lock|svg|json|csv)$", p)}
    app: dict[str, list] = {"open": [], "login": []}
    for path, text in own.items():
        if path.endswith(".py"):
            _python(look, path, text, app)
        _lines(look, path, text)
    everything = "\n".join(t for p, t in own.items() if p.endswith(".py"))

    # Where nobody can sign in at all, that is one thing to say about the app, not one for every action.
    signs_in = bool(re.search(r"@[\w.]*(login_required|jwt_required|requires?_(auth|login)|admin_required|token_required)\b|\bcurrent_user\b|\blogin_user\(|session\[[\"']\w*(user|uid|auth)", everything))
    for path, line in app["open"]:
        look.add("open-action" if signs_in else "no-sign-in", path, line)
    if re.search(r"\bFlask\(", everything) and not re.search(r"CSRFProtect|csrf_token|flask_wtf|FlaskForm|SameSite|SAMESITE|X-CSRF", "\n".join(own.values())):
        for path, text in own.items():
            if path.endswith((".html", ".htm", ".jinja", ".jinja2", ".j2")):
                for m in re.finditer(r"<form\b[^>]*method\s*=\s*[\"']?post", text, re.I):
                    look.add("no-csrf", path, text.count("\n", 0, m.start()) + 1)
    if app["login"]:
        if not re.search(r"flask_limiter|Limiter\(|rate_?limit|ratelimit|failed_attempts|lockout", everything, re.I):
            look.add("no-limit", *app["login"][0])
        if not re.search(r"\blogging\.|getLogger|\.logger\b|loguru|structlog", everything):
            look.add("no-log", *app["login"][0])

    _packages(look, {p: t for p, t in texts.items() if not _SIDE.search(p)}, files)

    for path in files:
        if path in tracked and re.search(r"(^|/)(\.env|[^/]*\.env|\.npmrc|\.pypirc|\.htpasswd|id_rsa|id_ed25519|credentials(\.json)?|[^/]*\.(pem|p12|pfx|keystore|tfvars|tfstate))$", path) \
                and not re.search(r"(example|sample|template)", path, re.I) and not _SIDE.search(path):
            look.add("secret-in-git", path, 0)

    return sorted(look.found, key=lambda f: (RULES[f[0]][1], RULES[f[0]][0], f[1], f[2]))


def report(found: list[tuple[str, str, int]], at: dict[str, int]) -> dict:
    """What the page needs to show: the areas, the findings by their place in the parts, and the words for each rule."""
    kept, count = [], {}
    for rule, path, line in found:
        if path in at:
            count[rule] = count.get(rule, 0) + 1
            if count[rule] <= _EACH:
                kept.append([rule, at[path], line])
    return {"areas": AREAS, "rules": {r: RULES[r] for r in count}, "found": kept, "count": count}
