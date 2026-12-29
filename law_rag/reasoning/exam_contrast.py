"""Soft evidence for re-ranking. Never return a legal truth or extend the KB."""

from collections import Counter
from difflib import SequenceMatcher
import re
from .exam_auto import normal
from .exam_ranker import AuthoritySignals, polarity

NUMBER = re.compile(r"\d+(?:시간|일|년|개월|주일|분|원|인|명|회)")
ROLE = re.compile("피의자|피고인|검사|사법경찰관|변호인|법원|재판장|고소인|고발인")
NEGATIONS = (
    ("없다", "있다"),
    ("되지않는다", "된다"),
    ("아니한다", "한다"),
    ("되지아니한다", "된다"),
)


def contrast(target, source):
    """Return the strongest local alignment feature. Reject changes of unrelated scope."""
    if len(target) < 18:
        return None
    if target == source:
        return "exact", 3.0

    def slots(pattern, s):
        return pattern.findall(s), pattern.sub("#", s)

    for pattern, name in ((NUMBER, "quantity"), (ROLE, "actor")):
        old, left = slots(pattern, target)
        new, right = slots(pattern, source)
        if old and left == right and old != new:
            return name, -3.0
    for a, b in NEGATIONS:
        for before, after in ((a, b), (b, a)):
            if target.endswith(before) and target[: -len(before)] + after == source:
                return "inverse", -3.0
    # Similarity alone is insufficient. Require matching end and retain every
    # party and quantity in order, including exceptions and negative wording.
    if any(p.findall(target) != p.findall(source) for p in (NUMBER, ROLE)):
        return None
    if target[-7:] != source[-7:]:
        return None
    guarded = r"다만|외에는|한하여|불구하고|제외|아니|없|않|못|반드시|특별한"
    if re.findall(guarded, target) != re.findall(guarded, source):
        return None
    ratio = SequenceMatcher(None, target, source, autojunk=False).ratio()
    if ratio >= 0.9:
        return "parallel", round(1.5 * ratio, 6)
    return None


class Contrasts(AuthoritySignals):
    def feature(self, body):
        value = normal(body)
        keys = sorted(set(value[i : i + 4] for i in range(len(value) - 3)))
        counts = Counter(k for term in keys for k in self.postings.get(term, ()))
        found = []
        for key, hits in counts.most_common(12):
            if hits < max(4, 0.35 * len(keys)):
                continue
            pair = contrast(value, self.text[key])
            if pair:
                found.append(dict(source=key, kind=pair[0], score=pair[1]))
        if not found or len({m["score"] > 0 for m in found}) > 1:
            return None
        return max(found, key=lambda m: abs(m["score"]))


def direction(row):
    return None if row[0].partition("?")[2].strip() else polarity(row[0])
