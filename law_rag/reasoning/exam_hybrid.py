"""Fuse BM25, legal concept features and multilingual embeddings before pairwise ranking."""

from collections import Counter, defaultdict
from math import log
from hashlib import sha256

from .exam_live import digest
from .exam_queries import expand
from .exam_retrieval import ConceptGrounding
from .exam_search import features, normalize


def terms(text):
    s = normalize(text)
    return Counter(s[i : i + n] for n in (2, 3) for i in range(len(s) - n + 1))


class BM25:
    def __init__(self, texts):
        if not texts:
            raise ValueError("empty corpus")
        self.postings = defaultdict(list)
        self.lengths = {}
        for key, value in texts.items():
            freq = terms(value)
            self.lengths[key] = sum(freq.values())
            for term, n in freq.items():
                self.postings[term].append((key, n))
        self.avg = max(1, sum(self.lengths.values()) / len(texts))

    def rank(self, text):
        keys = terms(text)
        scores = Counter()
        norm = 0
        for term in sorted(keys):
            hits = self.postings.get(term, ())
            idf = log((len(self.lengths) + 1) / (len(hits) + 0.5))
            norm += idf
            for key, n in hits:
                scores[key] += (
                    idf * n * 2.2 / (n + 1.2 * (0.25 + 0.75 * self.lengths[key] / self.avg))
                )
        return {k: v / norm for k, v in scores.items()} if norm else {}


def matrix(texts, encoder, cache=None):
    import numpy as np
    from .exam_embeddings import FILES

    signature = digest([FILES, texts])
    if cache and cache.exists():
        with np.load(cache, allow_pickle=False) as archive:
            vectors = archive["matrix"]
            if (
                str(archive["inputs"]) != signature
                or str(archive["checksum"]) != sha256(vectors.tobytes()).hexdigest()
            ):
                raise ValueError("embedding cache mismatch")
    else:
        vectors = np.asarray(list(encoder.encode(texts)), dtype=np.float32)
        if cache:
            with cache.open("xb") as f:
                np.savez(
                    f,
                    inputs=signature,
                    matrix=vectors,
                    checksum=sha256(vectors.tobytes()).hexdigest(),
                )
    if vectors.shape != (len(texts), 384) or not np.isfinite(vectors).all():
        raise ValueError("invalid embedding matrix")
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    if np.any(norms == 0):
        raise ValueError("zero embedding")
    return vectors / norms


class HybridIndex:
    def __init__(self, engine, encoder, cache=None):
        self.concepts = ConceptGrounding(engine)
        self.keys = sorted(self.concepts.vectors)
        texts = {k: engine.sources[k].title[:50] + " " + engine.sources[k].text for k in self.keys}
        self.sparse = BM25(texts)
        self.encoder = encoder
        self.vectors = matrix(list(texts.values()), encoder, cache)

    def retrieve(self, stem, claims):
        queries = [expand(stem, claim) for claim in claims]
        vectors = matrix([q.contextual for q in queries], self.encoder)
        sims = vectors @ self.vectors.T
        for q, sim in zip(queries, sims, strict=True):
            dense = {k: round(float(s), 6) for k, s in zip(self.keys, sim, strict=True)}
            sparse = self.sparse.rank(q.canonical)
            for alt in (*q.alternatives, q.contextual):
                for k, score in self.sparse.rank(alt).items():
                    sparse[k] = max(sparse.get(k, 0), score * 0.85)
            v = self.concepts.vector(features(q.original))
            cv = Counter()
            for t, w in v.items():
                for k, x in self.concepts.inverted.get(t, ()):
                    cv[k] += x * w
            channels = [cv, sparse, dense]
            fusion = Counter()
            for scores in channels:
                for i, k in enumerate(sorted(scores, key=lambda k: (-scores[k], k))[:24]):
                    if scores[k] > 0:
                        fusion[k] += 1 / (12 + i)
            candidates = []
            for k in sorted(fusion, key=lambda k: (-fusion[k], k))[:8]:
                concept, lexical, semantic = [round(float(c.get(k, 0)), 6) for c in channels]
                candidates.append(
                    dict(
                        id=k,
                        concept=concept,
                        bm25=lexical,
                        dense=semantic,
                        fusion=round(fusion[k] * 4, 6),
                    )
                )
            yield q, candidates
