"""252. Closed grammatical rewrites with reversible source provenance."""

from dataclasses import dataclass, asdict
import re

from .exam_live import digest
from .extract_schema import span, Span
from .semantics256_frame import frame, Frame

# No global negation stripping. An embedded quotation remains opaque.
GROUPS = (
    ("그후", r"그뒤(?=에|이|상|경|변|다|제|법|피|고|수|검|공)"),
    ("이루어진", r"이뤄진"),
    ("단독으로", r"스스로단독으로"),
    ("절차에서", r"절차내에서"),
    ("경우에는", r"경우라면(?!(?:서|서도))"),
    ("제1심", r"第一審"),
    ("항소심", r"抗訴審"),
    ("상고심", r"上告審"),
    ("증거능력", r"證據能力"),
    ("형사소송법", r"刑事訴訟法"),
    ("피고인", r"被告人"),
    ("변호인", r"辯護人"),
    ("판결", r"判決"),
    ("법원", r"法院"),
    ("경우에는", r"경우에있어서는"),
    ("하여야한다", r"하지아니하면안된다$|하지않으면안된다$|할의무가있다$|해야한다$"),
    ("할의무가없다", r"하여야하는것은아니다$|해야하는것은아니다$|할의무는없다$"),
    ("할수없다", r"할수없는것이다$|하는것이허용되지않는다$|하는것이허용되지아니한다$"),
    ("할수있다", r"할수있는것이다$|하는것이허용된다$"),
    ("증거능력이없다", r"증거능력을인정할수없다$|증거능력이인정되지않는다$"),
    ("하지않는다", r"하지아니한다$"),
)
RULE = re.compile("|".join(f"(?P<r{i}>{pattern})" for i, (_, pattern) in enumerate(GROUPS)))
PERSON = re.compile(r"(피고인|피의자|고소인|신청인|변호인|증인)자신이(?!전|후|외|상|하|면|라고)")
# Restrict voice and order changes to an unambiguous one-agent transitive clause.
AGENT = r"법원|검사|재판장|피고인|변호인"
OBJECT = r"서류|기록|증거|영장|공소장|신청|자료|결정문"
VERB = r"제출|교부|접수|발부|취소|기각|송부|열람|검토|작성"
VOICE = re.compile(rf"({OBJECT})[이가]({AGENT})에의하여({VERB})되(었다|어야한다)")
ORDER = re.compile(rf"({OBJECT})[을를]({AGENT})[은는]({VERB})(하였다|하여야한다|할수있다|할수없다)")


def particle(word, pair):
    return pair[0 if (ord(word[-1]) - 0xAC00) % 28 else 1]


@dataclass(frozen=True)
class Edit:
    source: Span
    replacement: str
    rule: str


@dataclass(frozen=True)
class Normal:
    original: Frame
    value: str
    edits: tuple[Edit, ...]

    def verify(self, text):
        if normalize(text) != self:
            raise ValueError("unbound normalization")
        return digest(asdict(self))


def normalize(text):
    f = frame(text)
    protected = {i for c in f.clauses for a in c.embedded for i in range(a.start, a.end)}
    offsets = [i for i, ch in enumerate(text.rstrip(" .。\n\t")) if not ch.isspace()]
    raw = "".join(text[i] for i in offsets)
    if not raw:
        raise ValueError("empty assertion")
    edits = []

    def add(m, value, rule):
        a, b = offsets[m.start()], offsets[m.end() - 1] + 1
        if not protected.isdisjoint(range(a, b)):
            return
        edits.append(Edit(span(text, a, b), value, rule))

    for m in RULE.finditer(raw):
        i = int(m.lastgroup[1:])
        add(m, GROUPS[i][0], str(i))
    for m in PERSON.finditer(raw):
        add(m, m[1] + "이", "reflexive")
    if not edits:
        for pattern in (VOICE, ORDER):
            if m := pattern.fullmatch(raw):
                obj, agent, verb, end = m.groups()
                suffix = {"었다": "하였다", "어야한다": "하여야한다"}.get(end, end)
                add(
                    m,
                    agent + particle(agent, "은는") + obj + particle(obj, "을를") + verb + suffix,
                    "voice_or_order",
                )
    edits.sort(key=lambda e: e.source.start)
    cursor = 0
    parts = []
    for e in edits:
        if e.source.start < cursor:
            raise ValueError("overlapping normalization")
        parts.extend((text[cursor : e.source.start], e.replacement))
        cursor = e.source.end
    parts.append(text[cursor:])
    value = "".join("".join(parts).split()).rstrip(".。")
    return Normal(f, value, tuple(edits))
