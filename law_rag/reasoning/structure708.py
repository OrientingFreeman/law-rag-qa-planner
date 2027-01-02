"""Source-bound structural review. Offsets are Unicode code points."""

from dataclasses import dataclass
import re
from . import grounded640 as g
from .auto570 import compact


def route(text):
    t = compact(text)
    if re.search("같이(?:판결|결정)한다$", t):
        return "order"
    if re.search(
        r"(?:주장|상고이유|논지|소론).{0,40}(?:이유가?없다|받아들일수없다|있다|아니다)$",
        t,
    ):
        return "argument"
    if re.search(r"(?:규정하고있다|규정한다|정하고있다)$", t):
        return "quotation"
    if re.search(r"(?:하였다|되었다|사실이인정된다|알수있다)$", t):
        return "history"
    return (
        "topic"
        if any("topic_only" in p.issues for p in g.extract_claim(text))
        else "other"
    )


@dataclass(frozen=True)
class View:
    flat: str
    index: tuple[int, ...]

    def original(self, a, b):
        if not 0 <= a < b <= len(self.index):
            raise ValueError("invalid boundary")
        return self.index[a], self.index[b - 1] + 1


def surface(text):
    pairs = {"(": ")", "[": "]", "「": "」", "“": "”", "‘": "’", "『": "』", "〈": "〉"}
    stack = []
    letters = []
    indices = []
    for i, ch in enumerate(text):
        if ch.isspace():
            continue
        if ch in pairs:
            stack.append(pairs[ch])
        letters.append("■" if stack else ch)
        indices.append(i)
        if ch in pairs.values() and (not stack or stack.pop() != ch):
            return None
    if not stack:
        return View("".join(letters), tuple(indices))


PATTERNS = {
    "effect": r"할수(?:는)?(?:있|없)|될수(?:는)?(?:있|없)|야(?:만)?(?:하|한다|할)|아니(?:다|라고)|못한다|인정(?:된|할)|허용|무효|위법|적법|해당(?:하|한|되)|효력(?:이|을)(?:있|없|발생)|필요가(?:있|없)",
    "topic": r"(?:은|는)(?!데|바|것|경우|때)",
    "conditional": g._BOUNDARY.pattern,
}


def markers(text):
    v = surface(text)
    if not v:
        return
    for kind, pattern in PATTERNS.items():
        for m in re.finditer(pattern, v.flat):
            a, b = v.original(*m.span())
            if kind != "topic" or text[b : b + 1].isspace():
                yield kind, a, b
