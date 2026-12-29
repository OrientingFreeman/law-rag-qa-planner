"""Align historical claim pairs. Votes are estimates, never legal authorities."""

from collections import Counter, defaultdict
from difflib import SequenceMatcher
import re
from .exam_auto import normal
from .exam_contrast import NUMBER, ROLE, NEGATIONS

GUARDS = re.compile(r"다만|제외|한하여|특별한사정|불구하고|반드시|예외|경우에만|않|아니|없|못")


def clean(text):
    return normal(text).replace("․", "·").replace("하여야", "해야")


def grams(t):
    return sorted({t[i : i + 3] for i in range(len(t) - 2)})


def comparison(current, old):
    if len(current) < 18 or len(old) < 18 or NUMBER.findall(current) != NUMBER.findall(old):
        return None
    ratio = SequenceMatcher(None, current, old, autojunk=False).ratio()
    if ratio < 0.60:
        return None
    # Only allow a deleted proviso when an absolute statement keeps the
    # operative conclusion and a shared subject. This remains a weak vote.
    if (
        "제외" in old
        and "제외" not in current
        and current.endswith("없다")
        and old.endswith("없다")
    ):
        if current[:9] == old[:9] and re.search("때|경우", old):
            return "missing_exception", -ratio
    if ROLE.findall(current) != ROLE.findall(old):
        return None
    if (
        ratio >= 0.82
        and current[-6:] == old[-6:]
        and GUARDS.findall(current) == GUARDS.findall(old)
    ):
        return "aligned", ratio
    for a, b in NEGATIONS:
        for before, after in ((a, b), (b, a)):
            if current.endswith(before) and old.endswith(after):
                left, right = current[: -len(before)], old[: -len(after)]
                if (
                    left[-5:] == right[-5:]
                    and GUARDS.findall(left) == GUARDS.findall(right)
                    and ratio >= 0.75
                ):
                    return "opposite", -ratio
    return None


class HistoricalIndex:
    def __init__(self, examples):
        self.postings = defaultdict(list)
        self.claims = []
        for choices, truths in examples:
            for c, t in zip(choices, truths, strict=True):
                x = clean(c)
                for term in grams(x):
                    self.postings[term].append(len(self.claims))
                self.claims.append((x, t))

    def lookup(self, body):
        claim = clean(body)
        scores = Counter(k for term in grams(claim) for k in self.postings.get(term, ()))
        votes = []
        for k, hits in scores.most_common(10):
            text, positive = self.claims[k]
            if hits < 6:
                continue
            pair = comparison(claim, text)
            if pair:
                kind, strength = pair
                if kind == "missing_exception" and not positive:
                    continue
                votes.append(
                    dict(case=k, change=kind, score=round(strength if positive else -strength, 6))
                )
        if len({v["score"] > 0 for v in votes}) != 1:
            return None
        return max(votes, key=lambda v: abs(v["score"]))
