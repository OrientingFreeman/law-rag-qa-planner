"""395. Add corroborated holdings to each atom, retaining independent vetoes."""

from dataclasses import replace
from .gap390_index import Alignment, Matcher as Previous, merge
from .dep384_sources import combine
from .ratio396_audit import record
from .ratio396_read import read, match


def inspect(index, q, formula):
    if not formula:
        return (), (), ()
    _, hits = index.discover(q)
    checks = []
    rules = []
    for hit in hits:
        if hit.lane == "law":
            checks.append("statute")
            continue
        state, found = read(index, hit)
        checks.append(state)
        rules.extend(found)
    return hits, checks, rules


def additions(leaf, rules, scoped):
    for rule in rules:
        if rule.specific and not scoped:
            continue
        truth = match(rule, leaf)
        if truth is not None:
            yield truth, rule.units, rule.method


class Reader(Alignment):
    def evaluate(self, q):
        initial = super().evaluate(q)
        state, f, rows, _ = initial
        if state not in ("proved", "missing"):
            return initial
        rules = inspect(self.index, q, f)[2]
        if not rules:
            return initial
        final = [
            merge(row, additions(leaf, rules, self.scoped), self.scoped)
            for row, leaf in zip(rows, f.effects, strict=True)
        ]
        for reason in ("conflict", "restriction", "missing"):
            if any(r[0] == reason for r in final):
                return reason, f, final, None
        return "proved", f, final, combine(q, f, final)


class Matcher(Previous):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.alignment = Reader(self, True)
        self.general = Reader(self, False)

    def report(self, q, old):
        _, f, rows, path = self.alignment.evaluate(q)
        hits, checks, _ = inspect(self, q, f)
        methods = {s for r in rows for s in r[3]} if path else set()
        controls = 0
        if path:
            for other in (
                replace(q, context="다른 사건"),
                replace(q, topic="별건"),
                replace(q, text="다만, " + q.text),
                replace(q, text="오직 " + q.text),
                replace(q, text="“" + q.text + "”"),
                replace(q, text="다음날부터 " + q.text),
            ):
                if self.alignment.evaluate(other)[-1]:
                    raise ValueError("proof reused for altered scope")
                controls += 1
        return record(old, hits, checks, methods, controls)
