"""Question-independent authority search and conservative, date-bounded text proof."""

from collections import defaultdict
from datetime import date
from math import log
import re

from .exam_authorities import AuthorityIndex, LIMIT, UNSAFE, split_force
from .exam_entailment import NO, relation
from .exam_evaluation import digest


def compact(s):
    return re.sub(r"\s+", "", s).rstrip(".。")


def topic(head):
    """Keep the issue and predicate of fragment questions, hide the requested polarity."""
    stem = compact(head.partition("?")[0])
    stem = re.sub(r"^(다음(사례)?중)", "", stem)
    return re.sub(
        r"(?:(?:에대한|에관한|으로)?설명(?:으로|중)?|으로)?(?:가장)?(?:옳지않은|옳은|적절한|적절하지않은|가아닌|이아닌)?(?:것은|(?:것)?만을모두고른것은)$",
        "",
        stem,
    )


def grams(text):
    t = compact(text)
    return {t[i : i + n] for n in (2, 3) for i in range(len(t) - n + 1)}


def literal(body, hits):
    """No substring inference. Opposite force requires identical scope and a known pair."""
    target = compact(body)
    if len(target) < 14 or UNSAFE.search(target) or LIMIT.search(target):
        return None
    left, force = split_force(target)
    proofs = {}
    for u in hits:
        if u.case or u.items or u.status not in {"duplicate", "new"}:
            continue
        text = compact(u.text)
        if UNSAFE.search(text) or LIMIT.search(text):
            continue
        right, other = split_force(text)
        if text == target or left == right and force and force == other:
            proofs[u.key] = True
        elif left == right and force and other and relation(force, other) == NO:
            proofs[u.key] = False
    if len(set(proofs.values())) == 1:
        return dict(truth=next(iter(proofs.values())), sources=sorted(proofs))
    return None


class TransferIndex:
    def __init__(self, docs, cutoff):
        day = date.fromisoformat(cutoff)
        valid = {k: v for k, v in docs.items() if date.fromisoformat(v["day"]) <= day}
        self.cutoff = cutoff
        self.bank = AuthorityIndex(valid, day.year)
        self.postings = defaultdict(list)
        self.lengths = {}
        for k, u in self.bank.units.items():
            body = grams(u.text)
            title = grams(u.title)
            self.lengths[k] = len(body | title)
            for token in body | title:
                self.postings[token].append((k, 1.15 if token in title else 1))
        self.version = digest(
            [
                cutoff,
                sorted((k, u.text, u.title, u.day, u.status) for k, u in self.bank.units.items()),
            ]
        )

    def retrieve(self, issue, body, each=2):
        """Separate statute and case budgets so prolific case clusters cannot evict law."""
        scores = defaultdict(float)
        claim = grams(body)
        context = grams(issue)
        for g in sorted(claim | context):
            group = self.postings.get(g, ())
            weight = log((len(self.lengths) + 1) / (len(group) + 1)) * (1 if g in claim else 0.4)
            for k, boost in group:
                scores[k] += boost * weight

        def rank(k):
            return (-scores[k] / (30 + self.lengths[k]) ** 0.42, k)

        found = []
        for case in (False, True):
            pool = [k for k in scores if self.bank.units[k].case == case]
            found.extend(self.bank.units[k] for k in sorted(pool, key=rank)[:each])
        return found

    def request(self, head, body):
        issue = topic(head)
        hits = self.retrieve(issue, body)
        data = dict(
            subject="형사소송법",
            as_of=self.cutoff,
            context=issue,
            claim=body,
            evidence=[
                dict(
                    id=u.key,
                    reference=u.ref,
                    day=u.day,
                    title=u.title,
                    text=u.text,
                    status=u.status,
                )
                for u in hits
            ],
        )
        return dict(id=digest(data), **data), literal(body, hits)
