"""307. Locate treatment of an article independently of reference-list numbering."""

from dataclasses import dataclass, asdict
import re
from .cite310_resolve import resolve, Reading
from .align304_sections import restore
from .exam_live import digest

UNSAFE = re.compile(
    r"주장에|주장하|항변|피고인의주장|상고이유|기록에|원심판단|의견에따르면"
)
CONNECT = re.compile(r"^(?:위법리|위규정|이러한법리|그규정|위조항|그취지|위와같은법리)")


@dataclass(frozen=True)
class Link:
    state: str
    body: tuple = ()
    units: tuple = ()
    items: tuple = ()
    source: str = ""

    def trace(self):
        return dict(
            source=self.source,
            body=[asdict(r) for r in self.body],
            sections=self.items,
            requested=[asdict(u) for u in self.units],
        )


def local(doc, v, r):
    raw = doc["body"][r.start : r.end]
    if digest(raw) != r.raw_hash:
        raise ValueError("moved citation")
    if UNSAFE.search("".join(raw.split())):
        return Reading(stop="narrative")
    i = next(i for i, row in enumerate(v.reasons) if row.start == r.start)
    previous = ()
    if i:
        prior = v.reasons[i - 1]
        gap = doc["body"][prior.end : r.start]
        if prior.kind == "principle" and not re.search(r"\n|[가-힣0-9]", gap):
            previous = resolve(doc["body"][prior.start : prior.end], prior.start).refs
    reading = resolve(raw, r.start, previous)
    if not reading.stop and not reading.refs and CONNECT.search(v.reasons[i].text):
        if len({x.unit for x in previous}) == 1:
            return Reading(previous)
        return Reading(stop="ambiguous_context")
    return reading


def covers(parent, child):
    return (
        parent.law == child.law
        and parent.article == child.article
        and all(
            not getattr(parent, k) or getattr(parent, k) == getattr(child, k)
            for k in ("para", "item", "letter", "part")
        )
    )


def catalogue(text):
    for item in restore(text).items:
        read = resolve(item.raw, item.start)
        if read.stop or not read.refs:
            continue
        rest = item.raw
        for r in reversed(read.refs):
            rest = (
                rest[: r.mention.start - item.start]
                + rest[r.mention.end - item.start :]
            )
        if re.sub(r"[\s/·ㆍ,「」]|및|과|와", "", rest):
            continue
        yield item, tuple(sorted(set(b.unit for b in read.refs)))


def bind(doc, v, r, ev):
    result = local(doc, v, r)
    if result.stop:
        return Link(result.stop)
    body = result.refs
    refs = tuple(sorted(set(x.unit for x in body)))
    options = {}
    for item, units in catalogue(doc["articles"]):
        if ev and item.number and item.number != ev["item"]:
            continue
        if refs:
            if not all(any(covers(u, x) for u in units) for x in refs):
                continue
            # Extra provisions for the matched section remain obligations.
            group = tuple(
                sorted(
                    set(refs)
                    | {u for u in units if not any(covers(u, x) for x in refs)}
                )
            )
        elif ev and len(units) == 1:
            group = units
        else:
            continue
        options.setdefault(group, []).append(item.stamp)
    if len(options) != 1:
        why = "ambiguous_section" if options else "unmatched" if refs else "no_anchor"
        return Link(why, body)
    group, items = next(iter(options.items()))
    mode = (
        "summary"
        if not refs
        else (
            "context"
            if any(x.mention.start < r.start or x.anchors for x in body)
            else "direct"
        )
    )
    return Link("linked", body, group, tuple(items), mode)
