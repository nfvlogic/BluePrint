"""Turns small pieces of code into plain English: types, conditions and values.

`str | None` becomes "text or nothing", and `not name` becomes "`name` is empty or not set". Code without a simple
wording is quoted as it is. An empty answer means that a few words can't say it truthfully.
"""

from __future__ import annotations

import re
from functools import lru_cache

from .known import MEANS, TYPES

_LONGEST = 64  # quoting a longer piece of code inside a sentence helps nobody
_NOTHING = {"None", "nil", "null", "undefined", "NULL", "nullptr", "void 0"}
# Written so that each character is looked at once: large JavaScript files made the shorter pattern take minutes.
_QUOTED = re.compile(r""""[^"\\]*(?:\\.[^"\\]*)*"|'[^'\\]*(?:\\.[^'\\]*)*'|`[^`\\]*(?:\\.[^`\\]*)*`""", re.S)
_WRAPPERS = set("Annotated ClassVar Final Required NotRequired ReadOnly Box Rc Arc Ref Awaitable Promise Future Task ValueTask Readonly Partial Required NonNullable".split())


@lru_cache(maxsize=65536)  # the same short pieces of code are asked about again and again
def mask(text: str) -> str:
    """Blank out quoted text, so its brackets and words don't count. Positions stay the same."""
    return _QUOTED.sub(lambda m: '"' + "_" * (len(m[0]) - 2) + '"', text)


@lru_cache(maxsize=65536)
def quoted(code: str) -> str:
    """Code inside a sentence, or nothing when it is too long to read there."""
    code = re.sub(r"([(\[]) | ?,? (?=[)\]])", r"\1", " ".join(code.split())).replace("`", "'")
    return f"`{code}`" if 0 < len(code) <= _LONGEST else ""


def split(text: str, mark: str, angles: bool = False) -> list[str]:
    """Cut at every mark that isn't inside quotes or brackets."""
    pieces, depth, last = [], 0, 0
    opens, closes = (r"[(\[{<]", r"[)\]}>]") if angles else (r"[(\[{]", r"[)\]}]")
    for m in re.finditer(rf"=>|->|(?P<open>{opens})|(?P<close>{closes})|(?P<mark>{mark})", mask(text)):
        depth += bool(m["open"]) - bool(m["close"])
        if m["mark"] and not depth:
            pieces.append(text[last:m.start()].strip())
            last = m.end()
    return [*pieces, text[last:].strip()]


def whole(text: str) -> bool:
    """Is everything inside one pair of brackets, as in `(a or b)` but not in `(a) or (b)`?"""
    depth = 0
    for i, char in enumerate(mask(text)):
        depth += (char in "([{") - (char in ")]}")
        if not depth:
            return i > 0 and i == len(text) - 1
    return False


def joined(words: list[str], last: str = "or") -> str:
    words = list(dict.fromkeys(w for w in words if w))
    return f"{', '.join(words[:-1])} {last} {words[-1]}" if len(words) > 1 else "".join(words)


# --- types ------------------------------------------------------------------------------------


def without_nothing(text: str) -> str:
    """The type of a value that can be left out, without the part that says so."""
    text = re.sub(r"\s*\|\s*None\b|\bNone\s*\|\s*", "", text)
    return m[1] if (m := re.fullmatch(r"(?:\w+\.)?Optional\[(.*)\]", text, re.S)) else text


