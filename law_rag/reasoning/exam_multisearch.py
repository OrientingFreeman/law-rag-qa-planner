"""Parallel query views over an immutable, dated local corpus. Scores never imply truth."""

from collections import defaultdict, Counter
from math import log
import re
from .exam_modality import standard, predicate
from .exam_elements import elements
from .exam_issue_search import ROUTES
from .exam_search import EQUIV

REF = re.compile(r"제(\d+)조(?:의(\d+))?")


def grams(s):
    return {s[i : i + 3] for i in range(len(s) - 2)}


def search_form(text):
    s = standard(text)
    for x, y in EQUIV:
        s = s.replace(x, y)
    return re.sub("[「」‘’“”·()]", "", s)


def views(claim):
    raw = standard(claim)
    p = predicate(claim)
    f = elements(claim)
    parts = re.split("경우에는|때에는|경우에만|있는한|다만|따라|불구하고", p.body)
    issues = {n + ("-" + sub if sub else "") for n, sub in REF.findall(raw)}
    for _, signals, refs in ROUTES:
        if any(k in raw for k in signals.split()):
            issues.update(refs.split())
    return (
        dict(
            raw=raw,
            normalized=search_form(claim),
            guard=" ".join(parts[:-1]),
            effect=parts[-1][-42:],
            elements=" ".join(f.actors + f.objects + f.actions + f.procedure + f.quantities),
        ),
        issues,
    )


def merge(channels, cap):
    ranks = Counter()
    reasons = defaultdict(list)
    for channel, ids in channels.items():
        for rank, key in enumerate(dict.fromkeys(ids)):
            ranks[key] += 1 / (8 + rank)
            reasons[key].append(channel)
    return [
        dict(id=k, channels=reasons[k]) for k in sorted(ranks, key=lambda k: (-ranks[k], k))[:cap]
    ]


class MultiSearch:
    def __init__(self, engine):
        self.engine = engine
        self.postings = defaultdict(list)
        self.refs = defaultdict(list)
        self.sizes = {}
        self.forms = {}
        for k, u in sorted(engine.sources.items()):
            if u.day > engine.day or u.ref in engine.changed:
                continue
            s = standard(u.title + " " + u.text)
            self.forms[k] = s
            tokens = grams(s) | grams(search_form(s))
            self.sizes[k] = len(tokens)
            for w in tokens:
                self.postings[w].append(k)
            self.refs[u.ref].append(k)
        self.weights = {
            w: log((len(self.sizes) + 1) / (len(ids) + 1)) + 1 for w, ids in self.postings.items()
        }

    def rank(self, query, limit=8, pool=None):
        scores = Counter()
        for w in sorted(grams(query)):
            for k in self.postings.get(w, ()):
                if pool is None or k in pool:
                    scores[k] += self.weights[w]
        return sorted(scores, key=lambda k: (-scores[k] / (50 + self.sizes[k]) ** 0.18, k))[:limit]

    def channels(self, claim):
        queries, issues = views(claim)
        paths = {name: self.rank(query) for name, query in queries.items() if len(query) >= 3}
        related = {k for ref in issues for k in self.refs.get(ref, ())}
        if related:
            paths["reference"] = self.rank(queries["raw"], 6, related) or sorted(related)[:6]
        return paths

    def search(self, claim, limit=12):
        return merge(self.channels(claim), limit)
