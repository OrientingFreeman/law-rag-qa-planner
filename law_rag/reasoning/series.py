"""487–491. Bind a claim to dated evidence before projecting a single effect."""

import re
from dataclasses import dataclass, asdict
from importlib import import_module
from .match366_frame import surface, digest
from .compound_sources import Join
from .compound_tree import atom, both, either
from .integrated274_proof import validate
from .gen408_index import Union
from .issue486_index import Matcher as Base


def provision(idx, key):
    from .route372_scope import statute

    row = idx.book.current["rows"].get(key)
    if (
        row
        and key.startswith("cpa.")
        and row.get("items")
        and not row.get("transition")
        and not row.get("caution")
    ):
        return row, dict(
            id=key,
            day=idx.book.current["day"],
            source=idx.book.current["id"],
            hash=digest(row["text"]),
        )
    return statute(idx, key)


@dataclass(frozen=True)
class Law:
    key: str
    terms: tuple

    def bind(self, db):
        pair = db.laws.get(self.key)
        if not pair:
            return
        row, unit = pair
        raw = row["text"]
        if (
            any(row.get(k) for k in ("transition", "caution"))
            or unit["day"] > db.day
            or unit["id"] != self.key
            or digest(raw) != unit["hash"]
        ):
            return
        if all(t in surface(raw) for t in self.terms):
            return dict(unit, required=self.terms)


@dataclass(frozen=True)
class Court:
    key: str
    ref: str
    pin: str
    heading: str
    reasons: tuple

    def bind(self, db):
        d = db.case(self.key)
        if not d or d["day"] > db.day or d["ref"] != self.ref or digest(d) != self.pin:
            return
        if self.heading not in surface(d["issue"] + d["summary"]):
            return
        # One reviewed passage must contain the complete operative relation.
        start = 0
        for line in d["body"].splitlines(keepends=True):
            if all(term in surface(line) for term in self.reasons):
                return dict(
                    id=self.key,
                    day=d["day"],
                    document=self.pin,
                    ref=self.ref,
                    hash=digest(line),
                    span=[start, start + len(line)],
                    heading=self.heading,
                    required=self.reasons,
                )
            start += len(line)


@dataclass(frozen=True)
class Effect:
    name: str
    allowed: bool
    sources: tuple
    interpretation: str = ""


@dataclass(frozen=True)
class Rule:
    name: str
    premise: str
    affirmative: str
    negative: str
    effects: tuple
    start: str = "2014-01-01"
    end: str = "2020-12-31"
    connective: str = "and"

    def parse(self, s):
        found = re.fullmatch(
            "(?:"
            + self.premise
            + ")(?P<outcome>(?:"
            + self.affirmative
            + ")|(?:"
            + self.negative
            + "))",
            s,
        )
        if not found:
            return
        result = found["outcome"]
        pos, neg = (
            bool(re.fullmatch(pattern, result))
            for pattern in (self.affirmative, self.negative)
        )
        if pos == neg:
            raise ValueError("ambiguous polarity")
        return s[: found.start("outcome")], pos

    def prove(self, q, db, reading):
        if not self.start <= q.day <= self.end:
            return
        premise, positive = reading
        j = Join(q.text, q.day, "series_" + self.name)
        atoms = []
        if not self.effects or self.connective not in ("and", "or"):
            raise ValueError("missing effect")
        for e in self.effects:
            refs = tuple(s.bind(db) for s in e.sources)
            if not refs or not all(refs):
                return
            key = digest([asdict(e), premise, positive])
            j.add(
                key,
                e.allowed == positive,
                tuple(
                    dict(u, effect=e.name, interpretation=e.interpretation)
                    for u in refs
                ),
            )
            atoms.append(atom(key))
        if len(atoms) > 1 and not positive:
            # No implicit De Morgan conversion of a shared predicate.
            return
        join = both if self.connective == "and" else either
        (p,) = j.conclude(atoms[0] if len(atoms) == 1 else join(*atoms))
        if len(p["derivation"]["trace"]) != len(atoms):
            raise ValueError("lost leaf")
        p.update(reading=digest(asdict(self)), request=q.key, condition=digest(premise))
        validate(q, p)
        return p


def releases(stage):
    if stage < 492 or stage % 6:
        raise ValueError("invalid stage")
    return [
        import_module(f".series_{n}", __package__) for n in range(492, stage + 1, 6)
    ]


class Reader:
    def __init__(self, db, stage, strict=False):
        self.db = db
        self.rules = [
            r
            for m in releases(stage)
            for r in m.RULES
            if not strict or not any(e.interpretation for e in r.effects)
        ]
        if len({r.name for r in self.rules}) != len(self.rules):
            raise ValueError("duplicate rule")

    def evaluate(self, q):
        if self.db.day != q.day or not q.text.strip():
            raise ValueError("invalid scope")
        if q.hold or q.context or q.topic or q.goal:
            return "scope", None, [], None
        s = surface(q.text)
        matched = [(r, a) for r in self.rules if (a := r.parse(s))]
        if not matched:
            return "unsupported", None, [], None
        results = [r.prove(q, self.db, a) for r, a in matched]
        if not all(results):
            return "missing", None, [], None
        if len({p["truth"] for p in results}) != 1:
            return "conflict", None, [], None
        return "proved", None, [], min(results, key=digest)


class Matcher(Base):
    """Live reader with the same scope and conflict guards as stage 486."""

    def __init__(self, *args, stage=492, **kwargs):
        super().__init__(*args, **kwargs)
        from .ratio396_read import contested
        from .route372_scope import statute

        outer = self

        class Laws:
            def get(self, key):
                return provision(outer, key)

        class Live:
            day = outer.book.day
            laws = Laws()

            def case(self, key):
                d = outer.book.tl.docs.get(key)
                return d if d and not contested(d, outer, key) else None

        self.series = Reader(Live(), stage)
        self.alignment = Union(self.alignment, self.series)
        self.general = Union(self.general, Reader(Live(), stage, True))
