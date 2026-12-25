"""Explains JavaScript, TypeScript, Go, web pages and SQL line by line, by pattern. See `lines.py` for Python."""

from __future__ import annotations

import re

from .behavior import _message
from .generic import JS, Source
from .known import ACTIONS, ANSWERS, EVENTS, PACKAGES, RESULTS, RESULTS_JS, TAGS
from .lines import asks, known, plain, ran, takes, tested, told, waiting
from .phrases import condition, joined, kind, mask, quoted, split, whole

_ALL = {k: v for k, v in RESULTS.items() if k not in (".format", ".encode", ".decode", ".index", ".count/1", ".read/0", ".get/2", "open", "input", "type/1")} | RESULTS_JS
_GOES_ON = re.compile(r"(?:=>|[=+\-*/%&|?:,.<(\[]|\b(?:return|typeof|new|in|of|await))$")
_NAME = r"[A-Za-z_$][\w$]*"
_TOO_LONG = 800  # characters
_FUNCTION = re.compile(rf"(?:async\s+)?(?:func(?:tion\b\s*\*?\s*(?:{_NAME})?)?\s*(\()|(\()(?=[^()]*(?:\([^()]*\)[^()]*)*\)\s*(?::[^=\n]+)?=>)|({_NAME})\s*=>)")


