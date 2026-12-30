"""Source-bound rebuttal and adversarial examples. A hypothetical never casts a vote."""

import re
from .exam_scope import branches, shape, comparison, apply_branches
from .exam_live import digest
from .exam_modality import standard, OPPOSE
from .exam_guard_proof import merge
from .exam_doctrine import DANGER, FACT, BACK
from .rebuttal_search import UNIVERSAL, conditional_parts
from .rebuttal_alignment import compare, differences


def challenge(text):
    """Ask for a defeating guard without assuming that such a guard exists."""
    s = standard(text)
    if len(UNIVERSAL.findall(s)) != 1:
        return
    base = UNIVERSAL.sub("", s)
    if any(x.search(base) for x in (DANGER, FACT, BACK)) or re.search(
        "않을수|아니할수|다만|[?!]|경우에만|때에만|한하여", base
    ):
        return
    target = shape(base)
    if target and target.effect in ("허용", "금지", "의무", "의무없음"):
        return dict(
            kind="hypothesis",
            claim=digest(text),
            root=target.root,
            effect=target.effect,
            seek=OPPOSE[target.effect],
        )


def witness(text, u):
    """Cite a real exception clause, not a conjectured fact pattern or a case outcome."""
    proposal = challenge(text)
    if not proposal or not u.eligible:
        return
    if any(p.search(standard(u.text)) for p in (DANGER, FACT, BACK)):
        return
    # Preserve source offsets even when a shorter proviso marker is normalized.
    rules = branches(re.sub(r"(?<=[.])\s*단[,，]\s*", " 다만, ", u.text))
    target = shape(UNIVERSAL.sub("", standard(text)))
    if len(rules) == 2:
        guard = rules[1].guard
        if (
            comparison(rules[0].effect, target) is not True
            or apply_branches(rules, {guard: True}, target) is not False
        ):
            return
        found = re.search(r"[.]\s*(?:다만[,，]?|단[,，])\s*(.+)$", u.text, re.S)
        if not found or guard not in standard(found[1]):
            return
        start, end = found.span(1)
    elif not rules:
        # A full contrary conditional with an identical governing action.
        single = conditional_parts(u.text)
        if not single or comparison(shape(single[1]), target) is not False:
            return
        guard = single[0]
        start, end = 0, len(u.text)
    else:
        # A nested exception may undo the first. Never assume its guard false.
        return
    if (
        not guard
        or re.search(r"전항|전조|각호|그경우|및|또는|아니면|불가능|[?!.]", guard)
        or re.search(r"전\d*항|전조|제\d+항|각호|준용|다음각|그경우|이경우", standard(u.text))
    ):
        return
    return dict(
        kind="statutory_exception" if u.kind == "statute" else "holding_exception",
        claim=digest(text),
        guard=guard,
        source=u.trace(),
        span=[start, end],
        quote=digest(u.text[start:end]),
    )


def verify_witness(claim, u, record):
    expected = witness(claim, u)
    return expected is not None and expected == record


def path(u, method, value, example=None):
    if not u.eligible or type(value) is not bool:
        raise ValueError("no admissible proof")
    result = dict(
        method=method, truth=value, ids=[u.key], hashes=[digest(u.text)], trace=[u.trace()]
    )
    if example:
        result["witness"] = example
    return result


def examine(index, text, blocked=False, *, claim_id=None):
    channels = index.search(text)
    matches = []
    candidates = []
    proposal = challenge(text)
    for key in dict.fromkeys(k for channel in channels.values() for k in channel):
        u = index.units[key]
        changes = differences(u.text, text)
        candidates.append(dict(id=key, eligible=u.eligible, differences=changes))
        if blocked or not u.eligible:
            continue
        if proposal:
            example = witness(text, u)
            if example and verify_witness(text, u, example):
                matches.append(path(u, "universal_exception", False, example))
        elif result := compare(u.text, text):
            matches.append(path(u, *result))
    return dict(
        claim_id=claim_id,
        text_hash=digest(text),
        channels=channels,
        candidates=candidates,
        proposal=proposal,
        blocked=blocked,
        proofs=matches,
    )


def resolve(label, claim, analysis, base=None):
    """Respect any existing review, and defer on conflicts even with a majority."""
    c = (
        base
        if base is not None
        else dict(label=label, claim=claim, state="UNKNOWN", review=False, proofs=[])
    )
    if analysis["claim_id"] not in (None, claim):
        raise ValueError("detached analysis")
    if c["claim"] != claim or c["label"] != label:
        raise ValueError("misaligned baseline")
    if analysis["blocked"] or c.get("review") or c["state"] == "CONFLICT":
        return c
    paths = analysis["proofs"]
    return merge(c, paths)


def stress(index):
    """Unlabelled transformations. Count retrieval, located witnesses and leakage separately."""
    from collections import Counter
    from .exam_modality import OUTPUT, predicate

    counts = Counter()
    trace = []
    for u in index.units.values():
        if not u.eligible or not (pair := conditional_parts(u.text)):
            continue
        effect = predicate(pair[1])
        # Build an absolute claim incompatible with this conditional. Measure
        # whether the pipeline finds the source again without supplying its ID.
        claim = "항상 " + effect.body + OUTPUT[OPPOSE[effect.mode]]
        report = examine(index, claim)
        paths = report["proofs"]
        w = [p["witness"] for p in paths if p["ids"] == [u.key] and "witness" in p]
        counts["queries"] += 1
        for name, items in report["channels"].items():
            counts[name] += u.key in items
        counts["located"] += any(verify_witness(claim, u, v) for v in w)
        counts["without_quantifier"] += bool(witness(claim.removeprefix("항상 "), u))
        counts["same_effect"] += bool(witness("항상 " + pair[1], u))
        trace.append(digest([claim, u.trace(), report]))
    return dict(counts=counts, trace=digest(trace))
