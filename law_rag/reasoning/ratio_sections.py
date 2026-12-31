"""A case file preserves the boundary between court reasoning and party narratives."""

from dataclasses import dataclass
import re
from .exam_live import digest
from .exam_reason_catalog import SPLIT, SEPARATE, CHANGE
from .exam_precedent_sources import RECORD, LOWER, OPINION
from .exam_doctrine import DANGER, CUT, FACT
from .doctrine_lineage import bench
from .doctrine_frames import readings, locate

NUM = re.compile(r"[\[［](\d+)[\]］]")
APPLICATION = re.compile("위법이|이사건|원심의판단|이에따르면|그렇다면|위법리에|상고이유|기록상")
RULE = re.compile("경우|원칙|규정|하여야|해야한다|할수|하지못|의미한다|해당한다|허용되지|되는때")
CITATION = re.compile(
    r"\(대법원\d{4}[.]\d{1,2}[.]\d{1,2}[.](?:선고|자)\d{2,4}(?:도|모)\d+(?:판결|결정)(?:등)?참조\)"
)


@dataclass(frozen=True)
class Segment:
    kind: str
    start: int
    end: int
    fingerprint: str


def segments(body):
    matches = list(SPLIT.finditer(body))
    if len(matches) != 1:
        return
    start = matches[0].end()
    for end in [m.end() for m in CUT.finditer(body, start)] + [len(body)]:
        raw = body[start:end]
        if raw.strip():
            s = "".join(raw.split())
            if SEPARATE.search(raw) or CHANGE.search(raw):
                kind = "review"
            elif (
                RECORD.search(raw) or LOWER.search(raw) or re.search("기록에의하면|사실을알수있", s)
            ):
                kind = "facts"
            elif APPLICATION.search(s) or FACT.search(s):
                kind = "application"
            elif RULE.search(s):
                kind = "rule"
            else:
                kind = "other"
            yield Segment(kind, start, end, digest(raw))
        start = end


def sections(text):
    marks = list(NUM.finditer(text))
    if not marks:
        if text.strip():
            yield 0, text.strip()
        return
    if text[: marks[0].start()].strip() or [int(m[1]) for m in marks] != list(
        range(1, len(marks) + 1)
    ):
        return
    for i, m in enumerate(marks):
        yield i + 1, text[m.end() : marks[i + 1].start() if i + 1 < len(marks) else None].strip()


def reasons(doc):
    parts = SPLIT.split(doc["body"])
    if (
        len(parts) != 2
        or bench(doc) == "plenary"
        or SEPARATE.search(doc["body"])
        or CHANGE.search(doc["body"])
        or OPINION.search(doc["summary"])
    ):
        return
    return readings(parts[1])


@dataclass(frozen=True)
class Located:
    source: str
    number: int
    day: str
    ref: str
    paragraph: str
    anchor: str
    summary: tuple
    body: tuple
    document: str
    mode: str

    def trace(self):
        return dict(
            id=f"{self.source}:{self.number}",
            day=self.day,
            ref=self.ref,
            document=self.document,
            summary=self.summary,
            reasons=self.body,
            mode=self.mode,
            hash=digest(self.anchor),
            parent=digest(self.paragraph),
        )


def bind(key, doc, number, paragraph, anchor, body):
    """Bind a whole holding or its terminal rule, retaining its full parent.

    Positions refer to normalized summary and reasons, before stripping citations.
    A mismatch is not repaired by edit distance.
    """
    if not anchor or not paragraph.endswith(anchor) or len(anchor) < 24 or DANGER.search(paragraph):
        return
    head = readings(doc["summary"])
    a = locate(head, anchor)
    if not a:
        return
    candidates = []
    for mode, variant in (
        ("exact", anchor),
        ("demonstrative", anchor.replace("인경우장애의정도", "인경우그장애의정도")),
    ):
        if mode != "exact" and variant == anchor:
            continue
        pos = locate(body, variant)
        if pos:
            candidates.append((mode, pos))
    if not candidates and "." in anchor:
        # Only a named, dated citation may interrupt the same sequence of sentences.
        for cite in CITATION.finditer(body):
            reduced = body[: cite.start()] + body[cite.end() :]
            pos = locate(reduced, anchor)
            if pos and pos[0] < cite.start() < pos[1]:
                candidates.append(("citation", (pos[0], pos[1] + len(cite[0]))))
    if len(candidates) != 1:
        return
    mode, b = candidates[0]
    if b[1] < len(body) and body[b[1]] not in ".(":
        return
    return Located(key, number, doc["day"], doc["ref"], paragraph, anchor, a, b, digest(doc), mode)


def verify(item, doc):
    if item.document != digest(doc):
        raise ValueError("changed case file")
    body = reasons(doc)
    src = dict(sections(doc["summary"])).get(item.number, "")
    if (
        not body
        or readings(src) != item.paragraph
        or bind(item.source, doc, item.number, item.paragraph, item.anchor, body) != item
    ):
        raise ValueError("detached holding")
    return item.trace()