class BraceLines:
    """One file of a language that keeps its blocks in { }."""

    def __init__(self, source: Source):
        self.text, self.code, self.pairs, self.go = source.text, source.code, source.pairs, source.path.endswith(".go")
        self.says: dict[int, str] = {}
        opened: list[int] = []  # the brackets that are open at the start of each line
        marks = sorted([*self.pairs, *self.pairs.values()])
        at = 0
        for number, start in enumerate(source.starts, 1):
            while at < len(marks) and marks[at] < start:
                if marks[at] in self.pairs:
                    opened.append(marks[at])
                elif opened:
                    opened = [o for o in opened if self.pairs[o] > marks[at]]
                at += 1
            end = source.starts[number] - 1 if number < len(source.starts) else len(self.code)
            begin = start + len(self.code[start:end]) - len(self.code[start:end].lstrip())
            if begin >= end:
                continue
            words = self.line(begin, end, opened[-1] if opened else -1)
            steps, stop = [told(words)] if words else [], self.stop(begin)
            while steps and len(steps) < 4 and steps[-1][-1] != ":" and stop < end and self.code[stop] == ";" and (more := re.compile(r"\s*(?=[\w$])").match(self.code, stop + 1, end)):  # several steps on one line
                steps.append(told(self.statement(more.end()) or "") or "…")
                stop = self.stop(more.end())
            if steps:
                self.says[number] = " ".join(steps).replace(". …", "").replace(" …", "")

    # --- pieces of text -----------------------------------------------------------------------

    def stop(self, at: int) -> int:
        """Where the statement that starts here ends."""
        code, i = self.code, at
        while i < len(code):
            if code[i] in "([{" and i in self.pairs:
                i = self.pairs[i]
            elif code[i] in ";})]" or code[i] == "\n" and not _GOES_ON.search(code[max(at, i - 40):i].rstrip()) and not re.match(r"\s*(?:\.(?!\.)|[?:+](?!\+)|&&|\|\|)", code[i:i + 80]):
                break
            i += 1
        return i

    def args(self, opened: int) -> list[str]:
        return [a for a in split(self.text[opened + 1:self.pairs.get(opened, opened + 1)], ",") if a]

    def names(self, opened: int) -> list[str]:
        """What a function takes."""
        found = []
        for piece in split(re.sub(r"/\*.*?\*/|//[^\n]*", "", self.text[opened + 1:self.pairs.get(opened, opened + 1)], flags=re.S), ",", True):
            if picked := re.match(r"\{([^{}]*)\}", piece.strip()):
                found += re.findall(rf"(?:^|,)\s*({_NAME})", picked[1])
            elif m := re.match(rf"\s*(?:(?:public|private|readonly)\s+)*(\.\.\.)?({_NAME})", piece):
                found.append(f"any number of values (`{m[2]}`)" if m[1] else m[2])
        return found

    def call(self, text: str) -> tuple[str, str, list[str]] | None:
        """`a.b(c)` as (its whole name, what stands before the last dot, its inputs)."""
        hidden = mask(text)
        if hidden[-1:] != ")":
            return None
        depth = 0
        for i in range(len(hidden) - 1, -1, -1):
            depth += (hidden[i] in ")]}") - (hidden[i] in "([{")
            if not depth:
                break
        name = text[:i].strip()
        if not name or not re.search(r"[\w$]$", name) or len(split(name, r"\s")) > 1:
            return None
        of = re.sub(rf"\??\.{_NAME}$", "", name) if re.search(rf"\.{_NAME}$", name) else ""
        clear = re.fullmatch(rf"{_NAME}(?:\??\.{_NAME})*", name)
        return name.replace("?.", ".") if clear else "." + name.rpartition(".")[2], of, [a for a in split(text[i + 1:-1], ",") if a]

    def noun(self, text: str) -> str:
        """What a value is. Nothing when it has to be run to know."""
        if len(text) > _TOO_LONG:  # a whole table of game levels, say: no few words would tell it, and reading it is slow
            start = re.sub(r"^\s*(?:await\s+)?", "", text[:40])[:1]
            return {"[": "a list of values", "{": "an object with named values"}.get(start, "")
        text = re.sub(r"\s+", " ", text).strip().rstrip(";")
        text = re.sub(r"^await\s+", "", text)
        while whole(text) and text[0] == "(":
            text = text[1:-1].strip()
        short = quoted(text)
        if text in ("null", "undefined", "nil", ""):
            return "nothing"
        if text in ("[]", "{}", "''", '""', "``"):
            return {"[": "an empty list", "{": "an empty object"}.get(text[0], "an empty text")
        if re.fullmatch(r"\"_*\"", mask(text)):
            return f"the text {short}" + (", with its values filled in" if "${" in text else "") if short else "a longer text"
        if m := _FUNCTION.match(text):
            return takes(self.taken(text, m), "a small function")
        choice = split(text, r"\?(?![.?])")
        if len(choice) == 2 and len(ways := split(choice[1], ":")) == 2:
            a, b, test = self.some(ways[0]), self.some(ways[1]), asks(choice[0], self.go)
            return f"{a}{',' if ', ' in a else ''} if {test}, otherwise {b}" if a and b and test else ""
        either = split(text, r"\|\||\?\?")
        if len(either) > 1 and not self.go and not re.search(r"[=!<>]=|[<>]|&&|^!", mask(either[0])):
            *first, last = ways = [self.some(e) for e in either]
            return f"{joined(first, 'or')}{', whichever is set first' * (len(first) > 1)}, or {last} if {'none is set' if len(first) > 1 else 'that is empty'}" if all(ways) and len(set(ways)) == len(ways) else ""
        if len(split(text, r"&&|\|\||[!=]==?")) > 1 or re.match(r"!(?!=)", text):
            test = asks(text, self.go)
            return f"whether {test}" if test and "&&" not in test else ""
        if m := re.match(rf"new\s+([\w$.]+)", text):
            given = [plain(a) for a in split(text[m.end():].strip()[1:-1], ",") if a]
            if said := known(_ALL, m[1], "", given):
                return said
            return f"a new `{m[1]}`" + (f", made with {joined(given, 'and')}" if 0 < len(given) < 4 and all(given) and sum(map(len, given)) < 70 else "")
        if m := re.match(r"&?([\w.]+)\{", text) if self.go else None:
            return f"a new `{m[1]}`"
        if found := self.call(text):
            name, of, args = found
            if self.go and name == "make" and args:
                return f"an empty {'dictionary' if args[0].startswith('map') else 'list' if args[0].startswith('[') else 'channel, which passes values between jobs'}"
            return known(_ALL, name, of, args)
        if whole(text) and text[0] in "[{" and not short:
            return "a list of values" if text[0] == "[" else "an object with named values"
        return short

    def some(self, text: str) -> str:
        """The same, when saying that it is the result of a call is good enough."""
        return self.noun(text) or (f"what `{found[0]}(…)` gives back" if (found := self.call(re.sub(r"\s+", " ", text).strip())) and found[0][0] != "." else "")

    def taken(self, text: str, m: re.Match) -> list[str]:
        """What a small function written inside a value takes."""
        at = m.end() - 1 if m[1] else m.start(2)
        if m[3]:
            return [m[3]]
        depth, i = 0, at
        for i in range(at, len(text)):
            depth += (text[i] in "([{") - (text[i] in ")]}")
            if not depth:
                break
        return [f"any number of values (`{p[3:]}`)" if p.startswith("...") else re.match(r"[\w$]*", p)[0] or "an object" for p in split(text[at + 1:i], ",") if p]

    def run(self, text: str) -> str:
        """What a call does, when that is all there is to say about it."""
        text = re.sub(r"\s+", " ", text).strip().rstrip(";")
        waits = text.startswith("await ")
        found = self.call(text.removeprefix("await ").strip())
        if not found:
            return ""
        name, of, args = found
        does = known(ACTIONS, name, of, args) or ran(name if name[:1] != "." else of + name, [a if not _FUNCTION.match(a) else "" for a in args])
        return waiting(does) if waits else does

    # --- lines --------------------------------------------------------------------------------

    def line(self, at: int, end: int, inside: int) -> str:
        code, text = self.code, self.text
        before = code[max(0, at - 300):at].rstrip()
        holder = code[inside] if inside >= 0 else ""
        lead = code[max(0, inside - 200):inside].rstrip() if inside >= 0 else ""
        if m := re.compile(rf"\.(then|catch|finally|map|filter|forEach|expect)\(").match(code, at):
            return self.link(m[1], m.end() - 1)
        if holder in ("(", "["):
            return self.brought(text[at:end]) if self.go and re.search(r"\bimport$", lead) else ""
        if holder == "{" and self.go and re.search(r"\bstruct$", lead):
            m = re.match(r"(\w+)\s+([^`/]+)", text[at:end])
            sort = kind(m[2]) if m else ""
            return f"Each one has `{m[1]}`: {sort}" if sort else ""
        if holder == "{" and (re.search(r"(?:[=(,:\[?]|\breturn|=>\s*\()$", lead) or self.go and re.search(r"[\w\])}]\{$", code[max(0, inside - 80):inside + 1]) and not re.search(r"\b(?:func|if|for|switch|select|else|interface|struct)\b[^\n]*$", lead)):
            m = re.compile(r"([\w$]+|[\"'][^\"'\n]*[\"'])\s*:\s*").match(text, at)
            if not m or before[-1:] not in "{,":
                return ""
            value = text[m.end():self.after(m.end())]
            if f := _FUNCTION.match(value):
                return f"`{m[1].strip(chr(34) + chr(39))}`: {takes(self.taken(value, f))}"
            gives = self.noun(value)
            return f"`{m[1].strip(chr(34) + chr(39))}`: {gives}" if gives and gives != quoted(value) and not gives.startswith("the text") else ""
        if _GOES_ON.search(before) and not before.endswith((":", "*/")) or re.match(r"[.?:&|+,]", code[at:at + 1]):
            return ""
        closing = re.compile(r"\}\s*(?=else\b|catch\b|finally\b)").match(code, at)
        return self.statement(closing.end() if closing else at, lead)

    def after(self, at: int) -> int:
        """The end of one entry of an object."""
        while at < len(self.code) and self.code[at] not in ",})]":
            at = self.pairs.get(at, at) + 1
        return at

    def link(self, name: str, opened: int) -> str:
        """A step of a chain that stands on its own line: `.then(…)`."""
        args = self.args(opened)
        each = {"then": "When that is done:", "catch": "If that goes wrong:", "finally": "In the end, whatever happened:", "map": "Turns each one into something new:",
                "filter": "Keeps only the ones that pass this test:", "forEach": "For each one:"}
        return each.get(name) or (f"The answer should have {joined([plain(a) for a in args], 'and')}" if args and all(map(plain, args)) and not _FUNCTION.match(args[-1]) else "")

    def brought(self, text: str) -> str:
        m = re.match(r"(?:(\w+)\s+)?\"([^\"]+)\"", text)
        return f"Brings in `{m[2]}`" + (f", called `{m[1]}` here" if m[1] and m[1] != "_" else "") + (f": {PACKAGES[m[2]]}" if m[2] in PACKAGES else "") if m else ""

    def statement(self, at: int, lead: str = "") -> str:
        code, text = self.code, self.text
        m = re.compile(r"(else\s+if|if|else|for|while|switch|case|default|do|try|catch|finally|return|throw|break|continue|defer|go|select|fallthrough)\b").match(code, at)
        if m and not re.match(r"\s*[=.:](?!=)", code[m.end():m.end() + 9]) or m and m[1] == "default":
            return self.keyword(re.sub(r"\s+", " ", m[1]), m.end(), at)
        stop = self.stop(at)
        words = re.sub(r"\s+", " ", text[at:stop]).strip()
        if re.fullmatch(r"([\"'])use strict\1", words):
            return "Turns on stricter rules, so that mistakes show up"
        if said := self.starts(at, stop, words, lead):
            return said
        return self.stored(at, stop) or self.called(at, stop, words)

    def keyword(self, word: str, at: int, begin: int) -> str:
        code, text = self.code, self.text
        rest = at + len(code[at:]) - len(code[at:].lstrip())
        paren = rest if code[rest:rest + 1] == "(" and not self.go else -1
        if word in ("if", "else if"):
            lead = "If" if word == "if" else "Otherwise, if"
            first = ""
            if paren < 0:
                brace = self.brace(rest)
                pieces = split(text[rest:brace], ";")
                first, test, close = pieces[0] if len(pieces) > 1 else "", pieces[-1], brace
            else:
                close = self.pairs.get(paren, paren)
                test, close = text[paren + 1:close], close + 1
            said = asks(test, self.go) or tested(quoted(test))
            told_ = f"{lead} {said}:" if said else f"{lead} this is true:"
            if first and (m := re.match(r"([\w, ]+?)\s*:?=\s*(.+)", first, re.S)):
                gives = self.noun(m[2])
                told_ = f"Sets `{m[1]}` to {gives}. {told_}" if gives else f"{told(self.run(m[2]) or 'works out a value')[:-1]} and keeps the result as `{m[1]}`. {told_}"
            follows = re.compile(r"[ \t]*(?=[^\s{])").match(code, close)
            does = self.statement(follows.end()) if follows and paren >= 0 else ""
            return f"{told_[:-1]}, {does[:1].lower()}{does[1:]}" if does else told_
        if word == "else":
            follows = re.compile(r"[ \t]*(?=[^\s{])").match(code, at)
            does = self.statement(follows.end()) if follows else ""
            return f"Otherwise, {does[:1].lower()}{does[1:]}" if does else "Otherwise:"
        if word == "for":
            inside = text[paren + 1:self.pairs.get(paren, paren)] if paren >= 0 else text[rest:self.brace(rest)].strip()
            if m := re.fullmatch(r"(?:const |let |var )?(.+?)\s+(of|in)\s+(.+)", inside.strip(), re.S):
                return f"For each {quoted(m[1])}{' (a name)' if m[2] == 'in' else ''} in {self.noun(m[3]) or 'this series'}:" if quoted(m[1]) else ""
            if m := re.fullmatch(r"(?:(.+?)\s*:?=\s*)?range\s+(.+)", inside, re.S):
                names = [n.strip() for n in (m[1] or "").split(",")]
                over = self.noun(m[2]) or "this series"
                if len(names) == 2 and names[1] != "_":
                    return f"For each `{names[1]}` in {over}" + (":" if names[0] == "_" else f", with its place or name as `{names[0]}`:")
                return f"For each place or name in {over}{f', called `{names[0]}`' if names[0] not in ('', '_') else ''}:"
            pieces = split(inside, ";")
            if len(pieces) == 3:
                counted, test = re.match(rf"(?:let |var |const )?({_NAME})", pieces[0]), asks(pieces[1], self.go) or quoted(pieces[1])
                return (f"Counts with `{counted[1]}`" if counted else "Again and again") + (f", as long as {test}:" if test else ":")
            test = asks(inside, self.go) if inside else ""
            return f"Again and again, as long as {test}:" if test else "Again and again, until something stops it:"
        if word == "while":
            test = asks(text[paren + 1:self.pairs.get(paren, paren)], self.go) if paren >= 0 else ""
            return f"Again and again, as long as {test}:" if test else "Again and again:"
        if word == "switch":
            subject = quoted(text[rest:self.brace(rest)].strip("() ")) if paren < 0 else quoted(text[paren + 1:self.pairs.get(paren, paren)])
            return f"Depending on {subject}:" if subject else "Depending on what is true:"
        if word == "case":
            label = split(text[at:code.find("\n", at) if "\n" in code[at:] else len(code)], ":(?!=)")[0]
            pieces = [quoted(p) for p in split(label, ",")]
            tests = [asks(p, True) for p in split(label, ",")] if re.search(r"[=!<>]=|[<>]|&&", mask(label)) else []
            return f"If {joined(tests)}:" if tests and all(tests) else f"If it is {joined(pieces)}:" if all(pieces) else ""
        if word == "catch":
            name = quoted(text[paren + 1:self.pairs.get(paren, paren)]) if paren >= 0 else ""
            return "If anything goes wrong" + (f", called {name} here:" if name else ":")
        if word in ("defer", "go"):
            does = self.run(text[rest:self.stop(rest)]) if not code.startswith("func", rest) else "runs the lines inside"
            return ("When this function ends, " if word == "defer" else "At the same time as everything else, ") + (does or "does this")
        if word == "return":
            return self.returns(text[at:self.stop(at)])
        if word == "throw":
            made = text[at:self.stop(at)].strip()
            m = re.match(r"(?:new\s+)?([A-Z][\w$.]*)\((.*)\)$", made, re.S)
            first = re.match(r"\s*([\"'`])((?:\\.|(?!\1).)*)\1", m[2]) if m else None
            message = _message(re.sub(r"\$\{", "{", first[2])) if first else ""
            return f"Stops with the error `{m[1]}`" + (f": “{message}”" if message else "") if m else f"Passes on the error {quoted(made)}" if quoted(made) else "Stops with an error"
        return {"default": "In any other case:", "do": "Does this at least once:", "try": "Tries this, because it may go wrong:", "finally": "In the end, whatever happened:",
                "break": "Stops here and goes on after this block", "continue": "Goes on with the next one", "select": "Waits for whichever of these happens first:", "fallthrough": "Goes on with the next case too"}[word]

    def brace(self, at: int) -> int:
        """Where the block of a Go statement opens."""
        i = at
        while i < len(self.code) and self.code[i] != "\n":
            if self.code[i] == "{" and re.match(r"\{\s*(?://|\n|$)|\{[^}\n]*\}\s*\n", self.code[i:i + 200]):
                return i
            i = self.pairs.get(i, i) + 1
        return i

    def returns(self, text: str) -> str:
        text = text.strip()
        if not text:
            return "Stops here"
        for pattern, named, words in ANSWERS:
            if pattern.match(text):
                return self.answer(text) or words
        if self.go and len(pieces := split(text, ",")) > 1:
            nouns = [self.noun(p) for p in pieces]
            if pieces[-1] == "err":
                return "Passes the error on"
            if pieces[-1] == "nil" and all(nouns):
                return f"Gives back {joined(nouns[:-1], 'and')}, and no error"
            return f"Gives back {joined(nouns, 'and')}" if all(nouns) else f"Gives back {len(pieces)} values"
        if text in ("this", "self"):
            return "Gives back itself, so more calls can follow"
        gives = self.noun(text)
        if gives:
            return f"Gives back {gives}"
        does = self.run(text)
        return f"{does} and gives back the result" if does else "Works out a value and gives it back"

    def starts(self, at: int, stop: int, words: str, lead: str) -> str:
        """Lines that start something, or bring something in."""
        code, text = self.code, self.text
        if self.go:
            if m := re.compile(r"func\s*(?:\(\s*\w*\s*\*?(\w+)[^)]*\)\s*)?(\w+)(?:\[[^\]]*\])?\s*(\()").match(code, at):
                return takes(self.names(m.start(3)), f"Makes a function named `{m[2]}`" + (f", for every `{m[1]}`," if m[1] else "")).rstrip(",")
            if m := re.match(r"type (\w+)(?:\[[^\]]*\])? (struct|interface|func)?", words):
                return f"Makes `{m[1]}`, " + {"struct": "a kind of object, with these values:", "interface": "a list of what an object must be able to do:", "func": "a kind of function"}.get(m[2], f"another name for {quoted(words[m.end():]) or 'a type'}")
            if m := re.match(r"package (\w+)", words):
                return f"This file belongs to the package `{m[1]}`"
            if words.startswith("import"):
                return "Brings in:" if re.match(r"import\s*\(", words) else self.brought(words[6:].strip())
            return ""
        kinds = r"(?:export\s+)?(?:default\s+)?"
        if m := re.compile(rf"{kinds}(async\s+)?function\b\s*\*?\s*({_NAME})?\s*(\()").match(code, at):
            return takes(self.names(m.start(3)), "Makes a function" + (f" named `{m[2]}`" if m[2] else ""))
        if m := re.compile(rf"{kinds}class\s+({_NAME})(?:\s+extends\s+([\w$.]+))?").match(code, at):
            return f"Makes a class named `{m[1]}`: a plan for making objects" + (f". It builds on `{m[2]}`" if m[2] else "")
        if m := re.match(rf"{kinds}(interface|type|enum) ({_NAME})", words):
            return f"Makes `{m[2]}`, " + ("a list of fixed choices" if m[1] == "enum" else "which describes the shape of some data")
        if m := re.match(r"import (?:(.+?) from )?([\"'])(.+?)\2", words):
            names = re.findall(rf"({_NAME})(?: as {_NAME})?(?=\s*[,}}]|$)", m[1] or "")
            return f"Brings in {joined([f'`{n}`' for n in names[:5]], 'and')}{' and more' if len(names) > 5 else ''} from `{m[3]}`" if names else f"Brings in `{m[3]}`"
        if m := re.match(r"export \{(.*)\}|export default (.+)", words):
            return f"Lets other files use {quoted(m[2] or m[1].strip()) or 'this'}"
        if re.search(rf"\bclass\b[^{{}}]*$", lead) and (m := re.compile(rf"(?:(?:static|async|get|set|public|private|protected)\s+|\*\s*)*(#?{_NAME})\s*(\()").match(code, at)):
            names = self.names(m.start(2))
            return f"Sets up a new object of this class when one is made{takes(names, '').replace(' that', '. It', 1)}" if m[1] == "constructor" else takes(names, f"Makes a function named `{m[1]}`")
        return ""

    def comma(self, at: int, stop: int) -> int:
        """The next comma that is not inside brackets, or 0."""
        while at < stop:
            if self.code[at] == ",":
                return at
            at = self.pairs.get(at, at) + 1
        return 0

    def stored(self, at: int, stop: int, more: int = 0) -> str:
        """Keeping a value under a name. `more` names can follow the first in one `const`."""
        code, text = self.code, self.text
        if m := re.compile(rf"({_NAME}(?:\.{_NAME}|\[[^\]\n]*\])*)\s*(\+\+|--)").match(code, at):
            return f"{'Adds `1` to' if m[2] == '++' else 'Takes `1` away from'} `{text[m.start(1):m.end(1)]}`"
        m = re.compile(rf"(?P<how>(?:export\s+)?(?:const|let|var)\s+)?(?P<place>\{{[^{{}}]*\}}|\[[^\[\]]*\]|{_NAME}(?:\??\.#?{_NAME}|\[[^\]\n]*\])*(?:\s*,\s*{_NAME})*)(?P<type>\s*:[^=\n]+?|\s+[\w.*\[\]]+)?\s*(?P<sign>:=|[-+*/|&]?=(?![=>])|\|\|=|\?\?=)").match(code, at)
        if not m or m.end() > stop:
            bare = re.compile(rf"(?:let|var)\s+({_NAME}(?:\s*,\s*{_NAME})*)").match(code, at)
            return f"Makes room for {joined([f'`{n.strip()}`' for n in bare[1].split(',')], 'and')}, to be filled in later" if bare else ""
        if (m["how"] or more) and more < 3 and not self.go and (comma := self.comma(m.end(), stop)):  # `const a = 1, b = 2`
            more = self.stored(comma + 1 + len(code[comma + 1:stop]) - len(code[comma + 1:stop].lstrip()), stop, more + 1)
            return f"{self.stored(at, comma)}{f'. {told(more)}' if more else ''}"
        if more and (comma := self.comma(m.end(), stop)):
            stop = comma
        place, value = re.sub(r"\s+", " ", text[m.start("place"):m.end("place")]), text[m.end():stop].strip()
        names = [n for n in re.findall(rf"(?:^|,)\s*(?:\.\.\.)?({_NAME}(?:\.{_NAME})*)", place.strip("{}[] ")) if n != "_"] if place[:1] in "{[" or "," in place else []
        spot = joined([f"`{n}`" for n in names[:6]], "and") if names else quoted(place) or "a longer name"
        if place == "module.exports" or place.startswith("exports."):
            f = _FUNCTION.match(value)
            offer = takes(self.taken(value, f)) if f else self.noun(value) or "this"
            return f"Lets other files use {offer}" + (f", as `{place[8:]}`" if place != "module.exports" else "")
        if f := _FUNCTION.match(value):
            arrow = re.match(r"[^=]*=>\s*(?![\s{])", value) if not f[1] else None
            gives = self.noun(value[arrow.end():]) if arrow else ""
            return takes(self.taken(value, f), f"Makes a function named {spot}") + (f"{' and' if self.taken(value, f) else ' that'} gives back {gives}" if gives else "")
        if value == f"!{place}":
            return f"Switches {spot}: from true to false, or from false to true"
        sign, gives = m["sign"], self.noun(value)
        if sign[0] in "+-*/":
            what = gives or f"the result of {quoted(value) or 'a calculation'}"
            return {"+": f"Adds {what} to {spot}", "-": f"Takes {what} away from {spot}", "*": f"Multiplies {spot} by {what}", "/": f"Divides {spot} by {what}"}[sign[0]]
        if place[:1] == "{" and names:
            return f"Takes {spot} out of {gives or quoted(value) or 'the result'}"
        ends = re.search(r"\.(textContent|innerText|innerHTML|value|hidden|disabled|className|onclick)$", place)
        if ends and gives == "an empty text" and ends[1] in ("textContent", "innerText", "innerHTML"):
            return f"Empties `{place[:ends.start()]}`"
        if ends and gives and ends[1] in ("textContent", "innerText", "innerHTML"):
            return f"In `{place[:ends.start()]}`, shows {gives}"
        if ends and ends[1] == "hidden" and value in ("true", "false"):
            return f"{'Hides' if value == 'true' else 'Shows'} `{place[:ends.start()]}`"
        if names and self.go and names[-1] in ("err", "ok") and len(names) > 1:
            does = self.run(value) or f"looks up {quoted(value) or 'a value'}"
            rest = [n for n in names[:-1] if n != "_"]
            return f"{does}, and keeps " + (f"the result as {joined([f'`{n}`' for n in rest], 'and')} and " if rest else "") + (f"any error as `err`" if names[-1] == "err" else "whether it worked as `ok`")
        if "," in place and names and place[:1] not in "{[":
            does = self.run(value)
            return f"{does} and keeps the result{'s' if len(names) > 1 else ''} as {spot}" if does else f"Sets {spot} to {quoted(value) or 'some values'}"
        if names and len(names) > 1:
            if place[:1] == "[" and not gives:
                return f"{self.run(value) or 'works out some values'} and splits the result into {spot}"
            return f"Splits {gives} into {spot}" if gives else f"{self.run(value) or 'works out some values'} and keeps the results as {spot}"
        if gives:
            return f"Works out {gives}, and keeps the answer as {spot}" if gives.startswith("whether") else f"Sets {spot} to {gives}"
        does = self.run(value)
        return f"{does} and keeps the result as {spot}" if does else f"Works out {quoted(value) or 'a value'} and keeps it as {spot}"

    def called(self, at: int, stop: int, words: str) -> str:
        """A line that only runs something."""
        found = self.call(words.removeprefix("await ").strip())
        if not found:
            return ""
        name, of, args = found
        last, inline = name.rpartition(".")[2], bool(args and _FUNCTION.match(args[-1]))
        first = re.fullmatch(r"([\"'`])((?:\\.|(?!\1).)*)\1", args[0]) if args else None
        if last in ("describe", "context", "suite") and first:
            return f"A group of checks about “{first[2]}”:"
        if last in ("it", "test", "specify") and first:
            return f"Checks: “{first[2]}”"
        if last in ("addEventListener", "on", "once") and first and quoted(of):
            return (EVENTS.get(first[2], f"When `{first[2]}` happens on {{}}").format(quoted(of) if of not in ("document", "window") else "the page") + (":" if inline else f", runs {quoted(args[-1]) or 'this'}"))
        if last in ("get", "post", "put", "patch", "delete", "all") and first and first[2].startswith("/") and len(args) > 1:
            return f"Answers {'visits' if last == 'get' else 'every request' if last == 'all' else last.upper() + ' requests'} to `{first[2]}`" + (":" if inline else "")
        if last == "use" and args and re.search(r"(?:app|router)$", of, re.I):
            return "Adds a step that every visit goes through" + (":" if inline else f": {joined([quoted(a) for a in args], 'and')}" if all(map(quoted, args)) else "")
        if last == "listen" and args and of:
            return f"Starts waiting for visits, on port {quoted(args[0])}" if quoted(args[0]) else "Starts waiting for visits"
        if last == "forEach" and inline and quoted(of):
            each = self.taken(args[0], _FUNCTION.match(args[0]))
            return f"For each {f'`{each[0]}`' if each and ' ' not in each[0] else 'one'} in {quoted(of)}:"
        if last in ("setTimeout", "setInterval") and len(args) == 2 and quoted(args[1]):
            return f"{'Waits' if last == 'setTimeout' else 'Every'} {quoted(args[1])} thousandths of a second, {'then ' if last == 'setTimeout' else ''}runs {'this:' if inline else quoted(args[0]) or 'this'}"
        if last in ("requestAnimationFrame", "setImmediate", "nextTick") and args:
            return "Runs this a moment later:" if inline else f"Runs {quoted(args[0]) or 'this'} a moment later"
        return self.answer(words) or self.run(words)

    @staticmethod
    def answer(text: str) -> str:
        """`res.render("home")` and the like."""
        for pattern, named, words in ANSWERS:
            if m := pattern.match(text):
                name = re.match(r"\s*(?:[\w.]+\s*,\s*)?([\"'`])([^\"'`{}]+)\1", text[m.end():])
                return named.format(name[2]) if named and name else words
        return ""


