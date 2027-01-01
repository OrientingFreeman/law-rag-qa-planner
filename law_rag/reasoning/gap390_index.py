"""389. Admit new candidates only via the existing complete-proof contract."""

from dataclasses import replace
from .dep384_logic import compile_text, digest
from .dep384_index import Matcher as Previous
from .dep384_sources import combine
from .gap390_scope import authority
from .gap390_retrieve import Sections
from .gap390_screen import inspect
from .gap390_audit import diagnostic


def merge(row, additions, scoped):
    state, value, units, methods = row
    if state in ("conflict", "restriction"):
        return row
    signs = {value} if state == "bound" else set()
    refs = {digest(u): u for u in units}
    modes = set(methods)
    for truth, extra, label in additions:
        if not scoped and label == "special_scope":
            continue
        if type(truth) is not bool or not extra:
            raise ValueError("invalid addition")
        signs.add(truth)
        modes.add(label)
        refs.update((digest(u), u) for u in extra)
    if not signs:
        return row
    if len(signs) != 1:
        return "conflict", None, (), ()
    return (
        "bound",
        signs.pop(),
        tuple(refs[k] for k in sorted(refs)),
        tuple(sorted(modes)),
    )


class Alignment:
    def __init__(self, index, scoped):
        self.index = index
        self.scoped = scoped

    def evaluate(self, q):
        idx = self.index
        if q.day != idx.book.day or not q.text.strip():
            raise ValueError("invalid proposition")
        if q.hold or q.context or q.topic or q.goal:
            return "scope", None, [], None
        f = compile_text(q.text)
        if not f:
            return "unsupported", None, [], None
        pool, hits = idx.discover(q)
        cases = []
        for key in sorted(pool.union(h.key for h in hits)):
            if key.startswith("p"):
                for reading, units in idx.semantic.court.inspect(key)[2]:
                    cases.extend((leaf, units) for leaf in reading.effects)
        rows = [
            merge(idx.semantic.lookup(leaf, cases), authority(idx, leaf), self.scoped)
            for leaf in f.effects
        ]
        for reason in ("conflict", "restriction", "missing"):
            if any(row[0] == reason for row in rows):
                return reason, f, rows, None
        return "proved", f, rows, combine(q, f, rows)


class Matcher(Previous):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.sections = Sections(self)
        self.discoveries = {}
        self.alignment = Alignment(self, True)
        self.general = Alignment(self, False)

    def discover(self, q):
        if q not in self.discoveries:
            pool = frozenset(dict(self.ranker.rank(q))) | frozenset(
                self.candidates[q][1]
            )
            self.discoveries[q] = (pool, self.sections.rank(q.text, pool))
        return self.discoveries[q]

    def report(self, q, old):
        _, f, rows, path = self.alignment.evaluate(q)
        hits = self.discover(q)[1] if f else ()
        methods = sorted({m for row in rows for m in row[3]}) if path else []
        controls = 0
        if path:
            for other in (
                replace(q, context="다른 사건"),
                replace(q, text="다만, " + q.text),
                replace(q, text="오직 " + q.text),
                replace(q, text="“" + q.text + "”"),
            ):
                if self.alignment.evaluate(other)[-1]:
                    raise ValueError("accepted changed scope")
                controls += 1
        return diagnostic(
            old, hits, inspect(self, hits) if hits else [], methods, controls
        )
