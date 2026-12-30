"""Closed, source-derived alternatives. Missing coverage is never a negative label."""

from collections import defaultdict
import re
from .exam_independent import proof
from .exam_equivalence import ScopeIndex, canonical
from .exam_authorities import split_force
from .exam_entailment import relation, YES, NO

SINGLE = re.compile(r"[.。|]|다만|불구하고|제외|라면|예외|그러하지|이사건|한하여|단서")
FIXED = re.compile(r"(.{2,}(?:기간|기한)은)([1-9]\d*)(일|개월|년|시간)이다")
LIMIT = re.compile(r"((?:공소|고소)는)제([1-3])심판결의?선고전까지취소할수있다")
EFFECT = re.compile(
    r"(.+?의효력이소멸)(?:한|하는)(?:경우|때)에(?:는|도)?([가-힣]{2,20})(?:은|는|이|가)즉시(?:그)?효력을(상실한다|상실하지않는다|상실하는것은아니다)"
)


def operators(s):
    if SINGLE.search(s):
        return
    root, mode = split_force(s)
    if mode and len(root) >= 6:
        yield ("mode", root), mode
    if m := FIXED.fullmatch(s):
        yield ("duration", m[1], m[3]), int(m[2])
    if m := EFFECT.fullmatch(s):
        yield ("immediate_effect", m[1], m[2]), m[3] == "상실한다"
    if m := LIMIT.fullmatch(s):
        yield ("last_instance", m[1]), int(m[2])


class OppositionIndex(ScopeIndex):
    def __init__(self, engine):
        super().__init__(engine)
        self.by_scope = defaultdict(list)
        for u, s in self.laws:
            for key, value in operators(s):
                self.by_scope[key].append((value, u))

    def search(self, text):
        paths = super().search(text)
        for key, asserted in operators(canonical(text)):
            for actual, u in self.by_scope.get(key, ()):
                if key[0] == "mode":
                    verdict = {YES: True, NO: False}.get(relation(actual, asserted))
                elif key[0] == "last_instance":
                    # A later upper bound expands permission. Do not infer that
                    # a narrower statement is false from the later rule.
                    verdict = False if asserted > actual else True if asserted == actual else None
                else:
                    verdict = actual == asserted
                if verdict is not None:
                    paths.append(proof("closed_" + key[0], verdict, [u]))
        return paths
