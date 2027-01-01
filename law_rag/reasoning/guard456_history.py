"""453. Preserve the raw text and offsets when a heading has amendment dates."""

from datetime import date
import re
from .link402_cite import verify, select, MARK
from .link402_quote import constitution
from .ratio396_laws import operative
from .match366_frame import surface, digest
from .align304_sections import restore


def heading(raw, day):
    m = re.fullmatch(r"([^<>]+\.)(?:\s*<개정\s*([0-9.,ㆍ\s]+)>)?", raw.strip())
    if not m:
        return
    if m[2]:
        try:
            dates = [
                date(*map(int, re.split(r"[.ㆍ]", a.strip()))) for a in m[2].split(",")
            ]
        except (ValueError, TypeError):
            return
        if dates != sorted(set(dates)) or dates[-1] > date.fromisoformat(day):
            return
    return m[1]


def item(idx, key, number, since):
    chain = [v for v in idx.laws.get("cpa", ()) if v.day <= idx.book.day]
    start = max((v.day for v in chain if v.day <= since), default=None)
    if not start or since > idx.book.day:
        return
    history = []
    for v in sorted(chain, key=lambda v: (v.day, v.source)):
        if v.day < start:
            continue
        row = v.rows.get(key)
        if (
            v.partial
            or v.law != "cpa"
            or not row
            or not row.get("items")
            or row.get("transition")
            or row.get("caution")
        ):
            return
        raw = row["text"]
        marker = MARK.search(raw)
        title = marker and heading(raw[: marker.start()], v.day)
        if not title:
            return
        # Keep the length unchanged for source offsets.
        match = select(title.ljust(marker.start()) + raw[marker.start() :], number)
        if not match:
            return
        head, body, a, b = match
        core = (operative(head), operative(body))
        if not all(core):
            return
        history.append((v.day, v.source, digest(raw), digest(core), a, b))
    if len({h[3] for h in history}) != 1:
        return
    day, source, checksum, scope, a, b = history[-1]
    current = idx.book.current["rows"].get("cpa." + key)
    if not current or digest(current["text"]) != checksum:
        return
    return dict(
        id="cpa." + key + ":" + number,
        day=day,
        source=source,
        hash=checksum,
        scope=scope,
        span=[a, b],
        history=digest(history),
        since=since,
    )


def validate_refs(idx, raw, since):
    status, units = verify(idx, raw, since, constitution)
    if status != "item_or_history" or surface(raw) != "형사소송법제302조,제383조제1호":
        return status, units
    _, base = verify(idx, "형사소송법제302조", since, constitution)
    found = item(idx, "383.0", "1", since)
    if not base or not found:
        return status, units
    return "verified", (*base, found)


def timeline_fields(d, h):
    # A document-level list covers two evidence issues and one disposition.
    # Permit only that ordered layout, retaining the global list in the trace.
    layouts = {k: restore(d[k]).items for k in ("issue", "summary", "articles")}
    if h.number != 3 or h.lane not in ("issue", "summary"):
        return
    if any([p.number for p in layouts[k]] != [1, 2, 3] for k in ("issue", "summary")):
        return
    if [p.number for p in layouts["articles"]] != [0] or surface(
        d["articles"]
    ) != "형사소송법제312조제1항,제326조":
        return
    a, b, c = (surface(p.raw) for p in layouts["issue"])
    if (
        "피의자신문조서" not in a
        or "성립의진정" not in b
        or c != "포괄일죄의관계에있는범행일부에관하여약식명령이확정된경우면소판결의대상"
    ):
        return
    notes = [surface(p.raw) for p in layouts["summary"]]
    if any("조서" not in s or "면소" in s for s in notes[:2]) or "조서" in notes[2]:
        return
    if digest(layouts[h.lane][-1].raw) != h.stamp:
        raise ValueError("changed section")
    return {k: v[-1] for k, v in layouts.items()}
