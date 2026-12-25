"""Small helpers that clean up comments and put things into plain English."""

from __future__ import annotations

import re

_LIMIT = 420

_STOP = re.compile(r"\s*(?:[@\\](?!deprecated)\w+|:\w+[^:]*:(?!`)|\.\. |>>>|[-=~^*#+]{3,}\s*$|```|<!--|\|\s"
                   r"|(?:Args|Arguments|Param(?:eter)?s|Returns?|Raises|Yields|Examples?|Usage|Attributes|See also|Notes?)\s*:?\s*$)", re.I)
_NOISE = re.compile(r"copyright|licen[sc]ed? |spdx|eslint|@ts-|prettier-|istanbul|nolint|go:build|\+build|code generated|noqa|type: ignore|^\W*[-=]{2,} .*[-=]{2,}\W*$|^\W*(?:TODO|FIXME|XXX|HACK)\b|"
                    r"^https?://\S+$|^[-=*~#/ ]+$|module dependencies|module exports|^test dependencies", re.I)
_MIDWAY = set("or and but so then because which ie eg etc also otherwise however".split())


def tidy(text: str) -> str:
    """Drop the markup of comments, Markdown and reStructuredText, and keep the words."""
    markup = r"(``?[^`\n]+``?(?!`))|<!--.*?-->|<[/\w][^>\n]*>|!\[[^\]]*\](?:\([^)]*\)|\[[^\]]*\])?"
    text = re.sub(markup, lambda m: m[1] or " ", text)  # never inside `code`
    text = re.sub(r"\[([^\]]+)\](?:\([^)]*\)|\[[^\]]*\])", r"\1", text)  # [words](address)
    text = re.sub(r"(?<![\w\])`])\[([\w .-]{2,40})\](?![\w(\[])", r"\1", text)  # [words] defined further down
    text = re.sub(r"\|(\w[\w .-]*)\|_*", r"\1", text)
    text = re.sub(r"(?<![\w`])_(\w[^_`\n]*\w)_(?!\w)", r"\1", text)
    text = re.sub(r":[\w:]+:`~?\.?([^`<]+?)\s*(?:<[^`>]*>)?`", r"`\1`", text)
    text = re.sub(r"`([^`<]+?)\s*<[^`>]*>`_*", r"\1", text)
    text = re.sub(r"`([^`\n]+)`_+", r"\1", text).replace("``", "`")
    text = re.sub(r"\*\*|__(?=\w)(?<!\w__)|(?<=\w)__(?!\w)", "", text) if "`__" not in text else text.replace("**", "")
    return " ".join(text.split()).strip(" *#")


def sentences(text: str) -> list[str]:
    return re.split(r"(?<=[.!?])\s+(?=[A-Z`\"'(])", text)


def summary(note: str, name: str = "") -> str:
    """The first paragraph of a note that explains something, or nothing."""
    for block in re.split(r"\n\s*\n", note.strip())[:3]:
        lines: list[str] = []
        for line in block.split("\n"):
            if re.match(r"\W*(?:frozen_string_literal|-\*-|vim?:|coding[:=]|encoding:)|\s*--\s*$", line):
                continue  # a note for an editor or a tool
            if _STOP.match(line):
                if lines and re.match(r"\s*[-=~^*#+]{3,}\s*$", line):
                    lines = []  # that was a heading, underlined
                    continue
                break
            lines.append(re.sub(r"^\s*: ", "", line))
        text = tidy(" ".join(lines))
        first = re.match(r"[\W_]*([\w']+)", text)
        if not first or text.isupper() or _NOISE.search(text) or re.match(r"https?:|[\w.]+\(.*\)\s*[;{]|[^\s:]+: [^\s:]+: |[\w$]+(?:\.[\w$]+)+(?:\(| *==?)", text) or len(re.findall(r"[^\W\d_]{2,}", text)) < 2 or first[1].lower() in _MIDWAY:
            continue
        kept = ""
        for sentence in sentences(text):
            if sentence.endswith(":") or re.search(r"\.\.\.$|~~", sentence) or kept and len(kept) + len(sentence) > _LIMIT:
                break  # it leads into an example, or goes on for too long
            kept = f"{kept} {sentence}".strip()
        kept = re.sub(r"[,;:]?\s*(?:e\.g\.|i\.e\.|for example|such as)[,:]?$", "", kept)
        if not kept:
            continue
        if len(kept) > _LIMIT:
            kept = kept[:_LIMIT].rsplit(" ", 1)[0] + "…"
        if kept[0].islower() and first[1] != name and not re.match(r"\w*[A-Z_.]", first[1]):
            kept = kept[0].upper() + kept[1:]
        return kept if kept[-1] in ".!?…" else kept + "."
    return ""


def split_words(name: str) -> list[str]:
    """`getHTTPResponse` and `get_http_response` both read as `get HTTP response`."""
    found = re.findall(r"[A-Z]{2,}s(?![a-z])|[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+", name)
    return [w if len(w) > 1 and w.rstrip("s").isupper() and not name.isupper() else w.lower() for w in found]


def listed(names: list[str], most: int = 3) -> str:
    """`a`, `b` and 4 more."""
    shown = [f"`{n}`" for n in names[:most]]
    if len(names) > most:
        return f"{', '.join(shown)} and {len(names) - most} more"
    return " and ".join([", ".join(shown[:-1]), shown[-1]]) if len(shown) > 1 else "".join(shown)


def count(n: int, one: str, many: str = "") -> str:
    return f"{n:,} {one if n == 1 else many or one + 's'}"
