"""Assess one claim at a time, with a separate channel for non-binding suggestions."""

from .exam_verification import verify_claim
from .exam_claims import frame
from .exam_requirement_alignment import compare_fields
from .exam_live import digest


def verdict(proofs, conditional=False):
    votes = {p["truth"] for p in proofs}
    if any(type(t) is not bool for t in votes):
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
