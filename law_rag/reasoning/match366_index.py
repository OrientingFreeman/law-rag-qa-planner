"""365. Compare intact conditions and all effects before passing candidates to resolution."""

from dataclasses import replace
from .trial354_index import Matcher as Previous
from .match366_language import parse
from .match366_frame import compare, digest
from .match366_sources import statute, holdings
from .scope338_logic import conjunction
from .integrated274_proof import validate


def derive(q, claim, source, units):
    values = compare(claim, source)
    if not values:
        return
    # Never short-circuit on a false first clause. The signed tree records
    # independent support for each effect, including the shared scope.
    parts = [("scope", True, units)] + [
        (f"effect_{i}", v, units) for i, v in enumerate(values)
    ]
    path = conjunction(q, "aligned_" + source.kind, parts)
    if path:
        path.update(claim_frame=claim.stamp, source_frame=source.stamp)
        validate(q, path)
        return path


class Matcher(Previous):
    def bindings(self, q):
        self.find(q)
        if q.hold or q.goal or q.topic or q.context:
            return
        claim = parse(q.text)
        if not claim:
            return
        for key in self.candidates[q][1]:
            if key.startswith("cpa."):
                readings = statute(self.book, key, parse)
            elif key.startswith("p"):
                readings = holdings(self, key, parse)
            else:
                continue
            for source, units in readings:
                path = derive(q, claim, source, units)
                if path:
                    yield path

    def aligned(self, q):
        return list(self.bindings(q))


def variations(q):
    yield "timing", replace(q, text="다음 날부터 " + q.text), None
    yield "exception", replace(q, text="다만, " + q.text), None
    yield "context", replace(q, context="별도 사건"), None
    s = q.text.strip().removesuffix(".")
    for a, b in (
        ("할 수 있다", "할 수 없다"),
        ("할 수 없다", "할 수 있다"),
        ("처벌하여야 한다", "처벌할 필요가 없다"),
        ("최후 송달", "최초 송달"),
        ("최초 송달", "최후 송달"),
    ):
        if s.count(a) == 1 and (s.endswith(a) or "송달" in a):
            yield "opposite", replace(q, text=s.replace(a, b)), False
            break
    for a, b in (("피고인", "피해자"), ("검사", "감정인"), ("발령시", "확정시")):
        if a in s:
            yield "participant_or_event", replace(q, text=s.replace(a, b, 1)), None
            break
    yield "spacing", replace(q, text="".join(s.split())), True


def controls(index, q, paths):
    signs = {p["truth"] for p in paths}
    if len(signs) != 1:
        return []
    sign = next(iter(signs))
    bindings = {digest(p["trace"]) for p in paths}
    out = []
    for name, test, relation in variations(q):
        found = index.aligned(test)
        got = {p["truth"] for p in found}
        if relation is None:
            ok = not got
        else:
            ok = (
                got == {sign == relation}
                and {digest(p["trace"]) for p in found} == bindings
            )
        out.append(dict(test=test.key, kind=name, ok=ok, proofs=digest(found)))
    return out
