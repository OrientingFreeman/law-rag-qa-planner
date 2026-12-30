"""Development diagnostics only. Never impute an unproved proposition."""

from collections import Counter
from .exam_independent import truth, update
from .exam_live import digest
from .exam_modality import standard
from .exam_scope_pairs import predicate_pair
from .exam_issue_retry import decompose


def filtered(check, keep):
    # Removing a dissent or review flag cannot make a verdict admissible.
    if truth(check) is None or check.get("review"):
        return dict(check, proofs=[], state="UNKNOWN", counter=False)
    proofs = [p for p in check["proofs"] if keep(p)]
    if any(p["truth"] is not truth(check) for p in check["proofs"]):
        raise ValueError("inconsistent proof set")
    return update(dict(check, proofs=proofs))


def anchors(data, keys):
    ids = set()
    for key in keys:
        u = data["sources"][key]
        if not u["day"] or u["day"] > data["asof"]:
            raise ValueError("invalid authority date")
        if u["source"].startswith("p"):
            ids.update(("case:" + u["ref"], "doc:" + u["source"]))
        else:
            ids.add("article:" + ".".join(key.split(".")[:2]))
        ids.add("body:" + digest(standard(u["body"])))
    return ids


def signature(data, check, order, group):
    text = standard(data["claim"])
    if not text:
        raise ValueError("empty text")
    topics = decompose(data["claim"], data["context"])["issues"]
    keys = set(order[:5]) | {k for p in check["proofs"] for k in p["ids"]}
    return dict(
        group=group,
        topics=set(topics or ["unclassified"]),
        anchors=anchors(data, keys),
        grams={text[i : i + 5] for i in range(max(1, len(text) - 4))},
        methods={p["method"] for p in check["proofs"] if truth(check) is not None},
    )


def overlap(a, b):
    # Symmetric containment, also catches a copied shorter claim with new context.
    return (
        a["group"] == b["group"]
        or bool(a["topics"] & b["topics"])
        or bool(a["anchors"] & b["anchors"])
        or 5 * len(a["grams"] & b["grams"]) >= 4 * min(len(a["grams"]), len(b["grams"]))
    )


def support(rows):
    """Leave the topic out, then purge whole questions with linked evidence or paraphrases.

    This measures recurring *methods*. The code itself has seen development examples.
    """
    for test in rows:
        banned = {r["group"] for r in rows if overlap(test, r)}
        train = [r for r in rows if r["group"] not in banned]
        methods = Counter(m for r in train for m in r["methods"])
        yield dict(size=len(train), methods=sorted(methods), groups=len(banned))


# Explicit constructions, not labels inferred by the implementation being tested.
ENDINGS = (
    ("할 수 있다", "하는 것이 허용된다", "할 수 없다"),
    ("할 수 없다", "하는 것이 허용되지 않는다", "할 수 있다"),
    ("하여야 한다", "할 의무가 있다", "할 의무가 없다"),
    ("할 의무가 없다", "하지 않아도 된다", "해야 한다"),
)


def controls():
    for subject, other in (("검사는", "법원은"), ("법원은", "검사는")):
        for obj in ("기록을 검토", "서류를 송부", "증거를 조사"):
            for base, yes, no in ENDINGS:
                source = subject + " " + obj + base
                for name, query, value in (
                    ("paraphrase", subject + " " + obj + yes, True),
                    ("negation", subject + " " + obj + no, False),
                    ("actor", other + " " + obj + base, None),
                    ("missing_condition", subject + " 신청이 있으면 " + obj + base, None),
                ):
                    if name == "missing_condition":
                        yield name, query, source, value
                    else:
                        yield name, source, query, value


def contrast(rows):
    result = {}
    for name, source, text, value in rows:
        bucket = result.setdefault(name, Counter())
        guess = predicate_pair(source, text)
        bucket["total"] += 1
        bucket["correct"] += guess is value
        bucket["unsupported"] += guess is not None and guess is not value
        bucket["deferred"] += guess is None
    return result


def new_reading(data, order, cert):
    """Fresh case-only diagnostic. No stored decisions or case-specific projections."""
    from .exam_modality import predicate
    from .exam_guard_proof import conditional

    votes = set()
    eligible = modal = 0
    for k in dict.fromkeys(order):
        unit = data["sources"][k]
        if unit["ref"] in cert["warnings"]:
            continue
        for p in cert["verified"].get(k, ()):
            if p["kind"] != "whole":
                continue
            if (
                p["unit"] != k
                or p["source"] != digest(unit["body"])
                or standard(p["fragment"]) != standard(unit["body"])
                or p["day"] != unit["day"]
                or p["ref"] != unit["ref"]
                or not p["day"]
                or p["day"] > data["asof"]
            ):
                raise ValueError("detached case")
            eligible += 1
            source = p["fragment"]
            modal += bool(predicate(source).mode)
            v = predicate_pair(source, data["claim"])
            if v is not None:
                votes.add(v)
            if branch := conditional(source, data["claim"]):
                votes.add(branch[1])
    return dict(
        located=eligible,
        modal=modal,
        conflict=len(votes) > 1,
        verdict=next(iter(votes)) if len(votes) == 1 and not data["context"] else None,
    )


def guard_controls():
    """Check extraction and application separately against explicit synthetic tables."""
    from .exam_scope import branches, apply_branches, shape
    from .exam_guard_proof import Conditions

    totals = Counter()
    for role in ("재판장은", "검사는", "법원은"):
        for action in ("기록을 검토", "서류를 송부", "증거를 조사"):
            base = role + " " + action
            claim = base + "할 수 있다"
            s = (
                claim
                + ". 다만 신청이 있는 경우에는 "
                + base
                + "할 수 없다. 다만 철회된 경우에는 "
                + claim
            )
            rules = branches(s)
            totals["sources"] += 1
            totals["parsed"] += len(rules) == 3
            rule = Conditions(
                exception=Conditions(("신청이있는",), exception=Conditions(("철회된",)))
            )
            for facts, expected in (
                ({}, None),
                ({"신청이있는": False}, True),
                ({"신청이있는": True}, None),
                ({"신청이있는": True, "철회된": False}, False),
                ({"신청이있는": True, "철회된": True}, True),
            ):
                totals["cases"] += 1
                totals["structured"] += rule.holds(facts) is expected
                pred = apply_branches(rules, facts, shape(claim))
                totals["from_text"] += pred is expected
                totals["overclaim"] += pred is not None and pred is not expected
    return totals
