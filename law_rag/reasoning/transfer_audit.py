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
