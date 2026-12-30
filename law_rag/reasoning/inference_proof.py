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

    def chain(self, raw, context="", *, limit=4):
        """Search both signs of every prerequisite. No cyclic or conflicting support."""
        facts = Facts(context)
        query = facts.resolve(raw)
        if not query or not (target := parse(query)) or len(target) != 1:
            return []
        claim = target[0]
        if claim.direction == "necessary" or not 1 <= limit <= 6:
            return []
        assumed = {p: Step((), tuple(refs)) for p, refs in facts.facts.items()}
        for predicate in claim.premises:
            assumed[predicate] = Step((), (digest([raw, asdict(predicate)]),))
        goal = claim.effect

        def search(atom, seen):
            if atom in seen or atom.opposite() in seen or len(seen) >= limit:
                return {}
            found = {}
            for val in (atom, atom.opposite()):
                if val in assumed:
                    found[val] = assumed[val]
                for rule in self.by_effect.get(val, ()):
                    if len(rule.branches) != 1:
                        continue
                    branch = rule.branches[0]
                    if branch.direction == "necessary":
                        continue
                    links = []
                    for p in branch.premises:
                        answers = search(p, seen | {atom})
                        if set(answers) != {p}:
                            break
                        links.append(answers[p])
                    else:
                        depth = 1 + max((l.depth for l in links), default=0)
                        step = Step(
                            tuple(k for l in links for k in l.sources) + (rule.key,),
                            tuple(h for l in links for h in l.assumptions),
                            tuple(h for l in links for h in l.derivation) + (branch.signature(),),
                            depth,
                        )
                        if val not in found or step.depth < found[val].depth:
                            found[val] = step
            return found

        outcomes = search(goal, set())
        if len(outcomes) != 1:
            return []
        value, step = next(iter(outcomes.items()))
        if step.depth < 2:
            return []
        # No weakening to unrelated conditionals.
        if not all(digest([raw, asdict(p)]) in step.assumptions for p in claim.premises):
            return []
        return [self.packet(raw, context, value == goal, step, "multi_step")]

    def qualified(self, raw, context=""):
        """A proviso is evaluated only after its parent. Unknown overrides block."""
        facts = Facts(context)
        resolved = facts.resolve(raw)
        if not resolved or not (q := parse(resolved)):
            return []
        result = []
        claim = q[0]
        goal = claim.effect
        known = dict(facts.facts)
        for p in claim.premises:
            known[p] = (digest([raw, asdict(p)]),)
        for rule in self.rules.values():
            base, *rest = rule.branches
            if base.effect.compare(goal) is None:
                continue
            if not rest and base.direction != "necessary":
                continue
            if q == rule.branches:
                used = ()
                value = True
                applied = list(q)
            else:
                if len(q) != 1 or claim.direction == "necessary":
                    continue
                applied = [base]
                if base.direction == "necessary":
                    # Only a failed explicit prerequisite licenses this inference.
                    if (
                        rest
                        or base.effect.kind != "permission"
                        or not base.effect.positive
                        or guard(base.premises, known) is not False
                    ):
                        continue
                    conclusion = base.effect.opposite()
                else:
                    if guard(base.premises, known) is not True:
                        continue
                    conclusion = base.effect
                    for sub in rest:
                        state = guard(sub.premises, known)
                        applied.append(sub)
                        if state is None:
                            conclusion = None
                            break
                        if not state:
                            break
                        conclusion = sub.effect
                    if conclusion is None:
                        continue
                inputs = {p for b in applied for p in b.premises}
                if any(p not in inputs and p.opposite() not in inputs for p in claim.premises):
                    continue
                used = tuple(h for p in inputs for f in (p, p.opposite()) for h in known.get(f, ()))
                value = conclusion.compare(goal)
            step = Step((rule.key,), used, tuple(b.signature() for b in applied), 1)
            result.append(self.packet(raw, context, value, step, "guarded_exception"))
        return result
