"""384. Isolated inference and diagnostics, without answer or sibling access."""

from dataclasses import asdict, replace
from .atom378_index import Matcher as Previous
from .dep384_sources import Evidence, digest
from .dep384_audit import blockers
from .dep384_events import events
from .integrated274_routes import plan
from .integrated274_proof import resolve


class Matcher(Previous):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.semantic = Evidence(self)

    def inspect_structure(self, q, old):
        state, formula, rows, p = self.semantic.evaluate(q)
        arcs, frames = events(q.text)
        controls = []
        if p:
            for label, other in (
                ("context", replace(q, context="다른 사건")),
                ("quotation", replace(q, text="“" + q.text + "”")),
                ("proviso", replace(q, text="다만, " + q.text)),
                ("time", replace(q, text="다음날부터 " + q.text)),
            ):
                new = self.semantic.evaluate(other)[-1]
                if new and digest(new["trace"]) == digest(p["trace"]):
                    raise ValueError("reused proof across scopes")
                controls.append(label)
        return dict(
            claim=old["claim"],
            target=old["target"] and old["state"] == "unsupported",
            markers=blockers(q.text),
            roles=sorted({r for f in frames for r, _, _ in f.arguments}),
            arcs=digest([asdict(a) for a in arcs]),
            events=len(frames),
            state=state,
            formula=bool(formula),
            structure=formula.stamp if formula else None,
            supported=sum(r[0] == "bound" for r in rows),
            controls=controls,
            proof=digest(p),
        )


class Isolated:
    """Use previous safety vetoes but never read a previous route's evidence or sign."""

    def __init__(self, index):
        self.index = index

    def decide(self, q, primary, extra):
        state, _, _, proof = self.index.semantic.evaluate(q)
        routes = plan(q)
        if tuple(extra["detail"]["routes"]) != routes:
            raise ValueError("changed task")
        groups = {name: [] for name in routes}
        if proof:
            if "primary" not in groups:
                raise ValueError("unexpected scope")
            groups["primary"].append(proof)
        stop = primary["stop"]
        if stop in ("proved", "unresolved"):
            stop = ""
        if state == "conflict":
            stop = "conflict"
        return resolve(
            q,
            dict(paths=groups, stop=stop, detail={}),
            dict(
                paths={}, detail=dict(routes=routes, blocked=extra["detail"]["blocked"])
            ),
        )


def check_permutations(index):
    """Metamorphic probe on statute-derived pairs. Never an exam accuracy metric."""
    from collections import Counter
    from .align304_forms import particle
    from .integrated274_core import Query
    from .dep384_logic import PAIRS

    counts = Counter()
    checks = []
    endings = {family: (yes, no) for family, yes, no in PAIRS}
    for key, entries in sorted(index.semantic.facts.items()):
        if key[0] != "roles":
            continue
        signs = {leaf.sign for leaf, _ in entries}
        if len(signs) != 1 or not all(leaf.invertible for leaf, _ in entries):
            counts["excluded"] += 1
            continue
        signed = next(iter(signs))
        _, guards, family, verb, arguments = key
        roles = dict(arguments)
        actor, obj = roles["actor"], roles["object"]
        pieces = [obj + particle(obj, "을", "를"), actor + particle(actor, "이", "가")]
        if "recipient" in roles:
            pieces.append(roles["recipient"] + "에게")
        pieces.extend(roles[k] for k in ("time", "means") if k in roles)
        counts["pairs"] += 1
        required = {u["id"] for _, units in entries for u in units}
        for sign, ending in zip((True, False), endings[family], strict=True):
            q = Query(" ".join([*pieces, verb + ending]), index.book.day)
            state, _, _, path = index.semantic.evaluate(q)
            if path:
                if path["truth"] != (signed == sign) or not required <= set(
                    path["ids"]
                ):
                    raise ValueError("incorrect predicate permutation")
                counts["affirmed" if path["truth"] else "refuted"] += 1
            else:
                counts["abstained"] += 1
            checks.append((q.key, state, digest(path)))
    return dict(counts=dict(counts), fingerprint=digest(checks))
