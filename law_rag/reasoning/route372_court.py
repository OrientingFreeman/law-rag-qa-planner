"""370. Separate authority from application and keep a verifiable passage audit."""

from dataclasses import dataclass
import re

from .auto298_text import paragraphs, NEXT_LIMIT
from .match366_frame import digest, surface
from .match366_sources import holdings
from .exam_precedent_sources import OPINION
from .route372_rank import score
from .route372_terms import extract

FACT = re.compile(
    r"이사건|이사안|이건에서|위피고인|본건|인정된사실|원심|기록에|판시사실|한사례|"
    r"피고인[甲乙丙丁A-Z0-9]|공소외|이와같은사정|따르면|증언에의하면"
)


@dataclass(frozen=True)
class Passage:
    lane: str
    start: int
    end: int
    fingerprint: str
    terms: object


def lanes(doc):
    ps = paragraphs(doc)
    for i, p in enumerate(ps):
        raw = doc["body"][p.start : p.end]
        if digest(raw) != p.fingerprint:
            raise ValueError("unbound court passage")
        if p.kind in ("application", "facts") or FACT.search(surface(raw)):
            lane = "case"
        elif p.kind != "principle" or (
            i + 1 < len(ps) and NEXT_LIMIT.search(surface(ps[i + 1].text))
        ):
            lane = "dependent"
        else:
            lane = "principle"
        yield Passage(lane, p.start, p.end, p.fingerprint, extract(raw))


class Court:
    def __init__(self, index, parse):
        self.index = index
        self.parse = parse
        self.cache = {}

    def inspect(self, key):
        b = self.index.book
        sup = self.index.supplement
        doc = b.tl.docs.get(key) or sup.docs[key]
        if key in self.cache:
            return self.cache[key]
        if (
            doc["day"] > b.day
            or key in b.alerts
            or doc["ref"] in b.tl.held
            or doc["ref"] in sup.held
            or OPINION.search(doc["summary"] + doc["issue"])
        ):
            result = ("review", (), ())
        else:
            parts = tuple(lanes(doc))
            allowed = {
                (p.start, p.end, p.fingerprint) for p in parts if p.lane == "principle"
            }
            rules = []
            if allowed:
                for frame, units in holdings(self.index, key, self.parse):
                    u = units[0]
                    if (*u["span"], u["hash"]) in allowed:
                        rules.append((frame, units))
            result = ("available" if parts else "unsegmented", parts, tuple(rules))
        self.cache[key] = result
        return result

    def nearest(self, terms, key):
        status, parts, _ = self.inspect(key)
        if not parts:
            return status, 0, ""
        # Diagnostic only. A fact may rank above the law and never authorize it.
        p = max(parts, key=lambda p: score(terms, p.terms))
        return p.lane, score(terms, p.terms), p.fingerprint
