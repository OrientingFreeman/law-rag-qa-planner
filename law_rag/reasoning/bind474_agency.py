"""471. A report is a counterexample to blanket permission, not a universal ban."""

from .bind474_burden import provisions
from .ratio396_laws import operative
from .ratio396_read import contested
from .link402_cite import verify
from .link402_quote import constitution
from .align304_sections import restore
from .match366_frame import digest, surface
from .scope450_reasons import passage
from .split468_sources import NO, BLOCK

REPORT = "30b1d69e3538bfc4f7d12852489f0259a89fad70d6427e3714a8f3eb886c79a1"
GRANT = {"cpa.236.0": "고소또는그취소는대리인으로하여금하게할수있다"}
SHARED = "가.나.다.형법제156조/가.나.제152조제1항/나.형사소송법제234조제1항"


def context(idx, since):
    # Joint labels 가·나·다 and 가·나. Keep the two penal provisions only as
    # historical context. Neither a sentence nor a finding of guilt transfers.
    editions = idx.laws.get("criminal", ())
    start = max((v.day for v in editions if v.day <= since), default=None)
    if not start:
        return ()
    records = []
    for v in sorted(editions, key=lambda v: (v.day, v.source)):
        if not start <= v.day <= idx.book.day:
            continue
        old = v.day < "1996-07-01"
        expected = {
            "156.0": "타인으로하여금형사처분또는징계처분을받게할목적으로공무소또는공무원에대하여허위의사실을신고한자는10년이하의징역"
            + ("에처한다." if old else "또는1천500만원이하의벌금에처한다."),
            "152.1": "법률에의하여선서한증인이허위의"
            + ("공술" if old else "진술")
            + "을한때에는5년이하의징역또는"
            + ("2만5천환" if old else "1천만원")
            + "이하의벌금에처한다.",
        }
        for key, text in expected.items():
            r = v.rows.get(key)
            if (
                v.law != "criminal"
                or v.partial
                or not r
                or any(r.get(k) for k in ("transition", "items", "caution"))
                or operative(r["text"]) != text
            ):
                return ()
            records.append((v.day, v.source, key, digest(r["text"])))
    return (
        dict(
            id="criminal.report_context",
            day=start,
            hash=digest(records),
            scope="context_only",
        ),
    )


def grant(idx, x):
    refs = provisions(idx, GRANT)
    if not refs or x.subject not in ("고소", "고소취소"):
        return BLOCK
    return "explicit_grant", x.value == "yes", refs


def check(idx, h, x):
    if (
        x.subject not in ("고발", "unqualified")
        or h.lane not in ("issue", "summary")
        or h.number != 2
    ):
        return NO
    d = idx.book.tl.docs.get(h.key)
    if not d or d["ref"] != "88도1533":
        return NO
    if (
        contested(d, idx, h.key)
        or digest(d) != REPORT
        or surface(d["articles"]) != SHARED
    ):
        return BLOCK
    fields = {k: restore(d[k]).items[1] for k in ("issue", "summary")}
    if digest(fields[h.lane].raw) != h.stamp:
        raise ValueError("changed report hit")
    if "고발의대리는허용되지않고" not in surface(fields["summary"].raw):
        return BLOCK
    u = passage(
        h,
        d,
        fields,
        x.action,
        lambda s: "고발의대리는허용되지아니하고고발의의사를결정하고고발행위를주재한자가고발인"
        in s,
    )
    history = context(idx, d["day"])
    _, refs = verify(idx, "형사소송법제234조제1항", d["day"], constitution)
    laws = provisions(
        idx, {**GRANT, "cpa.234.1": "누구든지범죄가있다고사료하는때에는고발할수있다"}
    )
    if not all((history, u, refs, laws)):
        return BLOCK
    blanket = x.subject == "unqualified"
    if blanket and (x.value != "yes" or x.basis != ("no_express_grant",)):
        return NO
    return (
        "counterexample" if blanket else "report",
        x.value == "no",
        (dict(u, limit="고발", articles=digest(d["articles"])), *history, *refs, *laws),
    )