# --- pages ------------------------------------------------------------------------------------

_JINJA = re.compile(r"\{%-?\s*(.*?)\s*-?%\}|\{\{-?\s*(.*?)\s*-?\}\}|<(\w+)((?:\{\{.*?\}\}|\{%.*?%\}|\"[^\"]*\"|'[^']*'|[^<>\"'])*)>", re.S)


def _shown(text: str) -> str:
    """A value that a page fills in."""
    if re.fullmatch(r"\w*form\.(?:hidden_tag\(\)|csrf_token(?:\(\))?)|csrf_token\(\)", text):
        return "a hidden code, which proves that the form comes from this app"
    if m := re.fullmatch(r"\w*form\.(\w+)(?:\.(label|errors)(?:\(.*\))?|\(.*\))", text):  # WTForms
        return {"label": f"the name that people see for `{m[1]}`", "errors": f"what was wrong with `{m[1]}`"}.get(m[2], f"`{m[1]}`, a part of the form")
    if m := re.fullmatch(r"current_user\.(\w+)", text):
        return f"the `{m[1]}` of the visitor who is logged in"
    if m := re.match(r"url_for\(\s*'([^']+)'(?:\s*,\s*filename\s*=\s*'([^']+)')?", text.replace('"', "'")):
        return f"`{m[2] or m[1]}`"
    return quoted(text)


