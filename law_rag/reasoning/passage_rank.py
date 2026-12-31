"""Sparse full-text BM25, issue embeddings and weighted reciprocal-rank fusion."""

from collections import Counter, defaultdict
from math import log1p
from .passage_query import articles, concepts, readings
from .exam_live import digest


def order(scores):
    return sorted(scores, key=lambda k: (-scores[k], k))


def fuse(*arms, offset=30):
    scores = Counter()
    for ranking, weight in arms:
        for i, key in enumerate(dict.fromkeys(ranking), 1):
            scores[key] += weight / (offset + i)
    return order(scores)


class Index:
    """Only materialize postings for requested words. Scores use all eligible documents."""

    def __init__(self, docs, queries):
        vocab = set().union(*(q.terms() for q in queries))
        short = {t for t in vocab if len(t) not in (3, 4)}
        self.postings = defaultdict(list)
        self.meta = {}
        for k, d in sorted(docs.items()):
            h = readings(d["issue"] + " " + d["summary"])
            b = readings(d["body"])
            # Separate fields to avoid matching across a section break.
            freq = Counter()
            for s, boost in ((h, 3), (b, 1)):
                for n in (3, 4):
                    for i in range(len(s) - n + 1):
                        w = s[i : i + n]
                        if w in vocab:
                            freq[w] += boost
                for w in short:
                    if w in s:
                        freq[w] += boost
            for word, value in freq.items():
                self.postings[word].append((k, value))
            self.meta[k] = (
                d["day"],
                max(1, len(b) + 3 * len(h)),
                articles(readings(d["articles"])),
                concepts(h),
            )
        self.vocab = vocab
        self.daily = {}

    def corpus(self, day):
        if day not in self.daily:
            lengths = {k: d[1] for k, d in self.meta.items() if d[0] <= day}
            if not lengths:
                raise ValueError("no eligible cases")
            self.daily[day] = (lengths, sum(lengths.values()) / len(lengths))
        return self.daily[day]

    def rank(self, q, day, dense, limit=20):
        lengths, mean = self.corpus(day)
        if set(dense) != set(lengths):
            raise ValueError("vector population mismatch")
        if not q.terms() <= self.vocab:
            raise ValueError("incomplete postings")
        lex = Counter()
        for t in sorted(q.terms()):
            hits = [(k, tf) for k, tf in self.postings.get(t, ()) if k in lengths]
            idf = log1p((len(lengths) - len(hits) + 0.5) / (len(hits) + 0.5))
            for k, freq in hits:
                lex[k] += idf * freq * 2.2 / (freq + 1.2 * (0.25 + 0.75 * lengths[k] / mean))
        legal = {}
        for k in lengths:
            _, _, refs, topics = self.meta[k]
            match = (
                4 * len(refs.intersection(q.cited))
                + len(refs.intersection(q.related))
                + 2 * len(topics.intersection(q.topics))
            )
            if match:
                legal[k] = match
        sparse = order(lex)
        semantic = order(dense)
        # Keep a lexical route for rare terms. Metadata can break ties, not certify a result.
        law = sorted(legal, key=lambda k: (-legal[k], -lex[k], k))
        hybrid = fuse((sparse[:200], 2.0), (semantic[:200], 1.0), (law[:200], 0.7))
        return {
            name: keys[:limit]
            for name, keys in (("bm25", sparse), ("dense", semantic), ("hybrid", hybrid))
        }
