"""571–576. Conservative equivalence of an entire dated proposition."""

from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
import re

from .auto570 import Reader as Prior, compact, EXCEPTION
from .meaning_atom import terminal
from .meaning_frame import AXES
from .ratio_sections import CITATION

# Rewrite grammar only. No removal of actors, time limits or limiting particles.
WRITINGS = (
    ("하지아니한다", "하지않는다"),
    ("되지아니한다", "되지않는다"),
    ("하지아니한경우", "하지않은경우"),
    ("하였을경우", "하였을때"),
    ("하였을때", "했을때"),
    ("하였다고", "했다고"),
    ("하였으나", "했으나"),
    ("해서는", "하여서는"),
    ("하여야", "해야"),
    ("때에는", "때는"),
    ("경우에는", "경우는"),
    ("ㆍ", "·"),
)
DIRECTION = re.compile(
    r"경우에만|때에만|한하여|한해서|있어야|없어야|경우|때는|라면|하면|한때|필요충분"
)
NESTED = re.compile(
    r"거나|또는|및|아니|않|못|없이|없지|제외|그러나|하고,|라든지|않으면|아닌|불구|다만|[‘’“”]|(?:만|도)으로"
)


def normalize(text):
    s = CITATION.sub("", compact(text))
    for old, new in WRITINGS:
        s = s.replace(old, new)
    return s


@dataclass(frozen=True)
class Frame:
    stem: str
    modality: str
    actors: tuple
    actions: tuple
    times: tuple
    direction: tuple


@lru_cache(maxsize=8192)
def analyze(text):
    s = normalize(text)
    atom = terminal(s)
    stem = atom.stem if atom else s

    def fields(key):
        return tuple(m[0] for m in re.finditer(AXES[key], stem))

    return Frame(
        stem,
        atom.family if atom else "literal",
        fields("actor"),
        fields("action"),
        fields("time"),
        tuple(DIRECTION.findall(stem)),
    ), (atom.positive if atom else True)


class Reader(Prior):
    stage = 576
    normalize = staticmethod(normalize)
    surface = staticmethod(normalize)

    def __init__(self, docs):
        super().__init__(docs)
        self.by_scope = defaultdict(list)
        for rules in self.rules.values():
            for r in rules:
                if not r.barriers:
                    self.by_scope[analyze(r.text)[0]].append(r)

    def candidates(self, q, hits):
        # Off-list evidence can veto a vote. It never initiates a decision.
        seen = False
        frame, _ = analyze(q.text)
        for r in super().candidates(q, hits):
            yield r
            if self.relation(q.text, r) is not None:
                seen = True
        if seen:
            for r in self.by_scope.get(frame, ()):
                if r.day <= q.day and r.key not in hits:
                    yield r

    def relation(self, text, rule):
        a, sign = analyze(text)
        b, other = analyze(rule.text)
        if a != b:
            return None
        if sign == other:
            return True
        # A negative conclusion does not negate a compound, a proviso or an
        # exclusive condition. A change of modality cannot reach this branch.
        if (
            a.modality
            in {
                "permission",
                "duty",
                "admissible",
                "force",
                "application",
                "membership",
                "recognition",
            }
            and not NESTED.search(a.stem)
            and not EXCEPTION.search(a.stem)
            and len(a.direction) <= 1
            and not any(
                "만" in x or "야" in x or "한하" in x or "한해" in x
                for x in a.direction
            )
        ):
            return False
