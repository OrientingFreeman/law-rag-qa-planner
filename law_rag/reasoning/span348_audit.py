"""345. Post-inference paragraph diagnostics for the fixed unresolved groups."""

import re
from .auto298_text import paragraphs
from .scope338_audit import profile, passages
from .link334_search import grams
from .link334_audit import sources
from .exam_live import digest
from .syntax322_korean import compact
from .syntax322_scope import outside, TOKEN, CUT


def clauses(raw):
    s = outside(compact(raw))
    if not s:
        return []
    cuts = [0] + [
        m.end()
        for m in TOKEN.finditer(s)
        if m.lastgroup in CUT | {"exception", "alternative"}
    ]
    return [digest(s[i:j]) for i, j in zip(cuts, cuts[1:] + [len(s)]) if j > i]


def units(index, key):
    doc = index.book.tl.docs.get(key)
    if doc:
        for p in paragraphs(doc):
            raw = doc["body"][p.start : p.end]
            if digest(raw) != p.fingerprint:
                raise ValueError("different reason text")
            role = p.kind
            if re.search(r"주장(?:한다|에|의|하였)|상고이유로", compact(raw)):
                role = "argument"
            yield role, raw, [p.start, p.end, p.fingerprint]
    else:
        for raw, stamp in passages(index, key):
            yield "statute", raw, stamp


def locate(index, q, key):
    words = grams(q.text)
    matches = []
    roles = set()
    for kind, raw, stamp in units(index, key):
        terms = grams(raw)
        overlap = len(words & terms)
        if overlap < 3:
            continue
        roles.add(kind)
        matches.append(
            (20000 * overlap // (len(words) + len(terms)), digest(stamp), kind, raw)
        )
    if not matches:
        return dict(role="no_span", key=digest(key))
    score, stamp, role, raw = max(matches)
    a, b = profile(q.text), profile(raw)
    return dict(
        key=digest(key),
        role=role,
        roles=sorted(roles),
        span=stamp,
        score=score,
        clauses=clauses(raw),
        differences=sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k)),
    )


def diagnose(index, q, row, check, wide, linked, mixed):
    if (
        row["query"] != q.key
        or row["claim"] != check["claim"]
        or row["wide"] != digest(wide)
        or row["linked"] != digest(linked)
        or row["rank"] != digest(mixed[:12])
        or len(mixed) != len(linked)
        or len(set(mixed)) != len(mixed)
        or len(mixed) > 24
    ):
        raise ValueError("changed comparison")
    if row["cohort"] not in ("partial", "all_retrieved") or row["licences"]:
        return
    refs = set(sources(check))
    if not refs:
        raise ValueError("missing reference")
    missing = refs - set(linked)
    absent = refs - index.search.catalog
    group = "outside" if absent else "inside" if missing else "complete"
    return dict(
        group=group,
        reference=digest(sorted(refs)),
        size=len(refs),
        clauses=clauses(q.text),
        spans=[locate(index, q, k) for k in sorted(refs)] if not missing else [],
        states=[index.supplement.status(k) for k in sorted(absent)],
        old=len(missing),
        new=len(refs - set(mixed)),
        lost=len((refs & set(linked)) - set(mixed)),
        recovered=len(missing & set(mixed)),
    )
