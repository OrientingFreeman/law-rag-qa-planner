"""A private SQLite index tied to an exact as-of snapshot. No question text or labels."""

from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from datetime import date
import json
import sqlite3
from .exam_doctrine import extract_unit, Span
from .exam_elements import elements, Elements
from .exam_live import digest


@dataclass(frozen=True)
class Entry:
    span: Span
    frame: Elements
    tier: str
    issue: str


def tier(u, span):
    if span.kind == "provision":
        return "statute" if not u.items else "list"
    if span.kind != "principle":
        return "context"
    return "checked" if u.status == "precedent_review" else "candidate"


class Doctrines:
    def __init__(self, asof):
        self.asof = asof
        self.units = {}
        self.by_ref = defaultdict(list)
        self.entries = defaultdict(list)
        self.day = asof.engine.day
        for k, u in sorted(asof.engine.sources.items()):
            if u.key != k or not u.day or date.fromisoformat(u.day) > date.fromisoformat(self.day):
                continue
            if u.case:
                if u.ref in asof.engine.changed or u.status not in (
                    "discovery",
                    "precedent_review",
                ):
                    continue
            elif u != asof.units.get(k):
                continue
            self.units[k] = u
            self.by_ref[u.ref].append(k)
            for span in extract_unit(u):
                self.entries[k].append(
                    Entry(span, elements(span.resolve(u)), tier(u, span), digest(u.title))
                )
        self.snapshot = digest(
            [
                self.day,
                sorted(asof.engine.changed),
                [(k, [e.span.fingerprint for e in v]) for k, v in self.entries.items()],
            ]
        )

    def verify(self, key, entry):
        u = self.units[key]
        if (
            self.asof.engine.sources.get(key) != u
            or self.day != self.asof.engine.day
            or (u.case and u.ref in self.asof.engine.changed)
            or (not u.case and self.asof.units.get(key) != u)
            or entry not in self.entries[key]
        ):
            raise ValueError("stale doctrine")
        return entry.span.resolve(u)

    def stats(self):
        return dict(
            units=len(self.units),
            cases=len({u.source for u in self.units.values() if u.case}),
            sections=Counter(e.span.kind for rows in self.entries.values() for e in rows),
            tiers=Counter(e.tier for rows in self.entries.values() for e in rows),
            snapshot=self.snapshot,
        )

    def persist(self, db: sqlite3.Connection):
        """Caller owns a fresh private database. The primary text stays in the source cache."""
        with db:
            db.execute("CREATE TABLE snapshot (day TEXT, fingerprint TEXT)")
            db.execute("INSERT INTO snapshot VALUES (?,?)", (self.day, self.snapshot))
            db.execute("""CREATE TABLE doctrines(
                unit TEXT, authority TEXT, issued TEXT, issue TEXT, section TEXT,
                start INTEGER, finish INTEGER, kind TEXT, tier TEXT, predicate TEXT,
                frame TEXT, conditions TEXT, conclusion TEXT, exceptions TEXT,
                statutes TEXT, citations TEXT, locator TEXT UNIQUE,
                PRIMARY KEY(unit,section,start))""")
            for k, rows in self.entries.items():
                u = self.units[k]
                for entry in rows:
                    self.verify(k, entry)
                    s = entry.span
                    f = entry.frame
                    db.execute(
                        "INSERT INTO doctrines VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (
                            k,
                            u.ref,
                            u.day,
                            entry.issue,
                            s.section,
                            s.start,
                            s.end,
                            s.kind,
                            entry.tier,
                            f.mode,
                            json.dumps(asdict(f), ensure_ascii=False),
                            s.condition,
                            s.conclusion,
                            json.dumps(s.exceptions, ensure_ascii=False),
                            json.dumps(s.laws),
                            json.dumps(s.citations, ensure_ascii=False),
                            digest([k, s.section, s.fingerprint]),
                        ),
                    )
            db.execute("CREATE INDEX doctrine_authority ON doctrines(authority,issued)")
            db.execute("CREATE INDEX doctrine_effect ON doctrines(predicate,tier)")
