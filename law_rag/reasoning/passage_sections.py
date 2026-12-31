"""Segment the court's own reasons without treating a party's position as a rule."""

from dataclasses import dataclass
import re
from .exam_reason_catalog import SPLIT, SEPARATE

CUT = re.compile(r"(?<=다)\s*[.。](?=\s|$)|(?<=참조\))\s*\.(?=\s|$)")
from .exam_precedent_sources import RECORD, LOWER, CHANGE, OPINION
from .doctrine_lineage import bench
from .ratio_sections import sections, readings
from .exam_live import digest


@dataclass(frozen=True)
class Passage:
    field: str
    number: int
    start: int
    end: int
    checksum: str
    role: str

    def raw(self, doc):
        s = doc[self.field]
        if (
            not 0 <= self.start < self.end <= len(s)
            or digest(s[self.start : self.end]) != self.checksum
        ):
            raise ValueError("detached passage")
        return s[self.start : self.end]


def classify(raw):
    s = readings(raw)
    if SEPARATE.search(raw) or CHANGE.search(raw):
        return "review"
    if re.search("주장한다|라고주장|주장하는바|라는취지이다|논지는|주장의요지|주장하면서", s):
        return "party"
    if LOWER.search(raw) or re.search("원심은|원심판결이유에의하면|제1심은", s):
        return "lower"
    if RECORD.search(raw) or re.search("기록에의하면|사실을알수있|사실을인정", s):
        return "facts"
    if re.search("이사건|이사안|원심의조치|공소외|이에비추어|이에따르면|기록에비추어|원심판단", s):
        return "application"
    if re.search("규정하고있다|규정되어있다|규정한다", s):
        return "citation"
    if re.search("여부를판단한다|상고이유를판단|주문과같이|이유없다", s):
        return "disposition"
    if re.search(
        "경우|법리|해야|같다|효력|있다|없다|아니다|해당|무효|증거|허용|인정|의미|보아야", s
    ):
        return "doctrine"
    return "other"


def partition(doc):
    out = []
    for name in ("issue", "summary", "articles"):
        cursor = 0
        for n, s in sections(doc.get(name) or ""):
            a = doc[name].index(s, cursor)
            cursor = a + len(s)
            out.append(Passage(name, n, a, cursor, digest(s), name))
    body = doc["body"]
    marks = list(SPLIT.finditer(body))
    if (
        len(marks) != 1
        or bench(doc) == "plenary"
        or SEPARATE.search(body)
        or CHANGE.search(body)
        or OPINION.search(doc["summary"])
    ):
        return tuple(out)
    a = marks[0].end()
    for n, b in enumerate([m.end() for m in CUT.finditer(body, a)] + [len(body)]):
        raw = body[a:b]
        if raw.strip():
            out.append(Passage("body", n, a, b, digest(raw), classify(raw)))
        a = b
    return tuple(out)


def by_number(parts, field, n):
    # Never assign another numbered issue's holding to this issue.
    records = [p for p in parts if p.field == field]
    return next((p for p in records if p.number == n), None)