def page_lines(text: str) -> dict[int, str]:
    """Web pages, and the parts of them that Flask fills in."""
    says: dict[int, list[str]] = {}
    parent = "{% extends" in text or "{%- extends" in text
    for m in _JINJA.finditer(text):
        line, words = text.count("\n", 0, m.start()) + 1, ""
        if m[1]:
            word, _, rest = m[1].partition(" ")
            if word in ("if", "elif"):
                test = asks(rest.replace("loop.last", "this is the last one").replace("loop.first", "this is the first one")) if "loop." in rest else asks(rest)
                test = "this is not the last one" if rest == "not loop.last" else "this is the first one" if rest == "loop.first" else test
                words = f"{'If' if word == 'if' else 'Otherwise, if'} {test or 'this is true'}:"
            elif word == "else":
                words = "Otherwise:"
            elif word == "for" and (each := re.match(r"(.+?)\s+in\s+(.+)", rest)):
                over = "the messages kept for this visitor" if each[2].startswith("get_flashed_messages") else _shown(each[2]) or "this series"
                words = f"For each {quoted(each[1])} in {over}:"
            elif word == "block":
                filled = text[m.end():].lstrip().startswith(("{% endblock", "{%- endblock"))
                words = f"Leaves room for `{rest}`, which other pages fill in." if filled and not parent else f"Fills in the part named `{rest}`:" if parent else f"The part named `{rest}`, which other pages can replace:"
            elif word == "extends":
                words = f"Starts from the page {_shown(rest.strip(chr(34) + chr(39)))}, and fills in its open parts."
            elif word == "include":
                words = f"Puts the page {_shown(rest.strip(chr(34) + chr(39)))} here."
            elif word == "set" and (kept := re.match(r"(\w+)\s*=\s*(.+)", rest)):
                words = f"Sets `{kept[1]}` to {_shown(kept[2]) or 'a value'}."
            elif word in ("import", "from"):
                words = f"Brings in pieces that are used in several pages."
            elif word == "macro":
                words = f"Makes a piece of page that can be used again: {quoted(rest)}."
        elif m[2]:
            words = f"Shows {_shown(m[2])}." if _shown(m[2]) and not m[2].startswith("super()") else "Keeps what the page it starts from has here." if m[2].startswith("super()") else ""
        elif m[3]:
            words = _tag(m[3].lower(), m[4], text[m.end():m.end() + 200])
        if words and words not in says.setdefault(line, []):
            says[line].append(words)
    return {line: " ".join(words[:3]) for line, words in says.items() if words}


