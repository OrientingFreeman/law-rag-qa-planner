"""Evaluate exception guards in order and require evidence for the default as well."""

import re
from .exam_scope import branches, shape, comparison
from .exam_fact_bindings import conditions
from .exam_independent import proof
from .exam_auto import normal


def exception_proof(u, facts, claim):
    # Normalise a proviso only at a sentence boundary.
    text = re.sub(r"(?<=\.)\s*단\s*[,，]\s*", " 다만, ", u.text)
    rules = branches(text)
    if not rules or re.search("제[0-9]+조|각호|전항|준용", normal(text)):
        return None
    active = 0
    witnesses = []
    for i, rule in enumerate(rules[1:], 1):
        req = conditions(rule.guard)
        if not req:
            return None
        values = [facts.test(x) for x in req]
        if any(x is None for x in values):
            return None
        witnesses.extend(h for x in req for h in facts.supports(x))
        if not all(values):
            break
        active = i
    value = comparison(rules[active].effect, shape(claim))
    if value is None:
        return None
    return dict(proof("explicit_exception", value, [u]), branch=active, facts=witnesses)


def mandatory_counsel(units, facts, claim):
    # A list is a disjunction of conditions. It is not a list of standalone effects.
    u = units.get("cpa.33.1")
    if not u or not u.items:
        return None
    head, *parts = re.split(r"(\d+)\.", normal(u.text))
    if (
        head
        != "다음각호의어느하나에해당하는경우에변호인이없는때에는법원은직권으로변호인을선정해야한다."
        or parts[::2] != [str(i + 1) for i in range(len(parts) // 2)]
        or not parts
    ):
        return None
    if facts.test("변호인이없다") is not True:
        return None
    for n, entry in zip(parts[::2], parts[1::2], strict=True):
        if not re.fullmatch(r"피고인이(?:미성년자|미성년|농아자|농아)인때", entry):
            continue
        condition = entry[:-2] + "이다"
        if facts.test(condition) is not True:
            continue
        value = comparison(shape("법원은직권으로변호인을선정해야한다"), shape(claim))
        if value is not None:
            return dict(
                proof("counsel_condition", value, [u]),
                item=int(n),
                facts=facts.supports(condition) + facts.supports("변호인이없다"),
            )
