"""Prove an opposite effect in the same scope. A different actor alone is never enough."""

import re
from .exam_modality import standard, predicate, topical, LIMIT
from .exam_implications import follows
from .exam_independent import proof

FIXED = re.compile(
    r"(.{4,}(?:기간|기한|기간의상한)[은는])([1-9]\d{0,5})(시간|일|주일|개월|년)(?:이다|로한다)"
)
THRESHOLD = re.compile(
    r"(.{4,}(?:기간|기한)[은는])([1-9]\d{0,5})(시간|일|주일|개월|년)(이상|이하|초과|미만)이다"
)
EXCLUSIVE = re.compile(r"(.+?)(?:은|는)([가-힣]{2,12})에한하여(.{4,})")
UNSAFE = re.compile(r"제\d+조|각호|전항|전조|준용|본문|단서|다만|그경우|이경우|[.?!]|삭제")


def strict_form(text):
    s = topical(text)
    s = s.replace("사무소가있는자", "사무소있는자")
    return s


def compare_rule(premise, claim):
    a, b = strict_form(premise), strict_form(claim)
    if min(len(a), len(b)) < 9 or UNSAFE.search(a) or UNSAFE.search(b):
        return
    v = predicate(a).compare(predicate(b))
    if v is not None:
        return "whole_predicate", v
    if follows(a, b):
        return "directed_implication", True
    if LIMIT.search(a) or LIMIT.search(b):
        return
    left = FIXED.fullmatch(a)
    right = FIXED.fullmatch(b) or THRESHOLD.fullmatch(b)
    if left and right and left[1] == right[1] and left[3] == right[3]:
        x, y = int(left[2]), int(right[2])
        v = (
            x == y
            if right.re is FIXED
            else {"이상": x >= y, "이하": x <= y, "초과": x > y, "미만": x < y}[right[4]]
        )
        return "exact_quantity", v


def closed_actor(source, claim):
    # The source must name an exclusive set. Missing members of an ordinary
    # statutory list are not evidence of an exclusion.
    m = EXCLUSIVE.fullmatch(standard(source))
    if not m or UNSAFE.search(m[3]) or not predicate(m[3]).mode:
        return
    if not re.fullmatch("검사|법원|피고인|변호인", m[2]):
        return
    alt = re.fullmatch(
        re.escape(m[1]) + r"[은는](검사|법원|피고인|변호인)[이가](.+)", standard(claim)
    )
    if not alt:
        return
    left, right = predicate(m[3]), predicate(alt[2])
    if left.body == right.body and left.mode == right.mode == "허용":
        return "exclusive_capacity", m[2] == alt[1]


def decision(u, claim):
    if u.case or u.items:
        return
    result = compare_rule(u.text, claim) or closed_actor(u.text, claim)
    if result:
        method, value = result
        return proof(method, value, [u])