def _tag(name: str, inside: str, after: str) -> str:
    """What one tag puts on the page."""
    given = {k.lower(): (a or b or "") for k, a, b in re.findall(r"([\w:-]+)\s*=\s*(?:\"([^\"]*)\"|'([^']*)')", inside)}
    shown = lambda v: _shown(m[1]) if (m := re.fullmatch(r"\{\{\s*(.*?)\s*\}\}", v)) else quoted(v)  # noqa: E731
    reads = re.sub(r"\s+", " ", re.match(r"[^<{]*", after)[0]).strip()
    says = f", which reads “{reads}”" if 0 < len(reads) < 50 else ""
    if name == "a" and given.get("href"):
        return f"A link to {shown(given['href']) or 'another page'}{says}."
    if name == "form":
        where = shown(given["action"]) if given.get("action") else "this same address"
        return f"A form to fill in. {'Sending it goes' if given.get('method', '').lower() == 'post' else 'Its answers go, as part of the address,'} to {where}."
    if name in ("input", "textarea", "select"):
        sort = given.get("type", "text")
        if sort in ("submit", "button"):
            return f"A button{f' that reads “{given['value']}”' if given.get('value') else ''}{', which sends the form' if sort == 'submit' else ''}."
        what = {"password": "A box for a password, which hides the letters", "checkbox": "A box to tick", "radio": "One of several choices", "hidden": "A value sent along without being shown", "file": "A button to pick a file",
                "email": "A box for an email address", "number": "A box for a number", "date": "A box for a date"}.get(sort, "A list to choose from" if name == "select" else "A large box to type in" if name == "textarea" else "A box to type in")
        return what + (f", sent as `{given['name']}`" if given.get("name") else "") + (". It can't be left empty." if re.search(r"\brequired\b", inside) else ".")
    if name == "label":
        return f"The words beside a box{f': “{reads}”' if says else ''}."
    if name == "button":
        return f"A button{says}."
    if name == "script":
        return f"Runs the script {shown(given['src'])}." if given.get("src") and shown(given["src"]) else "Starts a script inside the page:"
    if name == "link" and given.get("href"):
        return f"{'Uses the looks from' if given.get('rel') == 'stylesheet' else 'Points to'} {shown(given['href']) or 'another file'}."
    if name == "img":
        return f"A picture{f': {given['alt']}' if given.get('alt') else ''}."
    words = TAGS.get(name, "")
    if words and given.get("id") and "{" not in given["id"] and re.match(rf"\s*</{name}\s*>", after):
        return f"{words}, still empty. A script can find it by its name, `{given['id']}`, and fill it in."
    return f"{words}{says if name in ('h1', 'h2', 'h3', 'h4', 'title') else ''}." if words else ""


