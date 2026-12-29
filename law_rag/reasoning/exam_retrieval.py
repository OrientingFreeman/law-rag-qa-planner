"""Dated concept retrieval. Matching words or a high score never establish a legal conclusion."""

from collections import Counter, defaultdict
from math import log, sqrt
import re

from .exam_authorities import structure
from .exam_live import digest
from .exam_live_grounding import Grounding
from .exam_search import features, normalize


def cosine(left, right):
    return sum(v * right.get(k, 0) for k, v in left.items())


def safe(u, cutoff):
    return (
        u.day <= cutoff
        and 0 < len(u.text) <= 480
        and not re.search(r"반대의견|별개의견|보충의견|<\||<start_of_turn>|<end_of_turn>", u.text)
    )


def weighted_vector(raw, idf):
    v = {t: w * idf.get(t, 2.5) for t, w in raw.items()}
    norm = sqrt(sum(w * w for w in v.values())) or 1
    return {t: w / norm for t, w in v.items()}


class ConceptGrounding(Grounding):
    """Shortlist by IDF-weighted concept vectors, rerank with issue and scope overlap."""

    def __init__(self, engine):
        super().__init__(engine)
        self.engine = engine
        self.inverted = defaultdict(list)
        self.vectors = {}
        self.shapes = {}
        df = Counter()
        for k, u in self.sources.items():
            if not safe(u, self.cutoff):
                continue
            v = features(u.text)
            for term, weight in features(u.title).items():
                v.setdefault(term, weight * 0.45)
            self.vectors[k] = v
            self.shapes[k] = structure(u.text)
            df.update(v.keys())
        self.idf = {k: sqrt(1 + log((len(self.vectors) + 1) / (n + 1))) for k, n in df.items()}
        for key, raw in self.vectors.items():
            v = self.vector(raw)
            self.vectors[key] = v
            for term, w in v.items():
                self.inverted[term].append((key, w))

    def vector(self, raw):
        return weighted_vector(raw, self.idf)

    def ranked(self, stem, claim, *, trace=None):
        query = self.vector(features(claim))
        topic = self.vector(features(stem.partition("?")[0]))
        shape = structure(claim)
        scores = Counter()
        for term, value in query.items():
            for key, weight in self.inverted.get(term, ()):
                scores[key] += weight * value
        if trace is not None:
            trace.update(
                recalled=len(scores),
                outside_shortlist=max(0, len(scores) - 24),
                weak_overlap=0,
                below_threshold=0,
            )
        ranked = []
        for key, similarity in scores.most_common(24):
            unit = self.sources[key]
            shared = query.keys() & self.vectors[key].keys()
            triples = sum(len(t) == 3 and not t.startswith("#") for t in shared)
            concepts = sum(t.startswith("#") for t in shared)
            # One generic concept or a common ending alone is not enough.
            if triples < 3 and not (concepts >= 2 or concepts and triples >= 1):
                if trace is not None:
                    trace["weak_overlap"] += 1
                continue
            candidate = self.shapes[key]
            same = sum(
                bool(shape[k]) and shape[k] == candidate[k]
                for k in ("actor", "condition", "quantities")
            )
            score = 0.83 * similarity + 0.17 * cosine(topic, self.vectors[key]) + 0.025 * same
            if normalize(claim) == normalize(unit.text):
                score = 1
            if score >= 0.205:
                ranked.append((round(score, 6), key))
            elif trace is not None:
                trace["below_threshold"] += 1
        if trace is not None:
            trace["qualified"] = len(ranked)
            trace["alternatives"] = max(0, len(ranked) - 1)
        return sorted(ranked, key=lambda p: (-p[0], p[1]))

    def claims(self, row):
        return row[1:]

    def diagnose(self, row):
        attempts = []
        scores = {}
        for body in self.claims(row):
            trace = {}
            ranked = self.ranked(row[0], body, trace=trace)
            key = ranked[0][1] if ranked else None
            reason = (
                "no_overlap"
                if not trace["recalled"]
                else "below_threshold" if trace["below_threshold"] else "weak_overlap"
            )
            attempts.append(dict(candidate=key, trace=trace, rejected=[] if key else [reason]))
            if key:
                scores[key] = max(scores.get(key, 0), ranked[0][0])
        chosen = {}
        excluded = {}
        budget = 540
        for key in sorted(scores, key=lambda k: (-scores[k], k)):
            u = self.sources[key]
            if len(u.text) > budget or len(chosen) >= 4:
                excluded[key] = "unit_cap" if len(chosen) >= 4 else "character_budget"
                continue
            chosen[key] = dict(id=key, day=u.day, ref=u.ref, hash=digest(u.text), score=scores[key])
            budget -= len(u.text)
        for item in attempts:
            key = item["candidate"]
            item["status"] = "hit" if key in chosen else "budget" if key else "miss"
            if item["status"] == "budget":
                item["rejected"] = [excluded[key]]
        return dict(hits=[chosen[k] for k in sorted(chosen)], options=attempts)
