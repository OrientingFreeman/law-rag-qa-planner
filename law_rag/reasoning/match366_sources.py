"""363. Extract dated statutory units and corroborated principles from raw spans."""

from .align304_sections import restore, references_for
from .auto298_graph import references, legislation
from .auto298_text import paragraphs, CITE, DOCKET, NEXT_LIMIT
from .exam_precedent_sources import OPINION
from .match366_frame import surface, digest


def statute(book, key, parse):
    row = book.current["rows"].get(key)
    if not row or row.get("caution") or row.get("transition") or row.get("items"):
        return
    frame = parse(row["text"], authority=True)
    if not frame:
        return
    unit = book.law(key[4:], r".+")
    if unit and unit["hash"] == digest(row["text"]):
        yield frame, [unit]


def dependencies(book, doc, item, frame):
    # Identify the actual paragraph rather than projecting a change to an
    # unrelated provision or an earlier summary item onto this issue.
    cited = references_for(doc["articles"], item.number).rstrip(" /")
    refs = references(cited, 0)
    issue = surface(references_for(doc["issue"], item.number))
    if not refs or not issue:
        return
    if frame.kind == "service_clock":
        if (
            surface(cited) != "형사소송법제361조의2,제361조의3"
            or "항소이유서제출기간의기산일" not in issue
            or "최초송달익일" not in issue
            or frame.effects[0].value != "first"
        ):
            return
        # The first paragraphs govern notification and filing respectively.
        refs = (("361-2", "1"), ("361-3", "1"))
    elif frame.kind == "temporal_split":
        if (
            surface(cited) != "형사소송법제312조제1항,제326조"
            or not issue.endswith("면소판결의대상")
            or "약식명령" not in issue
            or "면소" not in item.raw
            or "조서" in item.raw
        ):
            return
        # Article 312 concerns an independent evidence issue in this decision.
        refs = (("326", None),)
    return legislation(book, refs, doc["day"])


def holdings(index, key, parse):
    book = index.book
    doc = book.tl.docs.get(key)
    if (
        not doc
        or doc["day"] > book.day
        or doc["ref"] in book.tl.held
        or doc["ref"] in index.supplement.held
        or key in book.alerts
        or OPINION.search(doc["summary"] + doc["issue"])
    ):
        return
    items = restore(doc["summary"]).items
    signed = [(parse(item.raw, authority=True), item) for item in items]
    if not any(frame for frame, _ in signed):
        return
    ps = paragraphs(doc)
    for i, p in enumerate(ps):
        if p.kind != "principle" or (
            i + 1 < len(ps) and NEXT_LIMIT.search(ps[i + 1].text)
        ):
            continue
        raw = doc["body"][p.start : p.end]
        if digest(raw) != p.fingerprint:
            raise ValueError("changed principle")
        s = surface(raw)
        m = CITE.search(s)
        if m and DOCKET.search(m[0]):
            s = s[: m.start()]
        frame = parse(s, authority=True)
        if not frame:
            continue
        corroboration = [item for f, item in signed if f == frame]
        if len(corroboration) != 1:
            continue
        item = corroboration[0]
        laws = dependencies(book, doc, item, frame)
        if not laws or any(
            book.current["rows"][u["id"]].get("transition") for u in laws
        ):
            continue
        unit = dict(
            id=key,
            day=doc["day"],
            ref=doc["ref"],
            document=digest(doc),
            hash=p.fingerprint,
            span=[p.start, p.end],
            summary=item.stamp,
            frame=frame.stamp,
        )
        yield frame, [unit, *laws]
