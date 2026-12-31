"""Counterfactual citation audit on all previously blocked reference candidates."""

from collections import Counter
from law_rag.reasoning.cite310_bind import bind, local
from law_rag.reasoning.align304_match import view, witness
from law_rag.reasoning.exam_live import digest


def audit_links(index):
    totals = Counter()
    stamps = []
    for review, state in index.reviews:
        if review.old != "references":
            continue
        r = review.r
        doc = index.book.tl.docs[r.key]
        v = view(doc)
        _, ev = witness(review.p, v)
        blank = dict(doc, articles="", issue="", summary="")
        before = local(blank, v, r)
        if before.refs != review.link.body:
            raise ValueError("metadata affected local citations")
        totals["tested"] += 1
        if before.refs:
            totals["with_body_reference"] += 1
        if review.link.state != "linked":
            continue
        if before.refs:
            totals["matched_body_reference"] += 1
            for b in before.refs:
                m = b.mention
                if digest(doc["body"][m.start : m.end]) != m.raw_hash:
                    raise ValueError("bad offset")
                for start, end, h in b.anchors:
                    if digest(doc["body"][start:end]) != h:
                        raise ValueError("changed antecedent")
            # Preserve the original body, replace its catalogue with an unrelated article.
            wrong = bind(dict(doc, articles="형사소송법 제99999조"), v, r, ev)
            totals[
                "wrong_accepted" if wrong.state == "linked" else "wrong_rejected"
            ] += 1
        erased = bind(blank, v, r, ev)
        totals[
            "erased_accepted" if erased.state == "linked" else "erased_rejected"
        ] += 1
        stamps.append((digest(r.trace()), digest(review.link.trace()), state))
    return dict(counts=totals, stamp=digest(sorted(stamps)))
