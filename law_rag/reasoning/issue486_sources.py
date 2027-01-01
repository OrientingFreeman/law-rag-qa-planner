"""484. Confine split opinions to a reviewed majority passage and its issue."""

from .issue486_evidence import evidence
from .issue486_parse import MAJORITY, LATE
from .bind474_burden import provisions
from .split468_sources import BLOCK, NO
from .reach480_order import holding
from .ratio396_spans import numbered
from .link402_cite import verify
from .link402_quote import constitution
from .match366_frame import surface, digest

RULE = {
    "rules.118.2": "공소장에는제1항에규정한서류외에사건에관하여법원에예단이생기게할수있는서류기타물건을첨부하거나그내용을인용하여서는아니된다"
}
PIN = "3b4b536ffa7627d3476999ec199aaf56945b581cb60306f6b7beeaaa7a3f9fa5"
APPLIED = "a430eadb967a99772c36118c07b8d8b151963b38e57b3bf3c6dfd0cc35b3887a"
TEST = "형사소송법제254조제3항제1호,제327조제2호,형사소송규칙제118조제2항"
CUES = {
    "identification": (
        "소년부송치처분등범죄전력",
        "피고인의특정에관한사항",
        "법률의규정에위반된것이라고할수없고",
        "90도1813",
    ),
    "motive": (
        "동기나경위등을명확히나타내기위하여",
        "공소장일본주의에위배되어위법하다고할수없",
        "직접적인동기가아닌경우에도동기의기재는공소장의효력에영향을미치지아니한다고",
        "2007도748",
    ),
    "objection": (),
}


def majority(idx, h, x):
    b = idx.book
    d = b.tl.docs.get(h.key)
    if (
        not d
        or h.number != 1
        or h.lane not in ("issue", "summary")
        or d["ref"] != "2009도7436"
    ):
        return
    if (
        d["day"] > b.day
        or h.key in b.alerts
        or d["ref"] in b.tl.held
        or d["ref"] in idx.supplement.held
        or digest(d) != PIN
    ):
        return
    fields = numbered(d, h)
    if not fields or not fields["summary"]:
        return
    note, sep, _ = surface(fields["summary"].raw).partition("[대법관이홍훈의별개의견]")
    lines = d["body"].splitlines(keepends=True)
    if not (
        sep
        and note.startswith("[다수의견]")
        and "당해사건에서구체적으로판단하여야한다" in note
        and "심증형성이이루어진단계" in note
        and "별개의견" in lines[45]
        and "반대의견" in lines[59]
    ):
        return
    spans = []
    for i, cues in (
        (21, CUES[x.subject]),
        (
            22,
            (
                "예단을생기게하여",
                "장애가될수있는지여부",
                "심증형성이이루어진단계",
                "소송절차의효력을다툴수는없",
            ),
        ),
    ):
        raw = lines[i].rstrip()
        if not all(c in surface(raw) for c in cues):
            return
        start = sum(map(len, lines[:i]))
        spans.append(dict(span=[start, start + len(raw)], hash=digest(raw)))
    _, laws = verify(idx, fields["articles"].raw, d["day"], constitution)
    _, current = verify(idx, TEST, b.day, constitution)
    if not laws or not current:
        return
    u = dict(
        id=h.key,
        ref=d["ref"],
        day=d["day"],
        document=PIN,
        issue=1,
        sections={k: p.stamp for k, p in fields.items() if p},
        action=x.action,
        basis=x.basis,
        opinion="majority",
        reasons=spans,
        **spans[0],
    )
    return (u, *laws, *current)


def indictment(idx, x, hits):
    candidates = (
        hits if x.query == MAJORITY else idx.sections.rank(MAJORITY, frozenset())
    )
    refs = next((r for h in candidates if (r := majority(idx, h, x))), None)
    if not refs:
        return BLOCK
    if x.subject == "identification":
        # A counterexample defeats a categorical prohibition, never its converse.
        return ("specific_counterexample", False, refs) if x.value == "yes" else NO
    if x.subject == "motive":
        # Apply the prejudice test to indirectness alone. Validity of a charge
        # by itself would not establish the absence of a violation.
        return "indirectness_alone", x.value == "no", refs
    conditions = {
        7: (
            "실체를파악하는데지장이없다고판단",
            "법관의심증형성이이루어진단계",
            "이미진행된소송절차의효력을다툴수는없",
        ),
        8: ("아무런이의제기가없는상태", "증거조사가마쳐졌고", "다툴수없다고"),
        9: ("원심판단은정당하고",),
    }
    for h in hits:
        more = holding(idx, h, x, APPLIED, 2, conditions, LATE)
        if more:
            return "late_" + x.basis[1], x.value == "없다", (*refs, *more)
    return BLOCK


def support(idx, x, hits, generic):
    if x.action in ("standard", "bearer"):
        return evidence(idx, hits, x, generic)
    if x.subject == "rule":
        refs = provisions(idx, RULE)
        return [("attachment", x.value == "하여서는아니된다", refs) if refs else BLOCK]
    if generic:
        return [("review_disabled", None, ())]
    if x.subject in CUES:
        return [indictment(idx, x, hits)]
    return [NO]
