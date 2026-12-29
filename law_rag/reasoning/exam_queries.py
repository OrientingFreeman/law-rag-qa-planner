"""Search-only reformulations. Never substitute them for the claim sent to the verifier."""

from dataclasses import dataclass
import re
from .exam_search import normalize
from .exam_authorities import structure

# Restrict recall expansion to phrases, without rewriting the polarity of a predicate.
ALIASES = (
    ("공소제기", "기소"),
    ("불이익변경", "형의가중"),
    ("소송기록", "재판기록"),
    ("피의자신문조서", "피신조서"),
    ("입증책임", "증명책임", "거증책임"),
    ("변호인선임", "변호인을선임"),
    ("환부", "반환"),
    ("구두", "구술"),
    ("고소취소", "고소의취소", "고소를취소"),
    ("상소기간", "상소제기기간"),
    ("공소장변경", "공소장의변경"),
    ("증거능력", "증거로할수"),
    ("정식재판청구", "정식재판의청구"),
    ("열람등사", "열람복사"),
)


@dataclass(frozen=True)
class Query:
    original: str
    topic: str
    canonical: str
    alternatives: tuple
    actor: str

    @property
    def contextual(self):
        return " ".join(x for x in (self.topic, self.actor, self.original) if x)


def expand(stem, claim):
    head = stem.partition("?")[0]
    head = re.split(
        r"에\s*(?:관한|대한)\s*설명|다음\s*설명|(?:옳지\s*않은|옳은|적절한|적절하지\s*않은)\s*것",
        head,
    )[0]
    topic = re.sub(r"^(?:다음\s*중|<보기>의?)\s*", "", head).strip()[:72]
    body = normalize(claim)
    alternatives = []
    for family in ALIASES:
        for term in family:
            if term in body:
                alternatives.extend(body.replace(term, alt, 1) for alt in family if alt != term)
                break
    actors = re.findall(
        r"(?:사법경찰관|피고인|피의자|검사|변호인|법원|재판장)(?:이|가|은|는)", topic
    )
    actor = actors[0] if len(actors) == 1 and not structure(claim)["actor"] else ""
    if actor:
        alternatives.append(actor + body)
    return Query(claim, topic, body, tuple(dict.fromkeys(alternatives))[:4], actor)
