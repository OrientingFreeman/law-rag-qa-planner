"""607–612. Check explicit alternatives, cumulative requirements and vetoes."""

from collections import defaultdict
from dataclasses import dataclass
from functools import lru_cache
import re
from .meaning606 import Reader as Prior, wording, ACTOR, digest
from .meaning_atom import terminal

BLOCK = re.compile(
    r"예외|제외|다만|아니면|특별한|에만|한하여|한해서|오직|경우에도|때에도|아닌한|없는한|원칙적|불구하고|이후|이전|먼저|이어서|다음|[“”‘’]|다\."
)
CONDITION = re.compile(r"(.+?)(?:경우|때)(?:에는|에|는)?,?(.+)")
JOIN = re.compile(r"(경우|때)(또는|및)")
MULTI = re.compile(r"또는|및|거나|그리고|경우|한때|만약|라면|,|(?:이고|하고|으며)(?=.)")


@dataclass(frozen=True)
class Requirements:
    clauses: frozenset
    operator: str
    effect: tuple
    sign: bool


@lru_cache(maxsize=16384)
def compile_rule(text):
    s = wording(text)
    if BLOCK.search(s):
        return
    links = JOIN.findall(s)
    if len(links) > 1:
        return
    mode = "single"
    clauses = []
    if links:
        sep, op = links[0]
        left, s = s.split(sep + op, 1)
        mode = "any" if op == "또는" else "all"
        clauses.append(left)
    m = CONDITION.fullmatch(s)
    if not m:
        return
    clauses.append(m[1])
    effect = m[2]
    a = terminal(effect)
    if (
        not a
        or (links and not ACTOR.match(effect))
        or effect.startswith(
            (
                "문에",
                "라도",
                "만",
                "에는",
                "가아니",
                "를",
                "가아닌",
                "로",
                "도",
                "와",
                "이면",
            )
        )
        or MULTI.search(effect)
        or any(
            (links and not ACTOR.match(c)) or MULTI.search(c) or len(c) < 5
            for c in clauses
        )
        or len(set(clauses)) != len(clauses)
    ):
        return
    return Requirements(frozenset(clauses), mode, (a.stem, a.family), a.positive)


def assess(claim, rule):
    if not claim or not rule or claim.effect != rule.effect:
        return "unrelated"
    if claim.operator == rule.operator and claim.clauses == rule.clauses:
        covered = True
    elif rule.operator == "any" and claim.operator == "single":
        covered = claim.clauses <= rule.clauses
    else:
        covered = False
    if not covered:
        return "missing"
    if claim.sign == rule.sign:
        return "supported"
    if re.search("아니|않|못|없이|및|없", claim.effect[0]):
        return "missing"
    return "refuted"


class Reader(Prior):
    stage = 612

    def __init__(self, docs):
        super().__init__(docs)
        self.effects = defaultdict(list)
        for rules in self.rules.values():
            for r in rules:
                if t := compile_rule(r.text):
                    self.effects[t.effect].append(r)

    def relation(self, text, rule):
        state = assess(compile_rule(text), compile_rule(rule.text))
        if state in ("supported", "refuted"):
            return state == "supported"
        if state == "missing":
            return None
        return super().relation(text, rule)

    def candidates(self, q, hits):
        seen = set()
        found = False
        for r in super().candidates(q, hits):
            seen.add(r)
            yield r
            found |= self.relation(q.text, r) is not None
        t = compile_rule(q.text)
        if t and found:
            for r in self.effects.get(t.effect, ()):
                if r not in seen and self.active(r, q.day):
                    yield r

    def decide(self, q):
        check, log = super().decide(q)
        t = compile_rule(q.text)
        if t:
            log["requirements"] = dict(
                operator=t.operator,
                clauses=sorted(map(digest, t.clauses)),
                effect=digest(t.effect),
            )
        return check, log
