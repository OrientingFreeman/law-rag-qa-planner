"""Extract dated rule frames from the court's reasons, independently of exams."""

from dataclasses import dataclass, asdict
import re
from .passage_sections import SPLIT, bench, readings, Passage
from .exam_live import digest

OPINION = re.compile("반대의견(?!지에서)|별개의견|보충의견|소수의견")
CLOSE = re.compile(r"주문과\s*같이\s*(?:판결|결정)한다\s*\.")
LIMIT = re.compile(r"다만|특별한사정|제외|예외|경우외|없는한|불구하고|한하여")


def reasons(doc):
    body = doc["body"]
    marks = list(SPLIT.finditer(body))
    if len(marks) != 1:
        return
    start = marks[0].end()
    end = len(body)
    summary = readings(doc["summary"])
    plenary = bench(doc) == "plenary"
    if plenary:
        closes = list(CLOSE.finditer(body, start))
        if len(closes) != 1 or not re.match(r"(?:\[1\])?\[다수의견\]", summary):
            return
        end = closes[0].end()
        summary = OPINION.split(summary, 1)[0]
    if OPINION.search(readings(body[start:end])):
        return
    return start, end, summary, plenary


@dataclass(frozen=True)
class Element:
    axis: str
    claim: str
    authority: str


@dataclass(frozen=True)
class Schema:
    relation: str
    issue: str
    laws: str
    elements: tuple[Element, ...]
    # The window must carry an independently recognizable disposition.
    conclusion: str
    holding: bool
    positive: str
    negative: str
    summary: str = ""
    mode: str = "rule"
    limit: str = ""


def bind(pattern, s):
    m = re.search(pattern, s)
    if m:
        return (m.start(), m.end(), digest(m[0]))


def extract(doc, schema):
    issue = bind(schema.issue, readings(doc["issue"]))
    if not issue:
        return
    domain = reasons(doc)
    if not domain:
        return
    start, end, summary, plenary = domain
    if plenary and not schema.summary:
        return
    corroboration = bind(schema.summary, summary) if schema.summary else None
    if schema.summary and not corroboration:
        return
    body = doc["body"]
    # Keep original rather than normalized offsets. Never concatenate nonadjacent holdings.
    boundaries = (
        [start]
        + [
            m.end()
            for m in re.compile(r"(?<=다)\s*[.]|(?<=참조\))[.]").finditer(body, start)
            if m.end() < end
        ]
        + [end]
    )
    for i, (a, b) in enumerate(zip(boundaries, boundaries[1:])):
        if not re.search(schema.conclusion, readings(body[a:b])):
            continue
        for j in range(i, max(-1, i - 4), -1):
            begin = boundaries[j]
            raw = body[begin:b]
            s = readings(raw)
            if len(s) > 1800:
                break
            outcome = bind(schema.conclusion, s)
            if not outcome or outcome[1] <= len(readings(body[begin:a])):
                continue
            if schema.mode == "rule" and re.search(
                "원심은|제1심은|주장한다|라는주장|기록에의하면|주장의요지", s
            ):
                continue
            if schema.mode == "affirmed" and not re.search("잘못이없다|정당하고|위법이없다", s):
                continue
            if schema.mode == "rejected" and "받아들일수없다" not in s:
                continue
            if re.match("다만|그러나", readings(body[b:end][:30])):
                continue
            limits = [m.start() for m in LIMIT.finditer(s)]
            if limits and not (schema.limit and re.search(schema.limit, s)):
                continue
            elements = [(e.axis, bind(e.authority, s)) for e in schema.elements]
            if any(not match for _, match in elements):
                continue
            passage = Passage("body", i, begin, b, digest(raw), schema.mode)
            passage.raw(doc)
            return dict(
                relation=schema.relation,
                issue=issue,
                summary=corroboration,
                passage=asdict(passage),
                majority=plenary,
                conditions=elements,
                exceptions=limits,
                effect=outcome,
                holding=schema.holding,
                day=doc["day"],
            )
