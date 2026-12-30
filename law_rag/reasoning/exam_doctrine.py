"""Extract only located candidates. Issues and case-specific observations never vote."""

import re
from dataclasses import dataclass
from .exam_live import digest
from .exam_precedent_sources import DOCKET, OPINION
from .exam_modality import standard

ARTICLE = re.compile(r"형사소송법\s*제\s*(\d+)조(?:의(\d+))?(?:\s*제(\d+)항)?")
CUT = re.compile(r"(?<=다)[.。](?=\s|$)")
FACT = re.compile(
    "이사건|원심이|원심은|기록에의하면|사실관계|한사례|한사안|[甲乙丙丁]|공소외|피고인[0-9]"
)
BACK = re.compile(
    "^(?:이러한|이와같|이경우|그러나|다만|그런데|위와같|위규정|이를|그경우|이에따라|그렇다면|따라서|그결과|그판단|그러므로)"
)
DANGER = re.compile(
    "별개의견|반대의견|다수의견|보충의견|변경한다|구형사소송법|종전규정|개정되기전|\\[중략\\]|…"
)
GUARD = re.compile("경우에는|때에는|경우에만|때에만|경우에도|때에도|없는한|에한하여|이상은|한다면")
EXCEPT = re.compile("다만|그러나|특별한사정|불구하고|예외|제외하고")


@dataclass(frozen=True)
class Span:
    key: str
    section: str
    start: int
    end: int
    fingerprint: str
    kind: str
    condition: str
    conclusion: str
    exceptions: tuple
    laws: tuple
    citations: tuple

    def resolve(self, u):
        if self.key != u.key or self.section not in ("text", "title"):
            raise ValueError("foreign source")
        raw = getattr(u, self.section)
        t = raw[self.start : self.end]
        if not 0 <= self.start < self.end <= len(raw) or self.fingerprint != digest(
            [u.source, u.ref, u.day, u.status, raw, self.start, self.end]
        ):
            raise ValueError("changed span")
        return t


def article_refs(raw):
    return tuple(dict.fromkeys((a + ("-" + b if b else ""), p) for a, b, p in ARTICLE.findall(raw)))


def parts(u, section="text"):
    raw = getattr(u, section)
    spans = []
    start = 0
    for end in [m.end() for m in CUT.finditer(raw)] + [len(raw)]:
        while start < end and raw[start].isspace():
            start += 1
        if end > start and raw[start:end].strip():
            spans.append((start, end))
        start = end
    for i, (a, b) in enumerate(spans):
        text = raw[a:b]
        s = standard(text)
        split = list(GUARD.finditer(s))
        pos = split[-1].end() if split else 0
        if section == "title":
            kind = "issue"
        elif not u.case:
            kind = "provision"
        elif OPINION.search(raw) or DANGER.search(standard(raw)):
            kind = "review"
        elif FACT.search(s):
            kind = "application"
        elif BACK.search(s) or (
            i + 1 < len(spans) and re.match("다만|그러나|단[, ]|예외", raw[spans[i + 1][0] :])
        ):
            kind = "dependent"
        elif len(s) < 12 or not s.endswith("다") or s.count("“") != s.count("”"):
            kind = "review"
        else:
            kind = "principle"
        yield Span(
            u.key,
            section,
            a,
            b,
            digest([u.source, u.ref, u.day, u.status, raw, a, b]),
            kind,
            s[:pos],
            s[pos:],
            tuple(s[m.start() :] for m in EXCEPT.finditer(s)),
            article_refs(text),
            tuple(dict.fromkeys(m[0] for m in DOCKET.finditer(text))),
        )


def extract_unit(u):
    if u.case and u.title:
        yield from parts(u, "title")
    yield from parts(u)


def reasons(doc):
    """The verified cache has selected reason paragraphs, not a complete transcript."""
    for row in doc.get("facts", ()):
        if row["start"] < 0 or row["end"] - row["start"] != len(row["text"]):
            continue
        yield dict(
            section="reasons",
            paragraph=row["paragraph"],
            start=row["start"],
            end=row["end"],
            kind=row["kind"],
            source=doc["reason_digest"],
            fingerprint=digest(row["text"]),
            citations=[m[0] for m in DOCKET.finditer(row["text"])],
        )
