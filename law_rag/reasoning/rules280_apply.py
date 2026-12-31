"""279. Apply signed edges and retain intermediate findings and exception guards."""

from dataclasses import asdict
from .exam_live import digest
from .meaning_norm import proof
from .trial268_chain import Edge, Fact, derive
from .rules280_audit import Audit, diagnosis
from .rules280_concepts import topic, concepts
from .rules280_sources import extract
from .rules280_alignment import align
from .integrated274_proof import resolve


def derive_effect(name, frame, sources, day, audit):
    if "condition_claim" in frame.facts and not audit.test("compound_scope", frame.sign):
        return
    edges = []

    def edge(premises, output, polarity, *keys):
        needs = tuple(Fact(k.lstrip("!"), not k.startswith("!")) for k in premises.split())
        edges.append(Edge(needs, Fact(output, polarity), tuple(sources[k] for k in keys)))

    if name == "standing":
        # An actual merits determination suffices only for the existential claim.
        edge("incapable", "possible_merits", True, "acquittal")
        edge("possible_merits", "possible", True, "party_example", "actual_party")
    elif name == "dismissal":
        edge("charged_incapable", "personal_act_impaired", True, "defense")
        edge("personal_act_impaired", "suspension_with_exceptions", True, "306.1", "306.4")
        edge("suspension_with_exceptions", "must_dismiss_for_incapacity", False, "328.1")
        if "condition_claim" in frame.facts:
            edge("condition_claim suspension_with_exceptions", "absolute_bar", False, "306.4")
            edge(
                "!absolute_bar !must_dismiss_for_incapacity",
                "must_dismiss",
                False,
                "306.4",
                "328.1",
            )
        else:
            edge("!must_dismiss_for_incapacity", "must_dismiss", False, "328.1")
    elif name == "choice":
        edge("victim capable", "capacity", True, "personal")
        for act in ("withdraw", "no_punishment"):
            edge("capacity offence personally " + act, "alone", True, "withdrawal")
    elif name == "retainer":
        edge("chosen breach", "breach_by_selected_counsel", True, "representation")
        edge("breach_by_selected_counsel ordinary", "void", False, "representation")
    elif name == "jury":
        edge("court eligible omission ordinary_trial", "procedural_defect", True, "waiver")
        edge("appeal notice time deliberation", "informed_choice", True, "notice")
        edge("informed_choice opt_out waiver", "express_waiver", True, "waiver")
        edge("procedural_defect express_waiver", "cured", True, "notice", "waiver")
    elif name == "record":
        # A qualified application of the factors, not an article 315 holding
        # attributed to the judgment that classified the individual statement.
        edge("counsel advisory sent print", "individual_advisory_statement", True, "advice")
        edge("individual_advisory_statement", "mechanical_business_entry", False, "routine")
        edge("!mechanical_business_entry", "routine", False, "routine", "315.0")
    facts = tuple(map(Fact, frame.facts))
    required = {x.name for e in edges for x in e.needs} - {e.result.name for e in edges}
    missing = required - set(frame.facts)
    if name == "choice":
        missing -= {"withdraw", "no_punishment"}
    if not audit.test(
        "exceptions" if missing & {"ordinary", "opt_out", "waiver"} else "requirements",
        not missing,
        missing=sorted(missing),
    ):
        return
    result = derive(facts, edges, Fact(frame.target, frame.sign), day)
    if audit.test("derivation", result is not None):
        return result


class Application:
    def __init__(self, book):
        self.book = book

    def search(self, q):
        if q.day != self.book.day or not q.text.strip():
            raise ValueError("wrong assertion date or empty text")
        name = topic(q.text)
        a = Audit(q.key, name)
        if not a.test("independent_scope", not (q.hold or q.goal or q.topic or q.context)):
            return [], a.report()
        if not a.test("discovery", name, concepts=[c.name for c in concepts(q.text)]):
            return [], a.report()
        sources = extract(self.book, name, a)
        if not sources:
            return [], a.report()
        f = align(name, q.text, a)
        if not f:
            return [], a.report()
        result = derive_effect(name, f, sources, q.day, a)
        if not result:
            return [], a.report()
        truth, steps = result
        used = {h for step in steps for h in step["sources"]}
        trace = [t for t in sources.values() if digest(t) in used]
        return [
            proof(
                q.text,
                "effect_" + name,
                truth,
                trace,
                steps=steps,
                frame=asdict(f),
                basis="factor_application" if name == "record" else "rule_application",
            )
        ], a.report()

    def decide(self, q, core, extra):
        # All paths enter the same conflict check, including previously supported claims.
        baseline, old = resolve(q, core, extra)
        paths, report = self.search(q)
        check, log = baseline, old
        if paths:
            groups = core["paths"]
            primary = dict(core, paths=dict(groups, application=[*groups["application"], *paths]))
            check, log = resolve(q, primary, extra)
        log = dict(log, review280=report, prior_stop=old["stop"], diagnosis=diagnosis(log, report))
        return check, log
