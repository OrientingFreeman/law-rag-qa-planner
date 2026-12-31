"""A lossless surface decomposition. An internal clause is never proof by itself."""

from dataclasses import dataclass
import re
from .extract_schema import span, Span
from .meaning_atom import terminal

PAIRS = {"‘": "’", "“": "”", "「": "」", "(": ")", "[": "]", "'": "'", '"': '"', "『": "』"}
LINKS = {
    "exception": r"다만[, ]|그러나 |특별한 사정이 없는 한|제외하고",
    "necessary": r"경우에만|때에만|한하여",
    "concession": r"(?:경우|때)에도|(?:하|되|였|었)더라도|(?:함|음)에도",
    "time": r"까지는|한 뒤에|한 이후|한 후",
    "reason": r"으므로|이므로|하므로|되므로|때문에",
    "if": r"경우(?:에는|에)?|때에는|(?:하|되|으|쓰|이)면|다면|라면|한 이상",
    "or": r"있거나|없거나|하거나|또는",
    "and": r"있고|없고|이며|이고|되고|하지만|하였는데|그리고|및",
    "sentence": r"(?<=다)[.。](?=\s+\S)",
}
BOUNDARY = re.compile(
    "(?:" + "|".join("(?P<" + k + ">" + v + ")" for k, v in LINKS.items()) + r")(?=$|[\s,])"
)


@dataclass(frozen=True)
class Clause:
    location: Span
    link: str
    embedded: tuple


def clauses(text):
    if not text.strip() or len(text) > 2400 or "<|" in text or "|>" in text:
        raise ValueError("invalid proposition")
    stack = []
    nested = []
    out = []
    start = i = 0
    while i < len(text):
        ch = text[i]
        if stack and stack[-1][0] == ch:
            _, j = stack.pop()
            nested.append(span(text, j, i + 1))
        elif ch in PAIRS:
            stack.append((PAIRS[ch], i))
        elif ch in PAIRS.values():
            raise ValueError("unmatched closer")
        elif not stack and (m := BOUNDARY.match(text, i)):
            j = m.end()
            while j < len(text) and text[j] in " ,\t\n":
                j += 1
            if j < len(text):
                out.append(Clause(span(text, start, j), m.lastgroup, tuple(nested)))
                start = i = j
                nested = []
                continue
        i += 1
    if stack:
        raise ValueError("unclosed quotation")
    out.append(Clause(span(text, start, len(text)), "end", tuple(nested)))
    return tuple(out)


def assertions(text):
    """Independently executable sentences only. Keep qualifications on the whole."""
    units = clauses(text)
    if any(x.link == "exception" for x in units):
        return ()
    i = 0
    result = []
    for x in units:
        if x.link in ("sentence", "end"):
            s = span(text, i, x.location.end)
            if not terminal(s.read(text)):
                return ()
            result.append(s)
            i = x.location.end
    return tuple(result)
