"""Dated law/case links. A reference alone does not establish an overruling."""

from collections import defaultdict, Counter
from dataclasses import dataclass, asdict
import re, json
from .exam_precedent_sources import load_cases
from .exam_doctrine import reasons, article_refs
from .exam_live import digest
from .exam_scope import shape, comparison


def metadata(folder):
    return (
        load_cases(folder / "cases")
        | load_cases(folder / "supplement", supplement=True)
        | load_cases(folder / "extra", expansion=True)
    )


@dataclass(frozen=True, order=True)
class Link:
    source: str
    target: str
    relation: str
    locator: str


class Lineage:
    def __init__(self, index, docs):
        self.index = index
        self.edges = set()
        self.hold = set()
        self.plenary = set()
        self.observations = []
        self.missing = Counter()
        self.groups = defaultdict(list)
        self.out = defaultdict(set)
        seen = set()
        for k, rows in index.entries.items():
            u = index.units[k]
            if not u.case:
                continue
            for e in rows:
                s = e.span
                for ref in s.citations:
                    self.cite(u, ref, "mentions", s.fingerprint)
                self.law(u, s.laws, s.fingerprint)
                if s.kind == "principle":
                    t = index.verify(k, e)
                    f = shape(t)
                    if f and len(f.root) >= 12 and f.effect != "literal":
                        self.groups[digest(f.root)].append((k, f, s.fingerprint))
                if re.search("범위에 한하여|적용되지 않|한정하여|제외되는", s.resolve(u)):
                    self.edges.add(Link(k, u.ref, "scope_review", s.fingerprint))
            doc = docs.get(u.source)
            if not doc or u.source in seen:
                continue
            if (doc["day"], doc["docket"]) != (u.day, u.ref):
                raise ValueError("inconsistent docket")
            seen.add(u.source)
            if "전원합의체" in doc["court"]:
                self.plenary.add(u.ref)
            self.observations.extend(dict(reason, opinion=u.source) for reason in reasons(doc))
            self.law(u, article_refs(doc.get("articles", "")), digest(doc.get("articles", "")))
            for link in doc.get("citations", []):
                ref = link["docket"]
                if link["change_review"]:
                    self.hold.update(index.by_ref.get(ref, ()))
                    self.edges.add(Link(u.source, ref, "change_review", digest(link)))
                else:
                    self.cite(u, ref, "cites", digest(link))
        for group in self.groups.values():
            for i, (k, a, h) in enumerate(group):
                for m, b, g in group[:i]:
                    v = comparison(a, b)
                    w = comparison(b, a)
                    if v is False or w is False:
                        self.hold.update((k, m))
                        self.edges.add(Link(k, m, "opposed", digest([h, g])))
                    elif a == b and index.units[k].ref != index.units[m].ref:
                        self.edges.add(Link(k, m, "repeated", digest([h, g])))
        for edge in sorted(self.edges):
            self.out[edge.source].add(edge)

    def cite(self, u, ref, kind, loc):
        targets = [
            k
            for k in self.index.by_ref.get(ref, ())
            if self.index.units[k].case and self.index.units[k].day <= u.day and ref != u.ref
        ]
        if targets:
            self.edges.add(Link(u.source, ref, kind, loc))
        else:
            self.missing["citation"] += 1

    def law(self, u, refs, loc):
        for ref, p in refs:
            keys = [
                k
                for k in self.index.by_ref.get(ref, ())
                if k.startswith("cpa.") and (not p or k.endswith("." + p))
            ]
            if not keys:
                self.missing["statute"] += 1
            for k in keys:
                # A link to the exam-day article is a lookup, not identity across amendments.
                self.edges.add(Link(u.source, k, "statute_lookup", loc))

    def stats(self):
        ordered = [asdict(e) for e in sorted(self.edges)]
        return dict(
            relations=Counter(x["relation"] for x in ordered),
            plenary=len(self.plenary),
            reason_spans=len(self.observations),
            unresolved=self.missing,
            held=len(self.hold),
            changed=len(self.index.asof.engine.changed),
            fingerprint=digest([ordered, sorted(self.plenary), self.observations]),
        )

    def persist(self, db):
        with db:
            db.execute("CREATE TABLE links(source TEXT,target TEXT,relation TEXT,locator TEXT)")
            db.executemany(
                "INSERT INTO links VALUES (?,?,?,?)",
                [(e.source, e.target, e.relation, e.locator) for e in sorted(self.edges)],
            )
            db.execute("CREATE TABLE reasons(locator TEXT)")
            db.executemany(
                "INSERT INTO reasons VALUES (?)",
                [(json.dumps(r, sort_keys=True),) for r in self.observations],
            )
            db.execute("CREATE TABLE restrictions(unit TEXT, reason TEXT)")
            db.executemany(
                "INSERT INTO restrictions VALUES (?,?)",
                [(k, "hold") for k in sorted(self.hold)]
                + [(k, "plenary_docket") for k in sorted(self.plenary)],
            )
