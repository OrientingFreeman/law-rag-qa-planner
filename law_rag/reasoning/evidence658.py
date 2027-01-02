"""Review-only passage proposals. The broader search is never eligible for a proof."""

from dataclasses import dataclass
from functools import lru_cache
import re
from .semantic650 import passages, Span, terms, dice, digest, compact


@dataclass(frozen=True)
class Candidate:
    key: str
    span: Span
    score: float


_REFERENCE = re.compile(
    r"(?:위와 같은|이러한|그러한|그 경우|위와같은|이와 같이|이에 따라|그와 같은|위 (?:규정|경우|판단|법리))"
)


def expand(body, span):
    span.verify(body)
    if not _REFERENCE.search(span.text):
        return span
    previous = [p for p in passages(body) if p.end <= span.start]
    if not previous:
        return span
    p = previous[-1]
    if span.end - p.start > 820 or body[p.end : span.start].strip():
        return span
    return Span(p.start, span.end, body[p.start : span.end], span.document).verify(body)


def pool(q, docs, keys):
    words = terms(q)
    ranked = []
    for rank, key in enumerate(keys):
        body = docs[key]["body"]
        for part in passages(body):
            score = dice(words, terms(part.text))
            if score:
                ranked.append((rank, Candidate(key, part, score)))
    return ranked


def choose(q, docs, keys, mode="first"):
    ranked = pool(q, docs, keys)
    if not ranked:
        return
    if mode == "first":
        return min(
            ranked, key=lambda item: (item[0], -item[1].score, item[1].span.start)
        )[1]
    if mode == "lexical":
        return max(ranked, key=lambda item: item[1].score)[1]
    raise ValueError("unknown ranking mode")
