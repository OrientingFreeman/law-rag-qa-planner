"""Closed, source-derived alternatives. Missing coverage is never a negative label."""

from collections import defaultdict
import re
from .exam_independent import proof
from .exam_equivalence import ScopeIndex, canonical
from .exam_requirement_alignment import usable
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
        self.members = defaultdict(list)
        self.assignments = []
        for u in engine.sources.values():
            if u.day <= engine.day and u.items and usable(engine.bank, u):
                for no, root in listed_documents(u.text):
                    self.members[root].append((u, no))
        for u, s in self.laws:
            if fact := allocation(u.text):
                self.assignments.append((fact, u))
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
        root, force = split_force(canonical(text))
        if force in ("허용", "금지"):
            for u, no in self.members.get(root, ()):
                paths.append(dict(proof("listed_document", force == "허용", [u]), item=no))
        requested = allocation(text)
        if requested and not requested[2]:
            for (scope, assigned, qualified), u in self.assignments:
                if scope != requested[0] or qualified or assigned == requested[1]:
                    continue
                for (other, alternative, _), v in self.assignments:
                    if u.source == v.source and scope != other and alternative == requested[1]:
                        paths.append(proof("assignment_contrast", False, [u, v]))
        return paths


# A complete list can grant inspection of an individual listed item.
# A failure to match a member cannot prove the reverse.
def listed_documents(text):
    parts = re.split(r"(\d+)\.", canonical(text))
    if len(parts) < 5 or parts[1::2] != [str(i) for i in range(1, len(parts) // 2 + 1)]:
        return
    head = re.fullmatch(
        r"([^.|]+에게)다음서류등(의열람·등사(?:또는서면의교부)?를요구)할수있다\.", parts[0]
    )
    if not head or re.search(r"다만|단서|제외|한하여|전항|각호|제\d+조", parts[0]):
        return
    entries = parts[2::2]
    if any(re.search(r"[.。]|다만|불구하고|제외|그러하지|단서", x) for x in entries):
        return
    for i, item in enumerate(entries, 1):
        if re.fullmatch(r"[가-힣·]{4,}서류등", item) and not re.search("전항|각호|그밖", item):
            yield i, head[1] + item + head[2]


ALLOCATION = re.compile(
    r"(동일사건이사물관할을)(같이|달리)(하는수개의법원에계속된(?:때|경우)에)(법원합의부|먼저공소를받은법원)(?:이|가)심판한다"
)


def allocation(text):
    # Use only complementary allocation rules from the same edition. Do not
    # project the default back into a paragraph with an exception.
    base, _, tail = canonical(text).partition("|단|")
    m = ALLOCATION.fullmatch(base)
    if m:
        return m[2], m[4], bool(tail)