def kind(text: str, many: bool = False) -> str:
    """What sort of value a type stands for."""
    text = " ".join(text.split())
    if len(text) > 1 and text[0] == text[-1] and text[0] in "\"'":
        text = text[1:-1]  # Python may write a type as text
    if re.fullmatch(r"(?:const )?char ?(?:const ?)?\*", text):
        return TYPES["str"][many]
    text = re.sub(r"^(?:(?:const|final|mut|readonly|ref|out|in|volatile|unsigned|struct|dyn|impl|inout|public|private|protected|static|async|virtual|override|<-|chan)\b\s*|@\w+\s+|&(?:'\w+\s+)?|\*+(?=\w))+", "", text)
    text = re.sub(r"[\s&*!=]+$", "", text) or text
    if whole(text) and text[0] == "(":
        return kind(text[1:-1], many) if len(split(text[1:-1], ",", True)) == 1 else TYPES["tuple"][many]
    text = re.sub(r"^import\([^)]*\)\.", "", text)
    if "=>" in text or re.match(r"(?:func|fn)\b\s*\(", text):
        return TYPES["Callable"][many]
    options = split(text, r"\|", True)
    if len(options) > 1:
        return _any([o for o in options if o], many)
    if text[:1] == "?" or text[-1:] == "?":
        return joined([kind(text.strip("?"), many), "nothing"])
    if text.startswith("..."):
        return f"any number of {kind(text[3:], True)}".removesuffix(" of any kind")
    if text.startswith("map["):
        return TYPES["dict"][many]
    if text == "[]byte":
        return TYPES["bytes"][many]
    if listed := re.fullmatch(r"\[\w*\](.+)|(.+)\[\]|\[([^\]:;]+)(?:;[^\]]*)?\]", text):
        return _list(next(filter(None, listed.groups())), many)
    m = re.match(r"([\w.:$\\]+|interface\{\}|\*)\s*(?:[\[<(](.*)[\]>)])?$", text)
    if not m:
        return quoted(text) if len(text) < 40 else ""
    base, inner = re.split(r"[.:\\]+", m[1])[-1], split(m[2], ",", True) if m[2] else []
    if base in _WRAPPERS and inner:
        return kind(inner[0], many)
    if base == "Coroutine" and len(inner) == 3:
        return kind(inner[2], many)
    if base in ("Optional", "Option") and inner:
        return _any([inner[0], "None"], many)
    if base == "Union":
        return _any(inner, many)
    if base == "Literal":
        return joined([quoted(i) for i in inner]) if len(inner) < 5 else "one of a few fixed values"
    if base == "Result" and inner:
        return f"{kind(inner[0], many)}, or an error"
    if base in ("type", "Type") and inner:
        return f"the class {quoted(inner[0])}"
    if TYPES.get(base) == TYPES["list"] and inner:
        return _list(inner[0], many)
    if known := TYPES.get(base):
        return known[many].replace("{name}", base)
    if len(base) < 3 or base.startswith("T_") or base.endswith(("_co", "_contra")) or re.fullmatch(r"_?[A-Z][a-z]*T|Self|this", base):
        return ""  # a stand-in for some other type
    return f"`{base}` objects" if many else f"{'an' if base[0] in 'AEIOUaeio' else 'a'} `{base}`"


def _any(options: list[str], many: bool) -> str:
    """One of several types. "nothing" reads best at the end."""
    options = [o for option in options for o in (split(option[option.index("[") + 1:-1], ",", True) if re.match(r"(?:\w+\.)?Union\[", option) else [option])]
    words = [kind(o, many) for o in options]
    return joined(sorted(words, key=lambda w: w == "nothing")) if all(words) else ""


def _list(item: str, many: bool) -> str:
    inside = kind(item, True)
    return f"{'lists' if many else 'a list'} of {inside}" if inside and inside not in ("nothing", "values of any kind") else TYPES["list"][many]


# --- conditions -------------------------------------------------------------------------------


def together(parts: list[str], word: str) -> str:
    """Join conditions without repeating what they share: "`x` is nothing or text", "`a` and `b` are set"."""
    parts = list(dict.fromkeys(parts))
    if word == "and":  # leave out what a longer part already says
        parts = [p for p in parts if not any(q.startswith(p + " and ") or q.endswith(" and " + p) for q in parts)]
    subject = re.match(r"`[^`]+` is ", parts[0]) if len(parts) > 1 else None
    if subject and all(p.startswith(subject[0]) and not re.search(r"` (?:is|are|has) ", p[len(subject[0]):]) for p in parts):
        rest = sorted((p.removeprefix(subject[0]) for p in parts), key=lambda p: p.startswith("not "))  # "is `a` or not text", because "is not text or `a`" says something else
        return subject[0] + joined(rest, word)
    ends = {m[2] if (m := re.fullmatch(r"(`[^`]+`)( is (?:set|empty or not set|empty|nothing))", p)) else "" for p in parts}
    if len(parts) > 1 and len(ends) == 1 and (end := ends.pop()):
        return joined([re.match(r"`[^`]+`", p)[0] for p in parts], word) + (end if word == "or" else end.replace(" is ", " are ", 1))
    return joined(parts, word)


def mixed(words: str, joiner: str) -> bool:
    """Would joining these words with "and" (or "or") put both in one sentence, so that it can be read two ways?"""
    return (" or " if joiner == "and" else " and ") in re.sub(r"`[^`]*`|empty or not", "", words)


def when(given: list[str]) -> str | None:
    """Conditions inside conditions. None when they are too tangled to say."""
    if not all(given):
        return None
    words = together(given, "and") if given else ""
    return words if len(given) < 3 and len(words) < 150 and not (len(given) > 1 and any(mixed(g, "and") for g in given)) else None