# --- databases --------------------------------------------------------------------------------

_COLUMN = re.compile(r"\s*[\"`\[]?(\w+)[\"`\]]?\s+(INT\w*|BIGINT|SMALLINT|TEXT|VARCHAR\S*|CHAR\S*|REAL|FLOAT|DOUBLE|NUMERIC\S*|DECIMAL\S*|BOOL\w*|DATE\w*|TIMESTAMP\w*|TIME|BLOB|JSON\w*|SERIAL|UUID)\b(.*)", re.I)
_SORTS = (("INT|BIG|SMALL|SERIAL", "a whole number"), ("TEXT|VARCHAR|CHAR|UUID", "text"), ("REAL|FLOAT|DOUBLE|NUMERIC|DECIMAL", "a number"), ("BOOL", "true or false"), ("DATE|TIME", "a date and time"), ("BLOB", "raw data"), ("JSON", "JSON data"))


def sql_lines(text: str) -> dict[int, str]:
    """The tables of a database, column by column."""
    says = {}
    for number, line in enumerate(re.sub(r"--[^\n]*", "", text).split("\n"), 1):
        words = ""
        if m := re.match(r"\s*(CREATE|DROP)\s+TABLE\s+(IF\s+(?:NOT\s+)?EXISTS\s+)?[\"`\[]?(\w+)", line, re.I):
            words = f"Makes a table named `{m[3]}`{', unless there is one already' if m[2] else ''}. Every row in it has:" if m[1].upper() == "CREATE" else f"Deletes the table `{m[3]}` and everything in it{', if there is one' if m[2] else ''}."
        elif m := re.match(r"\s*(?:CONSTRAINT\s+\w+\s+)?FOREIGN\s+KEY\s*\(\W?(\w+)\W?\)\s*REFERENCES\s+\W?(\w+)\W?\s*\(\W?(\w+)", line, re.I):
            words = f"The `{m[1]}` must be the `{m[3]}` of a row in the `{m[2]}` table. This is what joins the two tables."
        elif m := re.match(r"\s*CREATE\s+(UNIQUE\s+)?INDEX.*?\bON\s+\W?(\w+)", line, re.I):
            words = f"Makes looking things up in the `{m[2]}` table faster."
        elif m := _COLUMN.match(line):
            rest = m[3].upper()
            words = f"`{m[1]}`: {next(sort for names, sort in _SORTS if re.match(names, m[2], re.I))}"
            notes = ["a different one in every row"] * ("PRIMARY KEY" in rest) + ["filled in by itself"] * ("AUTOINCREMENT" in rest or m[2].upper() == "SERIAL") + \
                ["never the same twice"] * ("UNIQUE" in rest) + ["never empty"] * ("NOT NULL" in rest) + ["the time right now if left out"] * ("DEFAULT CURRENT_TIMESTAMP" in rest)
            words += "".join(f", {n}" for n in notes) + "."
            if link := re.search(r"REFERENCES\s+\W?(\w+)\W?\s*\(\W?(\w+)", m[3], re.I):
                words += f" It must be the `{link[2]}` of a row in the `{link[1]}` table."
        if words:
            says[number] = words
    return says


def lines_of(path: str, text: str, source: Source | None) -> dict[int, str]:
    if source and path.endswith((*JS, ".go")) and not path.endswith((".vue", ".svelte")):
        return BraceLines(source).says
    return page_lines(text) if path.endswith((".html", ".htm", ".jinja", ".jinja2", ".j2")) else sql_lines(text) if path.endswith(".sql") else {}
