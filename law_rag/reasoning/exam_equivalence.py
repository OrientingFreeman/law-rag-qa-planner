"""Canonicalize entire statements, never nearest-neighbour fragments."""

from collections import defaultdict
import re
from .exam_authority_scope import case_statements, statutory_scope
from .exam_independent import proof
from .exam_evidence_frames import normalize
from .exam_auto import normal

# Only the sentence-initial topic and subject particles are interchangeable here.
SUBJECT = re.compile(
    r"^(법원|검사|재판장|판사|사법경찰관|피고인|변호인|피의자)(?:은|는|이|가)(?=\s)"
)
LAW_PREFIX = re.compile(r"^「형사소송법」상\s*")


def canonical(text):
    text = LAW_PREFIX.sub("", text.strip())
    text = SUBJECT.sub(r"\1:", text)
    s = normalize(normal(text.replace("․", "·")))
    s = s.replace("재심의청구", "재심청구").replace("항소의제기기간", "항소제기기간")
    s = s.replace("상고의제기기간", "상고제기기간")
    s = re.sub(r"(?<=\d)일로한다$", "일이다", s) if re.search("기간은[0-9]+일로한다$", s) else s
    # Join a contrast only when both complete predicates survive the comparison.
    s = re.sub(r"(있|없|않|한)다\.단(?=[가-힣])", r"\1다|단|", s)
    s = re.sub(r"(있|없|않)지만(?=[가-힣])", r"\1다|단|", s)
    return s


class ScopeIndex:
    def __init__(self, engine):
        self.engine = engine
        self.full = defaultdict(list)
        self.laws = []
        for u in engine.sources.values():
            if u.day > engine.day or u.items:
                continue
            if u.case:
                for statement, value in case_statements(u, engine.changed):
                    self.full[canonical(statement)].append((u, value, "reviewed_issue"))
                continue
            if statutory_scope(u, engine.bank)["review_only"]:
                continue
            text = canonical(u.text)
            if len(text) < 10:
                continue
            self.full[text].append((u, True, "whole_provision"))
            self.laws.append((u, text))

    def search(self, text):
        return [
            proof(method, value, [u]) for u, value, method in self.full.get(canonical(text), ())
        ]
