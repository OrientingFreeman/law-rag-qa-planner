"""Evidence-carrying inference for a single claim. No answer, question ID or sibling."""

from collections import defaultdict
from dataclasses import asdict, dataclass
from .exam_live import digest
from .inference_facts import Facts
from .inference_rules import compile_rule, parse


@dataclass(frozen=True)
class Step:
    sources: tuple
    assumptions: tuple = ()
    derivation: tuple = ()
    depth: int = 0


def guard(premises, known):
    """Three-valued AND. Lack of a fact supplies neither truth nor falsity."""
    if any(p in known and p.opposite() in known for p in premises):
        return None
    if any(p.opposite() in known for p in premises):
        return False
    if all(p in known for p in premises):
        return True


class Inference:
    def __init__(self, units, day):
        self.day = day
        self.units = {}
        self.rules = {}
        self.by_effect = defaultdict(list)
        for u in units:
            if u.key in self.units:
                raise ValueError("duplicate authority")
            if rule := compile_rule(u, day):
                self.units[u.key] = u
                self.rules[u.key] = rule
                for b in rule.branches:
                    self.by_effect[b.effect].append(rule)

    def packet(self, raw, context, value, step, method):
        ids = sorted(set(step.sources))
        if not ids:
            return
        trace = [self.rules[k].verify(self.units[k], self.day) for k in ids]
        return dict(
            method=method,
            truth=value,
            ids=ids,
            trace=trace,
            hashes=[x["hash"] for x in trace],
            query=digest([raw, context, self.day]),
            premises=sorted(set(step.assumptions)),
            steps=step.derivation,
            depth=step.depth,
        )

    def direct(self, raw, context=""):
        facts = Facts(context)
        query = facts.resolve(raw)
        if not query or not (target := parse(query)):
            return []
        goal = target[0].effect
        paths = []
        for value in (goal, goal.opposite()):
            for rule in self.by_effect.get(value, ()):
                branch = rule.branches[0]
                if len(rule.branches) != 1 or len(target) != 1:
                    continue
                if (
                    branch.direction == target[0].direction
                    and branch.premises == target[0].premises
                ):
                    if branch.direction == "necessary" and value != goal:
                        continue
                    cited = ()
                elif (
                    target[0].direction == "asserted"
                    and branch.direction == "sufficient"
                    and guard(branch.premises, facts.facts) is True
                ):
                    cited = tuple(h for p in branch.premises for h in facts.facts[p])
                else:
                    continue
                step = Step((rule.key,), cited, (branch.signature(),), 1)
                paths.append(self.packet(raw, context, value == goal, step, "scoped_application"))
        return paths
