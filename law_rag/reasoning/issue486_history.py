"""482. Verify the full art. 48 history while projecting only the proof question."""

from .match366_frame import surface, digest
from .ratio396_laws import operative
from .link402_cite import verify
from .link402_quote import constitution
from .proof462_history import projection
from .proof462_authority import SOURCES
from .ratio396_read import contested
from .align304_sections import restore
from .auto298_text import paragraphs
from .split468_sources import BLOCK

ITEMS = "형법제48조제1항제1호,제48조제1항제2호,제48조제1항제3호,제48조제2항"


def disposal(idx, since):
    end = idx.book.day
    editions = [v for v in idx.laws.get("criminal", ()) if v.day <= end]
    start = max((v.day for v in editions if v.day <= since), default=None)
    if not start or since > end:
        return
    records = []
    for v in sorted(editions, key=lambda v: (v.day, v.source)):
        if v.day < start:
            continue
        if (
            v.partial
            or v.law != "criminal"
            or {k for k in v.rows if k.startswith("48.")} != {"48.1", "48.2", "48.3"}
        ):
            return
        row = v.rows["48.3"]
        media = "" if v.day < "1996-07-01" else ",전자기록등특수매체기록"
        if (
            any(row.get(k) for k in ("items", "caution", "transition"))
            or operative(row["text"])
            != "문서,도화"
            + media
            + "또는유가증권의일부가몰수에해당하는때에는그부분을폐기한다."
        ):
            return
        records.append((v.day, v.source, digest(row["text"])))
    day, source, checksum = records[-1]
    return dict(
        id="criminal.48.3",
        day=day,
        hash=checksum,
        source=source,
        history=digest(records),
        since=since,
        scope="disposal_context_only",
    )


def forfeiture(idx, hits, x):
    ref, n, i, cues, pin = SOURCES["forfeiture"]
    for h in hits:
        d = idx.book.tl.docs.get(h.key)
        if (
            not d
            or d["ref"] != ref
            or h.number != n
            or h.lane not in ("issue", "summary")
        ):
            continue
        if contested(d, idx, h.key) or digest(d) != pin:
            return BLOCK
        # The last issues have shared labels. Only the standalone 나. is used.
        citations = surface(d["articles"]).split("/")
        if citations[1] != "나.형법제48조,형사소송법제307조":
            return BLOCK
        fields = {
            k: next(p for p in restore(d[k]).items if p.number == n)
            for k in ("issue", "summary")
        }
        if digest(fields[h.lane].raw) != h.stamp:
            raise ValueError("changed confiscation hit")
        p = paragraphs(d)[i]
        raw = d["body"][p.start : p.end]
        if digest(raw) != p.fingerprint or not all(
            t in surface(raw) and t in surface(fields["summary"].raw) for t in cues
        ):
            return BLOCK
        _, items = verify(idx, ITEMS, d["day"], constitution)
        context = disposal(idx, d["day"])
        evidence = projection(idx, "307.0", d["day"])
        if not all((items, context, evidence)):
            return BLOCK
        u = dict(
            id=h.key,
            ref=ref,
            day=d["day"],
            document=pin,
            span=[p.start, p.end],
            hash=p.fingerprint,
            issue=n,
            articles=digest(citations[1]),
            action=x.action,
            scope="method_only",
            sections={k: p.stamp for k, p in fields.items()},
        )
        return "non_element", x.value == "자유로운", (u, *items, context, evidence)
    return "missing_holding", None, ()
