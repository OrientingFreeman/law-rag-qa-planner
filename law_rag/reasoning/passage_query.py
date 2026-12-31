"""Search one assertion, without exam metadata, sibling assertions or predicted truth."""

from dataclasses import dataclass
import re
from .meaning_frame import parse
from .ratio_sections import readings
from .exam_live import digest

# Query expansion only. Related expressions are not legal equivalences.
CONCEPTS = {
    "기피": ("기피신청", "소송진행정지", "소송절차정지"),
    "보강증거": ("자백", "범행을인정", "보강법칙"),
    "필요적변호": ("국선변호", "변호인없이", "변호인없는", "변호인이없는"),
    "송달": ("공시송달", "등본", "공소장부본", "재판서"),
    "공소장변경": ("공소사실의동일성", "심판대상", "일부철회", "공소취소"),
    "양형": ("구형", "의견진술", "형의양정"),
    "증거동의": ("증거로함에동의", "동의한다는", "일괄동의"),
    "동일습벽": ("상습범", "상습사기", "동일한습벽"),
    "열람등사": ("열람·등사", "수사서류", "서면의교부"),
    "접견교통": ("접견교통권", "변호인접견", "접견제한"),
    "증거능력": ("당연히증거", "통상문서", "특신상태", "신빙할수있는"),
    "항고": ("즉시항고", "준항고", "재항고"),
    "환송": ("파기환송", "환송후", "사건을항소심에환송"),
    "처벌불원": ("반의사불벌", "처벌을희망", "처벌을원하지"),
    "국민참여재판": ("배심원", "참여재판"),
    "경합범": ("병합심리", "병합하여", "하나의형"),
    "위법수집": ("적법절차", "위법한압수", "2차적증거"),
}
HINTS = {
    "기피": ("22",),
    "보강증거": ("310",),
    "필요적변호": ("33", "282"),
    "공소장변경": ("298", "255"),
    "양형": ("302", "383"),
    "증거동의": ("318",),
    "열람등사": ("266-4",),
    "접견교통": ("34",),
    "증거능력": ("314", "315"),
    "항고": ("402", "403"),
    "위법수집": ("308-2",),
}
ARTICLE = re.compile(r"제(\d+)조(?:의(\d+))?")


def articles(s):
    return {m[1] + ("-" + m[2] if m[2] else "") for m in ARTICLE.finditer(s)}


def concepts(s):
    return {name for name, aliases in CONCEPTS.items() if name in s or any(a in s for a in aliases)}


def grams(s, n):
    return {s[i : i + n] for i in range(len(s) - n + 1)}


@dataclass(frozen=True)
class Query:
    text: str
    identity: str
    topics: tuple
    cited: tuple
    related: tuple
    elements: tuple
    effect: str

    def terms(self):
        s = readings(self.text)
        return grams(s, 3) | grams(s, 4) | set(self.topics) | set(self.elements)

    def trace(self):
        return dict(
            identity=self.identity,
            topics=self.topics,
            cited=self.cited,
            related=self.related,
            elements=digest(self.elements),
            effect=self.effect,
        )


def query(text):
    f = parse(text)
    s = readings(text)
    topics = concepts(s)
    cited = articles(s)
    related = {k for name in topics for k in HINTS.get(name, ())} - cited
    values = {
        readings(p.read(text))
        for name in ("procedure", "actor", "object", "action", "time", "exception")
        for p in f.axes[name]
    }
    return Query(
        text,
        digest(text),
        tuple(sorted(topics)),
        tuple(sorted(cited)),
        tuple(sorted(related)),
        tuple(sorted(t for t in values if len(t) > 1)),
        f.atom.family if f.atom else "unknown",
    )
