"""625–628. Rebuild standard, structured and routed statute readers on one dated snapshot."""

import re
from types import SimpleNamespace
from collections import defaultdict
from .bridge328_index import Bridge
from .route372_scope import readings, parse
from .match366_index import derive
from .match366_language import parse as complete
from .match366_sources import statute
from .scope338_logic import conjunction
from .statute624 import Statutes, digest, validate
from .meaning618 import Reader as Prior, project


class Reader(Prior):
    stage = 630

    def __init__(self, docs):
        super().__init__(docs)
        self.cache = {}

    def rank(self, q):
        # Only the immutable hit order is shared. Recompute votes and proofs.
        if q not in self.cache:
            self.cache[q] = tuple(super().rank(q))
        return list(self.cache[q])

    def supports_context(self, q):
        return project(q)[1] == "event"


class Book:
    def __init__(self, db):
        self.db = db
        self.day = db.day
        self.current = {
            "rows": {k: r for k, (r, t) in db.laws.items() if k.startswith("cpa.")}
        }

    def law(self, key, pattern):
        item = self.db.laws.get("cpa." + key)
        if not item:
            return
        row, t = item
        if t["day"] > self.day or digest(row["text"]) != t["hash"]:
            raise ValueError("changed law")
        if not row.get("caution") and re.search(pattern, row["text"]):
            u = dict(t)
            # StandardIndex reserves 'document' for judicial holdings.
            u["edition_hash"] = u.pop("document")
            return u


class Rebuilt:
    """Recover the statutory arms independently of historical prediction packets."""

    def __init__(self, db):
        self.direct = Statutes(db)
        self.book = Book(db)
        self.laws = {}
        for family in ("rules", "jury"):
            rows = {}
            sources = set()
            for k, (row, t) in db.laws.items():
                if k.startswith(family + "."):
                    rows[k.split(".", 1)[1]] = row
                    sources.add((t["day"], t["source"]))
            if len(sources) != 1:
                raise ValueError("mixed or missing edition")
            day, source = sources.pop()
            self.laws[family] = [
                SimpleNamespace(
                    rows=rows, day=day, source=source, partial=False, law=family
                )
            ]
        # No legacy court links are invented. The separate Series 564 and
        # direct court readers remain responsible for all court decisions.
        statutes = SimpleNamespace(
            book=self.book, index={}, manifest=digest(self.book.current)
        )
        self.standard = Bridge(statutes, statutes, self.laws)
        self.routed = []
        self.frames = defaultdict(list)
        for k in sorted(db.laws):
            self.routed.extend(readings(self, k))
            if k.startswith("cpa."):
                for frame, units in statute(self.book, k, complete):
                    self.frames[frame.identity].append((frame, units))

    def paths(self, q):
        if q.hold or q.goal or q.context or q.topic:
            return
        yield from self.standard.compare(q)[0]
        if frame := complete(q.text):
            for other, units in self.frames.get(frame.identity, ()):
                if path := derive(q, frame, other, units):
                    yield path
        frame = parse(q.text)
        for rule in self.routed:
            if values := rule.sign(q.text, frame):
                parts = [("source_scope", True, rule.units)]
                parts.extend(
                    (f"effect_{i}", v, rule.units) for i, v in enumerate(values)
                )
                if p := conjunction(q, "routed_" + rule.kind, parts):
                    yield p

    def decide(self, q, primary, extra):
        c, log = self.direct.decide(q, primary, extra)
        if c["review"]:
            return c, log
        proofs = list(c["proofs"])
        for path in self.paths(q):
            validate(q, path)
            if path.get("request") != q.key:
                raise ValueError("detached historical proof")
            for u in path["trace"]:
                row, t = self.book.db.laws[u["id"]]
                if (
                    u["day"] != t["day"]
                    or u["hash"] != digest(row["text"])
                    or u["source"] != t["source"]
                ):
                    raise ValueError("changed provision")
            proofs.append(path)
        if not proofs:
            return c, log
        signs = {p["truth"] for p in proofs}
        if len(signs) > 1:
            return dict(c, review=True, state="CONFLICT", proofs=proofs), dict(
                stop="conflict"
            )
        return dict(c, state="TRUE" if True in signs else "FALSE", proofs=proofs), dict(
            stop="proved"
        )
