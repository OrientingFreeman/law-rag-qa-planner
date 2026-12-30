"""Auditable abstractions of a holding. Never project by dropping a premise."""

from dataclasses import dataclass, asdict
from collections import defaultdict
import re
from .exam_live import digest
from .exam_reason_catalog import SPLIT, SEPARATE
from .exam_precedent_sources import CHANGE, OPINION
from .exam_doctrine import DANGER, FACT, BACK, article_refs
from .exam_modality import standard
from .exam_sources import numbered, tidy
from .rule_frame import frame
from .joint_meaning import normalize

SPECIFIC = re.compile(
    "이사건|이사안|피고인[0-9甲乙]|원심은|공소외|한사례|사안에서|변경되기전|개정되기전|구형사소송법|[①-⑳]"
)
QUALIFIER = re.compile("다만|그러나|제외|예외|불구하고|특별한사정|아니면|한하여|없는한")
END = re.compile(r"(?<=다)[.。](?=\s|$)")


def readings(text):
    s = re.sub(r"(있|없)는것이다(?=[.]|$)", r"\1다", standard(text))
    return s


def locate(haystack, needle):
    i = haystack.find(needle)
    if i < 0 or haystack.find(needle, i + 1) >= 0:
        return None
    return (i, i + len(needle))


def excluded(doc):
    return (
        not doc["summary"]
        or len(SPLIT.split(doc["body"])) != 2
        or "전원합의체" in doc["kind"]
        or OPINION.search(doc["summary"])
        or SEPARATE.search(doc["body"])
        or CHANGE.search(doc["body"])
        or DANGER.search(standard(doc["summary"]))
    )


@dataclass(frozen=True)
class Principle:
    key: str
    source: str
    ref: str
    day: str
    text: str
    unit: str
    guards: tuple
    exceptions: tuple
    effect: str
    actors: tuple
    authority: tuple
    mode: str
    summary: tuple
    reasons: tuple
    document: str
    standalone: bool

    def trace(self):
        return dict(
            id=self.key,
            source=self.source,
            ref=self.ref,
            day=self.day,
            hash=digest(self.text),
            document=self.document,
            summary=self.summary,
            reasons=self.reasons,
            binding=digest(asdict(self)),
        )

    def signature(self):
        # A context-dependent clause may only recur with the same parent.
        m = normalize(self.text)
        return digest(
            [
                asdict(m) if m else self.text,
                self.guards,
                self.exceptions,
                self.actors,
                self.unit if not self.standalone else None,
            ]
        )


def extract(src, doc):
    if excluded(doc):
        return
    try:
        summaries = numbered(tidy(doc["summary"]))
    except ValueError:
        return
    reasons = readings(SPLIT.split(doc["body"])[1])
    head = readings(doc["summary"])
    binding = digest(doc)
    for number, paragraph in summaries.items():
        parts = [s for s in END.split(paragraph) if s.strip()]
        unit = readings(paragraph)
        for i, s in enumerate(parts):
            text = readings(s)
            if (
                not 24 <= len(text) <= 520
                or not text.endswith("다")
                or SPECIFIC.search(text)
                or FACT.search(text)
            ):
                continue
            a, b = locate(head, text), locate(reasons, text)
            if not a or not b:
                continue
            p = frame(s)
            guards = tuple((x[0], x[1]) for x in p.requirement)
            limits = tuple(m[0] for m in QUALIFIER.finditer(text))
            standalone = (
                len(parts) == 1
                and not BACK.search(text)
                and not re.search(r"[.]|위와같|이러한|위규정|그경우", text)
            )
            yield Principle(
                f"{src}.{number}#{i}",
                src,
                doc["ref"],
                doc["day"],
                text,
                unit,
                guards,
                limits,
                p.effect,
                p.subject,
                article_refs(s),
                p.modality,
                a,
                b,
                binding,
                standalone,
            )


def verify(item, doc):
    if item.document != digest(doc) or item not in extract(item.source, doc):
        raise ValueError("detached ratio or opinion")
    return item.trace()


def common_principles(items):
    groups = defaultdict(set)
    for item in items:
        groups[item.signature()].add(item.ref)
    return {k: sorted(refs) for k, refs in groups.items() if len(refs) > 1}
