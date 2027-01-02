"""577–582. As-of hybrid search with an independent counter-query channel."""

from bisect import bisect_right
from collections import defaultdict, Counter
from dataclasses import dataclass
from math import log
import re

from .auto570 import REASONS, OTHER, terms
from .auto576 import Reader as Prior, normalize, analyze
from .meaning_frame import AXES
from .meaning_atom import FORMS
from .passage_query import concepts, articles


@dataclass(frozen=True)
class Request:
    words: frozenset
    concepts: frozenset
    facts: frozenset
    requirements: frozenset
    opposite: str


def features(s):
    slots = set()
    for axis in ("actor", "action", "time", "object", "procedure", "limit"):
        for m in re.finditer(AXES[axis], s):
            value = m[0]
            if axis == "action":
                value = re.sub(
                    r"(?:하였|해야|하여|하|된|한|할|되|받|시킬|시킨)$", "", value
                )
            slots.add((axis, value))
    return frozenset(slots)


def topics(s):
    return frozenset(concepts(s) | {"article." + a for a in articles(s)})


def request(q):
    frame, positive = analyze(q.text)
    context = normalize(q.context)
    s = normalize(q.text)
    opposite = ""
    if frame.modality in FORMS:
        opposite = frame.stem + FORMS[frame.modality][int(positive)][0]
    return Request(
        frozenset(terms(s)),
        topics(s),
        features(context) | features(s),
        features(frame.stem),
        opposite,
    )


def coverage(wanted, found):
    return len(wanted & found) / len(wanted) if wanted else 0.0


class Reader(Prior):
    stage = 582

    def __init__(self, docs):
        super().__init__(docs)
        self.build_search()

    def build_search(self):
        self.days = sorted(d["day"] for d in self.docs.values())
        self.index = defaultdict(list)
        self.info = {}
        for k in sorted(self.docs, key=lambda k: (self.docs[k]["day"], k)):
            d = self.docs[k]
            # A heading, a summary and an unverified reason are retrieval
            # signals only. Preserve the strict proof builder of stage 576.
            text = normalize(d["heading"]) + " " + normalize(d["summary"])
            start = REASONS.search(d["body"])
            reason = OTHER.split(d["body"][start.end() :], 1)[0] if start else ""
            chunks = [normalize(x) for x in reason.splitlines() if len(x) > 12]
            words = terms(text)
            body_words = set().union(*(terms(c) for c in chunks))
            tags = topics(text)
            for word in words | body_words | {"#" + t for t in tags}:
                self.index[word].append((d["day"], k, word in words))
            self.info[k] = (
                features(text),
                tags,
                len(words),
                tuple(features(c) for c in chunks),
            )

    def lexical(self, words, tags, day):
        n = bisect_right(self.days, day)
        scores = Counter()
        for w in sorted(words | {"#" + x for x in tags}):
            entries = self.index.get(w, ())
            end = bisect_right(entries, (day, chr(0x10FFFF)))
            if not end:
                continue
            weight = log((n + 1) / (end + 0.5))
            for _, k, primary in entries[:end]:
                scores[k] += weight * (
                    2 if w.startswith("#") else 1 if primary else 0.28
                )
        for k in scores:
            scores[k] /= (1 + self.info[k][2] / 400) ** 0.35
        return scores

    def search(self, q):
        req = request(q)
        direct = self.lexical(req.words, req.concepts, q.day)
        counter = (
            self.lexical(terms(req.opposite), req.concepts, q.day)
            if req.opposite
            else {}
        )
        pool = set()
        for channel in (direct, counter):
            pool.update(sorted(channel, key=lambda k: (-channel[k], k))[:80])
        scores = {}
        for k in pool:
            fields, tags, _, chunks = self.info[k]
            # Use the best single paragraph, never a union across fact patterns.
            fit = max((coverage(req.requirements, c) for c in chunks), default=0)
            prior = max(direct.get(k, 0), counter.get(k, 0))
            scores[k] = prior * (
                1
                + 0.35 * coverage(req.facts, fields)
                + 0.30 * coverage(req.concepts, tags)
                + 0.35 * fit
            )
        return sorted(scores, key=lambda k: (-scores[k], k))[:20]

    def rank(self, q):
        return self.search(q)


class Shadow:
    """Attach a review trace to an integrated reader, preserving its verdict."""

    def __init__(self, primary, court):
        self.primary = primary
        self.court = court

    def decide(self, q, primary, extra):
        result, log = self.primary.decide(q, primary, extra)
        check, detail = self.court.decide(q)
        if check["query"] != q.key:
            raise ValueError("detached review")
        return result, dict(log, auto582=dict(check=check, retrieval=detail))
