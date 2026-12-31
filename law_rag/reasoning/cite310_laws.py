"""308. Dated law families and explicit, source-bound application relationships."""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date
import re

from .cite310_text import NAMES
from .exam_live import digest

FAMILIES = {
    "001671": "cpa",
    "005988": "rules",
    "010458": "jury",
    "001669": "summary",
    "000036": "communications",
}


@dataclass(frozen=True)
class Edition:
    law: str
    day: str
    source: str
    rows: dict
    partial: bool = False


def editions(history, laws, supplement):
    for v in history:
        yield Edition(
            "cpa",
            v["day"],
            v["id"],
            {k[4:]: r for k, r in v["rows"].items() if k.startswith("cpa.")},
        )
    for v in [*laws.values(), *supplement.values()]:
        family = FAMILIES.get(v["law"])
        if family == "cpa":
            continue
        if not family:
            raise ValueError("unknown pinned edition")
        rows = v["rows"]
        partial = isinstance(rows, list)
        if family == "communications":
            rows = {f"2.0.{i}": s for i, s in zip((3, 7), rows, strict=True)}
        elif family == "summary":
            rows = {"10.0": rows[0]}
        yield Edition(
            family,
            v["day"],
            v["id"],
            {k: dict(text=s) for k, s in rows.items()},
            partial,
        )


def library(editions, day):
    result = defaultdict(list)
    seen = set()
    for v in editions:
        if date.fromisoformat(v.day) > date.fromisoformat(day):
            continue
        if (
            not v.source
            or v.law not in NAMES.values()
            or (v.law, v.day, v.source) in seen
        ):
            raise ValueError("ambiguous edition identity")
        seen.add((v.law, v.day, v.source))
        result[v.law].append(v)
    for chain in result.values():
        chain.sort(key=lambda v: (v.day, v.source))
    return dict(result)


def application(link, raw):
    """Check every co-cited law. Do not infer precedence from the name of an act."""
    s = "".join(raw.split())
    if (
        re.search(
            "불구하고|우선(?:하여)?적용|특례(?!법)|준용|배제|적용하지|적용되지", s
        )
        and not link.body
    ):
        return
    if (
        re.search("불구하고|우선(?:하여)?적용|특례(?!법)", s)
        and len(set(link.units)) < 2
    ):
        return
    relations = []
    for b in link.body:
        rel = b.mention.relation
        if rel.startswith(("배제", "적용하지", "적용되지")):
            kind = "excluded"
        elif rel == "준용":
            kind = "mutatis_mutandis"
        elif rel in ("우선적용", "특례"):
            kind = "priority"
        else:
            kind = "cited" if rel == "citation" else "applied"
        relations.append((digest(b.unit.__dict__), kind, b.mention.raw_hash))
    return dict(
        relations=relations, laws=sorted({x.law for x in link.units}), scope=digest(raw)
    )
