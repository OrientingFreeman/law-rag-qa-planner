"""295. Keep qualifications attached and require a second, intact summary witness for use."""

from dataclasses import dataclass, asdict
import re
from .auto298_text import paragraphs, NEXT_LIMIT
from .auto298_frame import parse, Frame
from .exam_live import digest
from .ratio_sections import sections


def obligations(frame):
    """Coordinates in the normalized stem. No clause is thrown away."""
    starts = 0
    items = []
    for _, end, _ in frame.conditions:
        items.append(("antecedent", starts, end, digest(frame.stem[starts:end])))
        starts = end
    items.append(("governed", starts, len(frame.stem), digest(frame.stem[starts:])))
    for a, b, _ in frame.limits:
        items.append(("qualification", a, b, digest(frame.stem[a:b])))
    return items


@dataclass(frozen=True)
class Rule:
    key: str
    ref: str
    day: str
    start: int
    end: int
    raw_hash: str
    frame: Frame

    def trace(self):
        return dict(
            id=self.key,
            ref=self.ref,
            day=self.day,
            span=[self.start, self.end],
            hash=self.raw_hash,
            frame=digest(asdict(self.frame)),
            roles=self.frame.roles,
            obligations=obligations(self.frame),
            conditions=self.frame.conditions,
            limits=self.frame.limits,
            effect=self.frame.effect,
            sign=self.frame.sign,
        )


def extract(key, doc):
    """Only the reasons are visible to this stage, including during blind probes."""
    rows = paragraphs(doc)
    for i, row in enumerate(rows):
        if row.kind != "principle" or re.search(
            "단서에따라|달리정한|단서에서|전단에서|후단에서", row.text
        ):
            continue
        if i + 1 < len(rows):
            nxt = rows[i + 1]
            if NEXT_LIMIT.search(doc["body"][nxt.start : nxt.end]) or re.search(
                "^(?:그렇지만|이에반하여|예외|그러나|다만|반면|특별한사정|한편.{0,36}제외)",
                nxt.text,
            ):
                continue
        frame = parse(row.text)
        if frame:
            yield Rule(
                key, doc["ref"], doc["day"], row.start, row.end, row.fingerprint, frame
            )


def certify(rule, doc):
    """Require an entire numbered summary item. Never crop a matching suffix."""
    if digest(
        doc["body"][rule.start : rule.end]
    ) != rule.raw_hash or rule not in extract(rule.key, doc):
        raise ValueError("changed reasons")
    matching = [(n, p) for n, p in sections(doc["summary"]) if parse(p) == rule.frame]
    if len(matching) != 1:
        return
    index, raw = matching[0]
    if sum(other.frame == rule.frame for other in extract(rule.key, doc)) != 1:
        return
    return dict(rule.trace(), document=digest(doc), item=index, summary=digest(raw))
