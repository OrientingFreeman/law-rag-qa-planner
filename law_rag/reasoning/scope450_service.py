"""448. Restrict the civil crosswalk to service on a custodial institution."""

import re
from .effect438_forms import Effect, formula, surface
from .scope450_reasons import section, passage
from .ratio396_laws import operative
from .match366_frame import digest
from .route372_scope import statute

SERVICE = re.compile(
    r"(교도소|구치소)에구속된(?:자|사람)에대한(?:소송)?서류의송달은(교도소|구치소)장에게송달하여구속된(?:자|사람)에게(전달되어야|전달되지않아도)효력이(?:발생한다|생긴다)"
)
OLD = "교도소또는구치소에구속된자에대한송달은그소장에게송달하면구속된자에게전달된여부와관계없이"
NEW = "교도소·구치소또는국가경찰관서의유치장에체포·구속또는유치된사람에게할송달은교도소·구치소또는국가경찰관서의장에게하도록되어있"
SCOPE = "서류의송달에관하여법률에다른규정이없는때에는민사소송법을준용한다"
# Supreme Court 2009마529, references, and Civil Procedure Act 182
# (Act 7849). Do not carry this equivalence into other civil procedures.
CROSSWALK = ("precSeq=140186", "civil.169", "civil.182", "act=7849", "lsiSeq=153966")


def read(raw):
    m = SERVICE.fullmatch(surface(raw))
    if m and m[1] == m[2]:
        return formula(
            "service",
            Effect(m[1], "institution_head", True, NEW),
            Effect(m[1], "onward_required", m[3] == "전달되어야", OLD),
        )


def referral(idx, since):
    pair = statute(idx, "cpa.65.0")
    if not pair or not "2009-10-08" <= idx.book.day < "2021-01-01":
        return
    chain = [v for v in idx.laws.get("cpa", ()) if v.day <= idx.book.day]
    start = max((v.day for v in chain if v.day <= since), default=None)
    if not start:
        return
    history = []
    for v in sorted(chain, key=lambda v: (v.day, v.source)):
        if v.day < start:
            continue
        r = v.rows.get("65.0")
        if (
            v.law != "cpa"
            or v.partial
            or not r
            or any(r.get(k) for k in ("caution", "items", "transition"))
        ):
            return
        value = operative(r["text"])
        if value not in (
            SCOPE + ".",
            SCOPE.replace("민사소송법", "「민사소송법」") + ".",
        ):
            return
        history.append((v.day, v.source, digest(r["text"])))
    if any(h != pair[1]["hash"] for d, _, h in history if d == history[-1][0]):
        return
    return dict(
        pair[1],
        referral=digest(history),
        crosswalk=CROSSWALK,
        limit="custodial_head_only",
    )


def check(idx, h, x):
    data = section(idx, h)
    if not data:
        return "unavailable", None, ()
    d, fields = data
    issue, note, refs = (
        surface(fields[k].raw).removesuffix("/")
        for k in ("issue", "summary", "articles")
    )
    if issue == "재소자에대한송달방법":
        if (
            note != OLD + "그효력이생긴다"
            or refs != "형사소송법제65조,민사소송법제169조"
            or d["day"] >= "2002-07-01"
        ):
            return "restriction", None, ()

        def match(s):
            return (
                s.count(OLD + "효력이생기는것이고(") == 1
                and "소장이아닌교도한사람에게송달" in s
                and "적법한송달이라고할수는없겠으나" in s
            )

        method = "onward"
    elif (
        issue
        == "재감자에대한재심기각결정의송달을교도소등의장에게하지않은경우그송달의효력(무효)"
    ):
        if (
            not note.startswith(NEW + "다.따라서")
            or refs != "형사소송법제65조,민사소송법제182조"
            or d["day"] < "2006-07-01"
        ):
            return "restriction", None, ()

        def match(s):
            return s.startswith(
                NEW
                + "는바(형사소송법제65조,민사소송법제182조),"
                + note[len(NEW + "다.") :]
                + "(대법원"
            ) and s.endswith("결정참조)")

        method = "recipient"
    else:
        return "other", None, ()
    u = passage(h, d, fields, x.action, match)
    law = referral(idx, d["day"])
    if not u or not law:
        return "restriction", None, ()
    return (
        method,
        x.positive == (x.action == "institution_head"),
        (dict(u, scope=x.guard, citation=refs), law),
    )


def paired(checks, x):
    # Both historical effect and current addressee must be verified.
    if any(s == "restriction" for s, _, _ in checks):
        return checks
    if not {"onward", "recipient"} <= {s for s, _, refs in checks if refs}:
        return [
            ("missing_crosswalk", None, ()) if refs else (s, v, refs)
            for s, v, refs in checks
        ]
    return checks
