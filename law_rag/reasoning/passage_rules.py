"""Stage 230. Extract reviewable candidate rules, never votes from similarity."""

import re
from dataclasses import asdict, dataclass
from .passage_sections import Passage, by_number, readings
from .passage_query import grams, articles
from .exam_live import digest

LIMIT = re.compile(r"다만|예외|경우외|특별한사정|한하여|제외|한도에서|불구하고")
EFFECT = re.compile("없|무효|효력|못하|유효|아니|할수|허용|해야|인정|보아야|해당|위반|된다")
GUARD = re.compile("경우|때에는|이라면|다면|되면|더라도|있어서는|한때|하더라도|한경우")


@dataclass(frozen=True)
class Candidate:
    issue: Passage
    citations: Passage
    summary: Passage | None
    reasons: tuple
    effect: int
    guards: tuple
    limits: tuple

    def trace(self, doc):
        spans = (
            [self.issue, self.citations]
            + ([self.summary] if self.summary else [])
            + list(self.reasons)
        )
        for p in spans:
            p.raw(doc)
        return dict(
            spans=[asdict(p) for p in spans],
            effect=self.effect,
            guards=self.guards,
            limits=self.limits,
        )


def extract(doc, parts, q):
    words = grams(readings(q.text), 3)
    body = [p for p in parts if p.field == "body"]
    for issue in (x for x in parts if x.field == "issue"):
        cite = by_number(parts, "articles", issue.number)
        summary = by_number(parts, "summary", issue.number)
        title = readings(issue.raw(doc))
        anchors = grams(title, 3) & words
        if len(anchors) < 2 or (not cite and doc["articles"].strip()):
            continue
        if doc["summary"].strip() and not summary:
            continue
        if "사례" in title or "사안에서" in title:
            continue
        for i, p in enumerate(body):
            if p.role != "doctrine" and not (p.role == "application" and summary):
                continue
            s = readings(p.raw(doc))
            source = cite or p
            if not articles(readings(source.raw(doc))):
                continue
            if not EFFECT.search(s) or len(grams(s, 3) & anchors) < 2:
                continue
            if (
                p.role == "application"
                and len(grams(readings(summary.raw(doc)), 3) & grams(s, 3) & words) < 4
            ):
                continue
            # Keep adjacent statutory premises and trailing exceptions, never cross parties.
            start = i
            while start > 0 and i - start < 2 and body[start - 1].role in ("citation", "doctrine"):
                prev = readings(body[start - 1].raw(doc))
                if not (
                    body[start - 1].role == "citation"
                    or articles(prev) & articles(readings(source.raw(doc)))
                ):
                    break
                start -= 1
            end = i + 1
            while end < len(body) and LIMIT.match(readings(body[end].raw(doc))):
                end += 1
            window = tuple(body[start:end])

            def markers(regex):
                return tuple(
                    (r.number, m.start(), digest(m[0]))
                    for r in window
                    for m in regex.finditer(readings(r.raw(doc)))
                )

            yield Candidate(
                issue, source, summary, window, p.number, markers(GUARD), markers(LIMIT)
            )
