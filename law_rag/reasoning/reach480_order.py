"""476. Bind full reason spans, the selected issue, and every linked article."""

from .match366_frame import digest, surface
from .ratio396_read import contested
from .ratio396_spans import numbered
from .auto298_text import paragraphs, NEXT_LIMIT
from .link402_cite import verify
from .link402_quote import constitution
from .split468_sources import BLOCK, NO


def holding(idx, h, x, pin, number, lines, issue, summary=""):
    if h.lane not in ("issue", "summary") or h.number != number:
        return
    d = idx.book.tl.docs.get(h.key)
    if not d or contested(d, idx, h.key) or digest(d) != pin:
        return
    fields = numbered(d, h)
    if not fields or issue not in surface(fields["issue"].raw):
        return
    if summary and (
        not fields["summary"] or summary not in surface(fields["summary"].raw)
    ):
        return
    _, refs = verify(idx, fields["articles"].raw, d["day"], constitution)
    if not refs:
        return
    spans = []
    parts = paragraphs(d)
    for i, patterns in lines.items():
        if i >= len(parts):
            return
        p = parts[i]
        raw = d["body"][p.start : p.end]
        if digest(raw) != p.fingerprint or any(t not in surface(raw) for t in patterns):
            return
        if (
            i + 1 < len(parts)
            and i + 1 not in lines
            and NEXT_LIMIT.search(surface(parts[i + 1].text))
        ):
            return
        spans.append(dict(span=[p.start, p.end], hash=p.fingerprint))
    if not spans:
        return
    u = dict(
        id=h.key,
        ref=d["ref"],
        day=d["day"],
        document=pin,
        issue=number,
        sections={k: p.stamp for k, p in fields.items() if p},
        action=x.action,
        basis=x.basis,
        reasons=spans,
        **spans[0],
    )
    return (u, *refs)


EARLY = "30566c1b19d14154c6fc84380d16bd0cb1325882978046811cc091ac24f1ba23"
LATE = "40840022d78e1aa9a42484b575421ef76d11c8c6795cb5c3484bd12d17b40402"


def order(idx, hits, x):
    # Do not transfer a result from the actual accused to the conditional rule.
    # The single unit after issuance assumes the conduct remains one course.
    if x.action not in ("boundary", "before", "after"):
        return NO
    if x.action != "boundary" and x.basis != ("발령시",):
        return "different_boundary", None, ()
    need = {"2013도4737", "81도1437"}
    got = {}
    for h in hits:
        d = idx.book.tl.docs.get(h.key)
        if not d or d["ref"] not in need:
            continue
        if d["ref"] == "2013도4737":
            refs = holding(
                idx,
                h,
                x,
                EARLY,
                0,
                {
                    5: (
                        "포괄일죄의관계에있는범행의일부에대하여약식명령이확정된경우",
                        "발령시를기준으로하여그이전에이루어진범행에대하여는면소의판결을선고하여야한다",
                    )
                },
                "약식명령이확정된경우면소판결의대상",
            )
        else:
            refs = holding(
                idx,
                h,
                x,
                LATE,
                0,
                {
                    4: (
                        "포괄1죄의경우",
                        "약식명령의발령시를기준하여그이후의범행에대하여서만일개의범죄로다스릴수있을뿐",
                        "면소판결을하고",
                        "기판력이미치는범위를오해",
                    )
                },
                "확정된약식명령의확정력이미치는시적한계",
                "약식명령의발령시를기준으로",
            )
        if not refs:
            return BLOCK
        got[d["ref"]] = refs
    if got.keys() != need:
        return "missing_parallel_holding", None, ()
    value = {"boundary": "발령시", "before": "면소", "after": "single"}[x.action]
    return (
        "order_" + x.action,
        x.value == value,
        tuple(u for k in sorted(got) for u in got[k]),
    )
