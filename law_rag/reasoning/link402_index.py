"""401. Extend the reason reader without consulting cohort tags or prior answers."""

from dataclasses import replace
import re
from .dep384_sources import combine
from .gap390_index import merge
from .ratio396_index import Matcher as Previous, Reader as Base
from .ratio396_read import Rule, contested, match
from .ratio396_spans import numbered, clauses
from .ratio396_read import interpret
from .match366_frame import digest, surface
from .link402_audit import record
from .link402_cite import verify, parse
from .link402_quote import warrant, constitution, applies
from .link402_windows import passage, time_match


def inspect(index, hit):
    if hit.lane == "law":
        return "statute", None
    doc = index.book.tl.docs.get(hit.key)
    if not doc or contested(doc, index, hit.key):
        return "review", None
    items = numbered(doc, hit)
    if not items:
        return "numbering", None
    raw = items["articles"].raw
    state, units = verify(index, raw, doc["day"], constitution)
    if not units:
        return state, None
    ids = {u["id"] for u in units}
    cited = {(a, n) for f, a, _, n in parse(raw) if n and f == "cpa"}
    if cited:
        # A different article number in the reasons needs manual resolution.
        written = set(re.findall(r"형사소송법제(\d+)조제(\d+)호", surface(doc["body"])))
        if written - cited:
            return "item_discrepancy", None
    found = warrant(doc, items, ids) or passage(doc, items, ids)
    if not found and cited:
        # An item reference alone cannot authorize a conclusion. Require the
        # same whole holding in both the numbered summary and the reasons.
        complete = []
        for part in clauses(doc):
            value = interpret(part.text, part.kind, items, ids, False)
            if value and value[0] == "whole_reason":
                complete.append((*value[:3], (part.start, part.end)))
        if len(complete) == 1:
            found = complete[0]
    if not found and "사정만으로" in surface(
        items["issue"].raw + " " + (items["summary"].raw if items["summary"] else "")
    ):
        return "sole_ground_limit", None
    if not found:
        return ("item_verified" if cited else "no_rule"), None
    method, key, sign, (a, b) = found
    unit = dict(
        id=hit.key,
        day=doc["day"],
        ref=doc["ref"],
        document=digest(doc),
        hash=digest(doc["body"][a:b]),
        span=[a, b],
        binding=digest([method, key, sign]),
        sections={k: v.stamp if v else None for k, v in items.items()},
    )
    return "eligible", Rule(method, key, sign, (unit, *units), True)


def support(rule, leaf):
    if rule.method == "warrant_scope":
        if applies(leaf, rule.key):
            return rule.sign == leaf.sign
    elif rule.method == "consent_window":
        before = time_match(leaf, rule.key)
        if before is not None:
            expected = rule.sign if before else not rule.sign
            return expected == leaf.sign
    else:
        return match(rule, leaf)


def additions(rules, leaf):
    for rule in rules:
        if rule:
            truth = support(rule, leaf)
            if truth is not None:
                yield truth, rule.units, rule.method


class Reader(Base):
    def evaluate(self, q):
        original = super().evaluate(q)
        state, f, rows, _ = original
        if not self.scoped or state not in ("proved", "missing"):
            return original
        rules = [inspect(self.index, h)[1] for h in self.index.discover(q)[1]]
        if not any(rules):
            return original
        final = [
            merge(row, additions(rules, leaf), True)
            for row, leaf in zip(rows, f.effects, strict=True)
        ]
        for reason in ("conflict", "restriction", "missing"):
            if any(row[0] == reason for row in final):
                return reason, f, final, None
        return "proved", f, final, combine(q, f, final)


class Matcher(Previous):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.alignment = Reader(self, True)

    def report(self, q, old):
        _, f, rows, path = self.alignment.evaluate(q)
        hits = self.discover(q)[1] if f else ()
        checks = [inspect(self, h)[0] for h in hits]
        methods = {m for row in rows for m in row[3]} if path else set()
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
                    raise ValueError("changed scope")
                controls += 1
        return record(old, hits, checks, methods, controls)
