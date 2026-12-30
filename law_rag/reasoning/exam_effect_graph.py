"""Small directed graph of whole, dated clauses. Facts and consequences never run backwards."""

from collections import defaultdict
from dataclasses import dataclass, asdict
import re

from .exam_elements import elements
from .exam_fact_bindings import conditions, atom
from .exam_independent import proof
from .exam_live import digest
from .exam_modality import standard
from .exam_scope import branches, shape, apply_branches
from .exam_scoped_semantics import relation

UNSAFE = re.compile(
    r"전항|각호|전조|준용|다음|위와같|이경우|제\d+조|거나|또는|한하여|특별한사정|주장|[?①-⑳]"
)
GUARD = re.compile("경우에는|때에는")


@dataclass(frozen=True)
class Clause:
    key: str
    requires: tuple
    effect: str
    fields: object
    exceptions: tuple

    def trace(self):
        return dict(
            unit=self.key,
            requires=[digest(x) for x in self.requires],
            effect=digest(self.effect),
            slots=asdict(self.fields),
            exceptions=[digest(asdict(x)) for x in self.exceptions],
        )


def parse(unit):
    if unit.items:
        return
    text = standard(unit.text)
    if not text or UNSAFE.search(text):
        return
    rs = branches(unit.text)
    if rs:
        return Clause(unit.key, (), text, elements(unit.text), rs)
    if re.search(r"[.。]|다만|제외|불구하고|그러나|때에만|경우에만|없는한", text):
        return
    pieces = GUARD.split(text)
    if len(pieces) > 2:
        return
    guards = ()
    if len(pieces) == 2:
        guards = conditions(pieces[0])
        if not guards or not pieces[1]:
            return
    return Clause(unit.key, guards, pieces[-1], elements(unit.text), ())


class EffectGraph:
    def __init__(self, units, asof):
        self.units = {}
        self.nodes = {}
        self.asof = asof
        self.producers = defaultdict(list)
        for u in units:
            if u.key in self.units:
                raise ValueError("ambiguous authority")
            if asof.provenance(proof("check", True, [u])) is None:
                continue
            self.units[u.key] = u
            if c := parse(u):
                self.nodes[u.key] = c
                if c.requires:
                    self.producers[atom(c.effect)[0]].append(c)

    def resolve(self, need, history, trail=()):
        value, refs = history.fact(need)
        key, negative = atom(need)
        if key in trail or len(trail) >= 4:
            return
        # Never infer a missing case fact from a legal conclusion.
        if value is not None:
            return (value, [], refs) if refs else None
        if key in history.facts.values or not re.fullmatch(
            r"[가-힣]{2,40}(?:효력|권한|자격)이있다", key
        ):
            return
        paths = []
        for c in self.producers[key]:
            witnesses = [self.resolve(x, history, trail + (key,)) for x in c.requires]
            if witnesses and all(w and w[0] for w in witnesses):
                paths.append(
                    (
                        atom(c.effect)[1] == negative,
                        [c.key] + [k for _, ids, _ in witnesses for k in ids],
                        [h for _, _, refs in witnesses for h in refs],
                    )
                )
        if paths and len({p[0] for p in paths}) == 1:
            return min(paths, key=lambda p: (len(p[1]), p[1]))

    def prove(self, claim, history):
        for k, c in self.nodes.items():
            u = self.units[k]
            via = []
            refs = []
            value = relation(u.text, claim)
            if value is None and c.requires:
                witnesses = [self.resolve(x, history) for x in c.requires]
                if not all(w and w[0] for w in witnesses):
                    continue
                via = [i for _, ids, _ in witnesses for i in ids]
                refs = [h for _, _, facts in witnesses for h in facts]
                value = relation(c.effect, claim)
            elif value is None and c.exceptions:
                facts = {}
                for branch in c.exceptions[1:]:
                    needs = conditions(branch.guard)
                    if len(needs) != 1 or not (w := self.resolve(needs[0], history)):
                        break
                    facts[branch.guard] = w[0]
                    via.extend(w[1])
                    refs.extend(w[2])
                    if not w[0]:
                        break
                value = apply_branches(c.exceptions, facts, shape(claim))
            if value is None or k in via:
                continue
            keys = list(dict.fromkeys(via + [k]))
            p = proof(
                "grounded_graph" if refs else "scope_pair", value, [self.units[i] for i in keys]
            )
            trace = self.asof.provenance(p)
            if trace is None:
                raise ValueError("changed authority")
            yield dict(
                p, trace=trace, facts=sorted(set(refs)), path=[self.nodes[i].trace() for i in keys]
            )
