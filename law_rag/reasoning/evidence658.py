"""Review-only passage proposals. The broader search is never eligible for a proof."""

from dataclasses import dataclass
import re
from .semantic650 import passages, Span, terms, dice, compact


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


_REPORT = re.compile(
    r"원심(?:은|이|판결이유|법원은)|제1심은|소론|논지|상고이유|주장(?:은|에|하)|공소사실의요지|기록에의하면|사실을알수있다|판단하였다"
)
_FRAME = re.compile(
    r"(?P<actor>검사|법원|피고인|변호인|피해자|피의자|사법경찰관)(?:이|가|은|는)\s+(?P<object>[가-힣]{2,10})(?:을|를)\s*(?P<verb>신청|제출|청구|발부|송달|작성|선임)하"
)
_PASSIVE = re.compile(
    r"(?P<object>[가-힣]{2,10})(?:이|가|은|는)\s+(?P<actor>검사|법원|피고인|변호인|피해자|피의자|사법경찰관)에\s*의(?:하여|해)\s*(?P<verb>신청|제출|청구|발부|송달|작성|선임)되"
)


def frames(text):
    """Explicit agents only. A shared frame says nothing about truth or polarity."""
    return {
        (m["actor"], m["object"], m["verb"])
        for pattern in (_FRAME, _PASSIVE)
        for m in pattern.finditer(text)
    }


def warnings(body, span):
    text = compact(span.text)
    if _REPORT.search(text):
        yield "report"
    if any(
        text.count(l) != text.count(r)
        for l, r in [("“", "”"), ("‘", "’"), ("「", "」"), ("(", ")")]
    ):
        yield "boundary"
    if re.match(r"\s*(다만|그러나|단,)", body[span.end :]):
        yield "qualification"
    if _REFERENCE.search(span.text):
        yield "reference"


def screened(q, docs, ranked):
    wanted = frames(q)
    for rank, c in ranked:
        if set(warnings(docs[c.key]["body"], c.span)) - {"reference"}:
            continue
        found = frames(c.span.text)
        if wanted and found and wanted.isdisjoint(found):
            continue
        yield rank, c


def best(ranked):
    return max((c for _, c in ranked), key=lambda c: c.score, default=None)


_ALIASES = {"부친": "아버지", "모친": "어머니", "불복신청": "불복"}
_PARENTS = {
    "아버지": "부모",
    "어머니": "부모",
    "항소": "상소",
    "상고": "상소",
    "항고": "상소",
    "전자문서": "문서",
}


def coverage(query, source):
    def names(words):
        return {_ALIASES.get(w, w) for w in words}

    a, b = names(query), names(source)
    weak = sum(
        _PARENTS.get(w) in b or any(_PARENTS.get(z) == w for z in b) for w in a - b
    )
    return (len(a & b) + 0.25 * weak) / max(1, len(a))


def rerank(q, clean, morph):
    from .semantic650 import roles, role_score

    wanted = morph.words(q)
    role = roles(morph.features(q))
    choices = []
    for rank, c in sorted(clean, key=lambda x: -x[1].score)[:10]:
        text = c.span.text
        score = (
            0.50 * c.score
            + 0.35 * coverage(wanted, morph.words(text))
            + 0.15 / (rank + 1)
        )
        score += role_score(role, roles(morph.features(text)))
        choices.append((score, c))
    return max(choices, key=lambda pair: pair[0])[1] if choices else None


def shortlist(q, docs, keys, limit=10):
    if limit < 1:
        raise ValueError("empty shortlist")
    candidates = screened(q, docs, pool(q, docs, keys))
    return [c for _, c in sorted(candidates, key=lambda pair: -pair[1].score)[:limit]]


def inspect(q, c, body):
    """Replay the complete original claim without using a model or siblings."""
    from . import grounded640 as g

    span = c.span.verify(body)
    if span not in passages(body) or set(warnings(body, span)) - {"reference"}:
        raise ValueError("not screened")
    check = g.decide(q, span.text)
    if check.value is None:
        return check
    certificate = g.prove(q, span.text)
    if not g.replay(certificate, q, span.text) or certificate.value is not check.value:
        raise ValueError("replay failed")
    return check


def consensus(values):
    votes = {v for v in values if type(v) is bool}
    return next(iter(votes)) if len(votes) == 1 else None