def condition(text: str, strict: bool = False, no: bool = False) -> str:
    """When something happens, as it follows the word "if". `strict` languages only test for true and false."""
    text = " ".join(text.split())
    while whole(text) and text[0] == "(":
        text = text[1:-1].strip()
    either, both = split(text, r"\|\||\bor\b"), split(text, r"&&|\band\b")
    raw = quoted(text)
    as_it_is = "" if ":=" in text or no and len(text) > 44 else raw and (f"{raw} is false" if no else raw)
    if len(either) > 1 or len(both) > 1:
        parts = [condition(p, strict) for p in (either if len(either) > 1 else both)]
        word = "or" if len(either) > 1 else "and"
        if no or len(either) > 1 and len(both) > 1 or len(parts) > 3 or not all(parts) or any(mixed(p, word) for p in parts):
            return as_it_is
        return together([f"{p} is true" if re.fullmatch(r"`[^`]*\)`", p) else p for p in parts], word)
    if means := next((words for name, words in MEANS.items() if text.endswith(name) and re.fullmatch(r"[\w.]+(?:\(\))?", text)), ""):
        return means.split(" | ")[no]
    if m := re.match(r"(?:not\b\s*|!(?!=)\s*)(.+)$", text):
        return condition(m[1], strict, not no)
    sides = split(text, r"\s(?:is not|is|not in|in|instanceof)\s|[!=]==?")
    if len(sides) == 2 and all(sides):
        a, b = sides
        sign = text[len(a):len(text) - len(b)].strip()
        no ^= "!" in sign or "not" in sign
        be, left, right = "is not" if no else "is", quoted(a), quoted(b)
        if not left or not right:
            return ""
        if a == b and "=" in sign:  # only a broken number is different from itself
            return f"{left} is {'not ' if no else ''}a number"
        if b in _NOTHING:
            if re.fullmatch(r"err(?:or)?", a):
                return "something goes wrong" if no else "nothing goes wrong"
            return f"{left} has a value" if no else f"{left} is nothing"
        if a.startswith("typeof "):
            return f"{quoted(a[7:])} {be} {kind(b.strip(chr(34) + chr(39)))}"
        if sign == "instanceof":
            return f"{left} {be} {kind(b)}"
        if sign.endswith("in"):
            return f"{left} {be} in {right}"
        if b == "0" and (size := re.fullmatch(r"len\((.+)\)|(.+)\.(?:length|size)(?:\(\))?", a)):
            return f"{quoted(size[1] or size[2])} {be} empty"
        return f"{left} {be} {right}"
    if call := re.fullmatch(r"([\w.$]+)\((.*)\)", text):
        given = split(call[2], ",")
        if call[1] == "isinstance" and len(given) == 2:
            types = split(given[1][1:-1], ",") if whole(given[1]) else [given[1]]
            words = [kind(t) for t in types if t]
            return f"{quoted(given[0])} {'is not' if no else 'is'} {joined(words)}" if all(words) and len(words) < 5 else as_it_is
        if call[1] in ("callable", "Array.isArray", "is_array") and len(given) == 1:
            return f"{quoted(given[0])} {'is not' if no else 'is'} {'a function' if call[1] == 'callable' else 'a list'}"
        if call[1] == "hasattr" and len(given) == 2 and given[1][:1] in "\"'":
            return f"{quoted(given[0])} has {'no' if no else 'a'} `{given[1][1:-1]}`"
        if (m := re.fullmatch(r"(.+)\.(starts|ends)_?[wW]ith", call[1])) and len(given) == 1:
            return f"{quoted(m[1])} {f'does not {m[2][:-1]}' if no else m[2]} with {quoted(given[0])}"
        return as_it_is
    if re.fullmatch(r"[\w$@.]+(?:\[[^\]]+\][\w$.]*)*\??", text) and raw:
        if strict or re.match(r"_*(?:is|has|can|should|was)(?:_|[A-Z])", text.split(".")[-1]):
            return f"{raw} is {'false' if no else 'true'}"
        return f"{raw} is {'empty or not set' if no else 'set'}"
    return as_it_is


# --- values -----------------------------------------------------------------------------------


def value(text: str, same: set[str] | frozenset[str] = frozenset()) -> str:
    """What is handed back. `same` holds the names that still mean what the function was given."""
    text = re.sub(r"^await\s+", "", " ".join(text.split()))
    while whole(text) and text[0] == "(" and len(split(text[1:-1], ",")) == 1 and text != "()":
        text = text[1:-1].strip()
    if not text or text in _NOTHING:
        return "nothing"
    if text in ("self", "this"):
        return f"itself (`{text}`), so more calls can follow"
    if text in same:
        return f"`{text}` unchanged"
    if re.match(r"(?:async\s+)?(?:function\b|func\s*\(|lambda\b|(?:\([^()]*\)|[\w$]+)\s*=>)", text):
        return "a new function"
    if short := quoted(text):
        return short
    if (call := re.match(r"(?:new\s+)?([\w.$]+)(?=\()", text)) and whole(text[call.end():]) and quoted(call[1]):
        return f"what `{call[1]}(…)` gives back"
    if whole(text) or re.match(r"[\w.&]+\{", text) and text[-1] == "}":
        return {"{": "a group of named values", "[": "a list", "(": "a group of values"}.get(text[0], "a group of named values")
    return "text" if re.fullmatch(r'[a-z]{0,2}"_*"', mask(text)) else ""
