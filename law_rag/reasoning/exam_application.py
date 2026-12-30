"""Evidence-only application and paired routing. No grading labels or paper identifiers."""

from .exam_analogies import Holdings
from .exam_asof import temporal_claims
from .exam_clock import stamps, compare_clock, calendar_rules
from .exam_decisions import layout_for, category, shared_case, constrain
from .exam_fact_bindings import apply_condition, SENTENCE
from .exam_guards import exception_proof, mandatory_counsel
from .exam_links import linked_claims
from .exam_roles import instantiate, bound_facts
from .exam_independent import update
from .exam_proof_run import RuleRun
from .exam_router import route
from .exam_recording import recording


def common(stem):
    # Discard the interrogative, then stop before the first labelled choice.
    head = SENTENCE.split(stem.partition("?")[0].strip())[:-1]
    return " ".join([*(s + "." for s in head), shared_case(stem)]).strip()


def validate_edges(check, asof):
    paths = []
    for p in check["proofs"]:
        if (trace := asof.provenance(p)) is not None:
            paths.append(dict(p, trace=trace))
    check["withheld"] = len(check["proofs"]) - len(paths)
    check["proofs"] = paths
    if check["state"] != "CONFLICT":
        update(check)


class Application:
    def __init__(self, asof):
        self.asof = asof
        self.base = RuleRun(asof.engine)
        self.holdings = Holdings(asof.engine)

    def derive(self, passage, facts, events, claim, include_holdings):
        units = self.asof.units
        if not passage:
            return (
                (self.holdings.search(claim) if include_holdings else [])
                + calendar_rules(units, claim)
                + linked_claims(units, claim)
                + temporal_claims(units, claim)
            )
        paths = []
        if include_holdings and (p := recording(self.holdings.licensed, passage, claim)):
            paths.append(p)
        if p := compare_clock(events, claim):
            paths.append(p)
        binding = instantiate(passage, claim)
        if binding:
            claim, ref = binding
            paths.extend(self.base.scope.search(claim))
        if facts.values:
            if p := mandatory_counsel(units, facts, claim):
                paths.append(p)
            for u in units.values():
                if u.items:
                    continue
                if p := apply_condition(u, facts, claim) or exception_proof(u, facts, claim):
                    paths.append(p)
        if binding:
            for p in paths:
                p["role"] = ref
        return paths

    def analyse(self, row, record, include_holdings=True):
        result = self.base.analyse(row, record)
        layout = layout_for(row)
        passage = common(row[0])
        facts = bound_facts(passage)
        events = stamps(passage)
        result["shared"] = bool(passage)
        for claim, c in zip(layout.claims, result["checks"], strict=True):
            if not category(row[0]) and c["state"] != "CONFLICT":
                c["proofs"].extend(self.derive(passage, facts, events, claim, include_holdings))
            validate_edges(c, self.asof)
        limits = constrain(layout, result["checks"], result["relative"])
        return dict(result, limits=limits, choice=limits["rule_choice"])


def choose_prompt(options, checks, units):
    # One model call reads the entire question. Use a replacement bundle only
    # when *every* change has independent support, including incidental changes.
    changed = False
    for o, c in zip(options, checks, strict=True):
        key = o["candidate"]
        if key == o["original"]:
            continue
        changed = True
        if key and any(key in p["ids"] for p in c["proofs"]):
            continue
        if key in units and any(
            p["id"] == key and p["accepted"] and p.get("method") == "exact_heading"
            for p in o["ranked"]
        ):
            continue
        return "original"
    return "screened" if changed else "same"


def paired_route(row, record, screened, raw, updated, fit, units):
    checks = record["checks"]
    layout = layout_for(row)
    prompt = choose_prompt(screened["options"], checks, units)

    def solve(outputs, original):
        # Source sharing in the soft votes must correspond to the prompt used.
        votes = [
            dict(c, source=o["original"]) if original else c
            for c, o in zip(checks, screened["options"], strict=True)
        ]
        deltas = [r["logits"][0] - r["logits"][1] for r in outputs[1:]]
        return route(layout, votes, outputs[0]["logits"], deltas, fit, record["relative"])

    unguarded = solve(updated, False)
    result = solve(raw, True) if prompt == "original" else unguarded
    if result["limits"] != record["limits"]:
        raise ValueError("altered constraints")
    return dict(result, prompt=prompt), unguarded
