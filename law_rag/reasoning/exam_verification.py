"""Check full-scope propositions independently of the model's answer."""

from .exam_authorities import split_force
from .exam_auto import normal
from .exam_composite import split
from .exam_entailment import YES, NO
from .exam_projections import project
from .exam_requirement_alignment import compare_fields
from .exam_live import digest

REVERSE = {"허용": "할수없다", "금지": "할수있다", "의무": "할의무가없다", "의무없음": "해야한다"}


def verify_claim(engine, stem, claim, hits):
    comparisons = []
    units = []
    for hit in hits:
        u = engine.sources[hit["id"]]
        if (
            u.day > engine.day
            or u.day != hit["day"]
            or digest(u.text) != hit["hash"]
            or u.ref != hit["ref"]
        ):
            raise ValueError("source mismatch")
        units.append(u)
        fields = compare_fields(u.text, claim)
        comparisons.append(dict(id=u.key, slots={k: v["change"] for k, v in fields.items()}))

    proofs = []

    def record(method, value, refs):
        if not refs or not all(
            k in engine.sources and engine.sources[k].day <= engine.day for k in refs
        ):
            return
        proofs.append(
            dict(
                method=method,
                truth=value,
                ids=refs,
                hashes=[digest(engine.sources[k].text) for k in refs],
            )
        )

    for p in engine.prove(stem, claim):
        record(p["rule"], p["truth"], [s["id"] for s in p["sources"]])
    # Try the opposite legal consequence with the same actor, prerequisites and quantities.
    # A failed search for it never supports the original claim.
    root, force = split_force(normal(claim))
    if force:
        for p in engine.prove(stem, root + REVERSE[force]):
            if p["truth"] is True:
                record("counter:" + p["rule"], False, [s["id"] for s in p["sources"]])
    if units:
        _, steps = project(engine.bank, claim, units)
        for step in steps:
            if step["verdict"] in (YES, NO):
                record("projection", step["verdict"] == YES, [x["id"] for x in step["sources"]])
    values = {p["truth"] for p in proofs}
    return dict(
        truth=next(iter(values)) if len(values) == 1 else None,
        conflict=len(values) > 1,
        proofs=proofs,
        comparisons=comparisons,
    )


def assess(row, engine, hits):
    layout = split(row)
    checks = []
    if layout.patterns:
        for label, body in zip(layout.labels, layout.claims, strict=True):
            checks.append(
                dict(label=label, **verify_claim(engine, row[0].partition("?")[0], body, hits))
            )
    truths = [r["truth"] for r in checks]
    feasible = layout.feasible(truths) if checks else []
    # Relative superlatives don't imply all remaining options are false.
    relative = layout.kind == "single" and "가장" in row[0]
    conflict = any(x["conflict"] for x in checks) or bool(checks and not relative and not feasible)
    unique = (
        not conflict
        and not relative
        and len(feasible) == 1
        and sum(x is not None for x in truths) >= 2
    )
    return dict(
        kind=layout.kind,
        checks=checks,
        conflict=conflict,
        feasible=[] if relative else feasible,
        rule_choice=feasible[0] if unique else None,
    )


def decide(review, model_choice):
    if review["conflict"]:
        return None
    return review["rule_choice"] or model_choice
