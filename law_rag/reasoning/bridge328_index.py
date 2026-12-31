"""327. Match whole licensed propositions. A missing item has no polarity."""

from collections import Counter, defaultdict
from .syntax322_index import (
    StandardIndex,
    Source,
    Query,
    usable,
    validate,
    proof,
    digest,
)
from .syntax322_korean import particle
from .bridge328_template import members, template


def current(laws, family, day):
    versions = [v for v in laws.get(family, ()) if v.day <= day]
    if not versions:
        return
    latest = max(v.day for v in versions)
    ties = [v for v in versions if v.day == latest]
    first = min(ties, key=lambda v: v.source)
    if any(v.partial or v.rows != first.rows for v in ties):
        return
    return first


def statute(v, key):
    row = v.rows.get(key)
    if usable(row):
        return dict(
            id=v.law + "." + key, day=v.day, source=v.source, hash=digest(row["text"])
        )


def projections(raw):
    for head, tail, binding in members(raw):
        prefix = head + tail + particle(tail, "이", "가")
        for ref in ("이를", ""):
            for ending in ("하여야한다", "해야한다", "할의무가있다"):
                yield prefix + ref + ending, binding


class Bridge(StandardIndex):
    def __init__(self, linked, restored, laws, reverse=False):
        if linked.book is not restored.book:
            raise ValueError("mixed cutoffs")
        super().__init__(linked, reverse)
        # The legacy canonical index stays frozen. Route the new court rules
        # through Aligned.prove as well, retaining its compound and dispute vetoes.
        self.linked = restored
        self.laws = laws
        self.extra = defaultdict(list)
        self.stats = Counter()
        b = self.book
        for key, row in sorted(b.current["rows"].items(), reverse=reverse):
            if not key.startswith("cpa.") or not usable(row):
                continue
            unit = b.law(key[4:], r".+")
            if unit and unit["hash"] == digest(row["text"]):
                self.insert(row["text"], [unit], "law")
        for family in ("rules", "jury"):
            v = current(laws, family, b.day)
            if v:
                for key, row in sorted(v.rows.items(), reverse=reverse):
                    unit = statute(v, key)
                    if unit:
                        self.insert(row["text"], [unit], family)
        for group in restored.index.values():
            for p, r, units in group:
                if p.tail:
                    continue
                raw = b.tl.docs[r.key]["body"][r.start : r.end]
                if digest(raw) != r.raw_hash:
                    raise ValueError("changed holding")
                self.insert(raw, units, "holding")
        for group in self.extra.values():
            group.sort(key=lambda pair: pair[0].stamp)
        self.manifest = digest(
            [
                self.manifest,
                restored.manifest,
                sorted(e.stamp for g in self.extra.values() for e, _ in g),
            ]
        )

    def insert(self, raw, units, kind):
        readings = [(raw, None)]
        if kind != "holding":
            readings.extend(projections(raw))
        seen = set()
        for text, member in readings:
            view, state = template(Query(text, self.book.day))
            self.stats[("member" if member else kind) + "_" + state] += 1
            if not view or (view.key, view.sign) in seen:
                continue
            seen.add((view.key, view.sign))
            stamp = digest([raw, view.trace(), units])
            self.extra[view.key].append((Source(raw, view, units, stamp), member))

    def verify(self, entry, member):
        self.validate_source(entry)
        unit = entry.units[0]
        family, _, key = unit["id"].partition(".")
        if family in ("rules", "jury"):
            v = current(self.laws, family, self.book.day)
            if not v or statute(v, key) != unit or digest(entry.raw) != unit["hash"]:
                raise ValueError("changed edition")
        if member and (entry.reading.raw, member) not in projections(entry.raw):
            raise ValueError("unbound list member")

    def bridge(self, q):
        if q.day != self.book.day or not q.text.strip():
            raise ValueError("invalid query")
        v, state = template(q)
        if not v:
            return [], state
        paths = []
        for entry, member in self.extra.get(v.key, ()):
            if member and not v.sign:
                continue
            self.verify(entry, member)
            p = proof(
                q.text,
                "guarded_rule",
                v.sign == entry.reading.sign,
                entry.units,
                request=q.key,
                claim=v.trace(),
                authority=entry.reading.trace(),
                member=member,
                binding=entry.stamp,
            )
            validate(q, p)
            paths.append(p)
        if not paths:
            return [], state + "_miss"
        return paths, "conflict" if len({p["truth"] for p in paths}) > 1 else "matched"

    def compare(self, q):
        old, why = super().compare(q)
        paths, state = self.bridge(q)
        return old + paths, state if paths else why
