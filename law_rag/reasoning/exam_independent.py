"""Assess one claim at a time, with a separate channel for non-binding suggestions."""

from .exam_verification import verify_claim
from .exam_claims import frame
from .exam_requirement_alignment import compare_fields
from .exam_live import digest


def verdict(proofs, conditional=False):
    votes = {p["truth"] for p in proofs}
    if any(type(p["truth"]) is not bool for p in proofs):
        raise ValueError("untyped proof")
    if len(votes) == 2:
        return "CONFLICT"
    if votes:
        return "TRUE" if True in votes else "FALSE"
    return "CONDITIONAL" if conditional else "UNKNOWN"


def proof(method, truth, units):
    if not units or type(truth) is not bool:
        raise ValueError("no independent justification")
    return dict(
        method=method,
        truth=truth,
        ids=[u.key for u in units],
        hashes=[digest(u.text) for u in units],
    )


def independent(engine, stem, text, option, hits):
    info = frame(stem, text)
    key = option["candidate"]
    selected = [h for h in hits if h["id"] == key]
    if key is not None and (
        len(selected) != 1 or not any(c["id"] == key and c["accepted"] for c in option["ranked"])
    ):
        raise ValueError("assignment not in evidence")
    review = verify_claim(engine, stem, text, selected)
    proofs = review["proofs"]
    diffs = []
    if selected:
        premise = engine.sources[key].text
        diffs = [k for k, d in compare_fields(premise, text).items() if d["change"] != "same"]
    conditional = info.exception or "exception" in diffs or "condition" in diffs
    state = verdict(proofs, conditional)
    return dict(
        label=option["label"],
        source=key,
        frame=info.trace(),
        state=state,
        proofs=proofs,
        differences=diffs,
        counter=any(p["truth"] is False for p in proofs),
    )


def truth(check):
    return {"TRUE": True, "FALSE": False, "CONFLICT": None, "CONDITIONAL": None, "UNKNOWN": None}[
        check["state"]
    ]


class CounterIndex:
    """Lookup both signs by aligned scope. No discovery-only material can confirm a claim."""

    def __init__(self, engine):
        from collections import defaultdict
        from .exam_requirement_alignment import usable
        from .exam_scope import shape, branches

        self.engine = engine
        self.by_root = defaultdict(list)
        self.guarded = []
        for u in engine.sources.values():
            if u.day > engine.day or u.case or u.items or not usable(engine.bank, u):
                continue
            if rules := branches(u.text):
                self.guarded.append((u, rules))
            elif s := shape(u.text):
                self.by_root[s.root].append((u, s))

    def search(self, text):
        from .exam_scope import shape, comparison, scoped_exception

        result = []
        target = shape(text)
        if target:
            for u, source in self.by_root.get(target.root, ()):
                if (value := comparison(source, target)) is not None:
                    result.append(proof("aligned_scope", value, [u]))
        for u, rules in self.guarded:
            if (value := scoped_exception(rules, text)) is not None:
                result.append(proof("guarded_scope", value, [u]))
        return result

    def check(self, stem, text, option, hits):
        result = independent(self.engine, stem, text, option, hits)
        result["proofs"].extend(self.search(text))
        return update(result)


def update(result):
    proofs = result["proofs"]
    result["state"] = verdict(proofs, result["state"] == "CONDITIONAL")
    result["counter"] = any(not p["truth"] for p in proofs)
    return result
