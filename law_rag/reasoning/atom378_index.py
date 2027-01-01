"""378. Integrate clause-local proof paths and answer-independent diagnostics."""

from dataclasses import replace
from .route372_index import Matcher as Previous
from .atom378_syntax import classify
from .atom378_proof import resolve
from .atom378_sources import catalog, digest


class Matcher(Previous):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.atomic_facts = catalog(self.book, self)

    def atoms(self, q):
        return resolve(q, self.book, self.atomic_facts, self)

    def inspect_atoms(self, q, old):
        state, request, rows, path = self.atoms(q)
        group, markers = classify(q.text)
        checks = []
        if path:
            for kind, test in (
                ("separate_case", replace(q, context="별도의 사실관계")),
                ("exception", replace(q, text="다만, " + q.text)),
                ("timing", replace(q, text="다음날부터 " + q.text)),
                ("quotation", replace(q, text=q.text.rstrip(".") + "고 주장한다.")),
                ("spacing", replace(q, text="".join(q.text.split()))),
            ):
                other = self.atoms(test)[-1]
                if kind == "spacing":
                    if not other or any(
                        path[k] != other[k] for k in ("truth", "reading", "trace")
                    ):
                        raise ValueError("spacing changed the proof")
                elif other:
                    raise ValueError("scope carried over: " + kind)
                checks.append(kind)
            # A false leaf must never authorize early termination.
            for leaf in request.atoms:
                facts = self.atomic_facts.copy()
                facts.pop(leaf.key)
                if resolve(q, self.book, facts, self)[-1]:
                    raise ValueError("incomplete projection")
                checks.append("missing_leaf")
        return dict(
            claim=old["claim"],
            target=old["low"] and old["cause"] == "unsupported_construction",
            group=group,
            markers=markers,
            state=state,
            operator=request.kind if request else None,
            atoms=len(rows),
            grounded=sum(s == "proved" for s, _, _ in rows),
            controls=checks,
            proof=digest(path),
        )
