"""Stress the proof comparators with identical candidate evidence, without scoring keys."""

from collections import Counter
from law_rag.reasoning.exam_decisions import layout_for, category, shared_case, binary_subject
from law_rag.reasoning.exam_application import common, validate_edges
from law_rag.reasoning.exam_generalization import remove_heading
from law_rag.reasoning.exam_roles import bound_facts
from law_rag.reasoning.exam_clock import stamps
from law_rag.reasoning.exam_independent import update, truth
from law_rag.reasoning.exam_mutations import probe


def exercise(app, system, row, screened, prior, current, extension=None):
    layout = layout_for(row)
    passage = common(row[0])
    shared = shared_case(row[0])
    stem = row[0].partition("?")[0]
    if shared:
        stem = shared + " " + stem
    topic = category(row[0])
    facts = bound_facts(passage)
    events = stamps(passage)
    groups = {"prior": Counter(), "added": Counter()}
    for text, opt, prev, c in zip(
        layout.claims, screened["options"], prior["checks"], current["checks"], strict=True
    ):
        target = truth(c)
        if target is None:
            continue
        hits = c["retrieval"]["hits"]

        def evaluate(t):
            body = binary_subject(row[0], t) if topic else t
            check = app.base.chains.check(stem, body, opt, screened["hits"])
            if check["state"] == "CONFLICT":
                return None
            if not shared:
                check["proofs"].extend(app.base.scope.search(body))
            update(check)
            if not topic and check["state"] != "CONFLICT":
                check["proofs"].extend(app.derive(passage, facts, events, t, True))
            validate_edges(check, app.asof)
            if check["state"] == "CONFLICT":
                return None
            extra, _ = system.derive(remove_heading(t, layout), topic, bool(passage), fixed=hits)
            check["proofs"].extend(extra)
            if extension and not topic and update(check)["state"] != "CONFLICT":
                check["proofs"].extend(
                    extension(remove_heading(t, layout), [h["id"] for h in hits])
                )
            return truth(update(check))

        if evaluate(text) != target:
            raise ValueError("different unmodified proof")
        group = "prior" if truth(prev) is not None else "added"
        groups[group].update(probe(text, target, evaluate))
    return groups
