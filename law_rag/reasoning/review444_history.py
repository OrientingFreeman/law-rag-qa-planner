"""440. Preserve the literal reference and record the historical inference separately."""

from .bridge328_index import current
from .effect438_forms import surface
from .effect438_remedy import lookup, OBJECTION, TEXT, WHEN_RULE
from .route372_scope import statute, clean
from .match366_frame import digest


def lineage(idx, pointer, before, after, clause, expected):
    family = "rules"
    versions = [v for v in idx.laws.get(family, ()) if v.day <= idx.book.day]
    history = []
    moved = None
    for date in sorted({v.day for v in versions}):
        v = current(idx.laws, family, date)
        if not v or v.law != family:
            return
        row = v.rows.get(pointer)
        if not clean(row) or surface(row["text"]) != clause:
            return
        matches = [k for k, r in v.rows.items() if surface(r["text"]) == expected]
        if len(matches) != 1 or not clean(v.rows[matches[0]]):
            return
        key = matches[0]
        if key == before and not moved and after not in v.rows:
            pass
        elif key == after and history and clean(v.rows.get(before)):
            # The old number must no longer regulate objections.
            if "이의신청" in surface(v.rows[before]["text"]):
                return
            moved = moved or date
        else:
            return
        history.append(
            (
                date,
                v.source,
                key,
                digest(row["text"]),
                digest(v.rows[key]["text"]),
                digest(v.rows[before]["text"]),
            )
        )
    if moved:
        return dict(
            pointer=pointer,
            original=before,
            successor=after,
            from_day=history[0][0],
            moved=moved,
            through=history[-1][0],
            editions=len(history),
            chain=digest(history),
        )


def timing(idx, x):
    prior = lookup(idx, x)
    if (
        prior[0] != "cross_reference"
        or x.guard != "증거조사"
        or x.action != "immediate"
    ):
        return prior
    units = []
    for k, expected in (
        ("rules.137.0", None),
        ("rules.135-2.0", OBJECTION),
        ("cpa.296.1", TEXT["cpa.296.1"]),
    ):
        data = statute(idx, k)
        if not data:
            return prior
        row, u = data
        value = surface(row["text"])
        if u["day"] > idx.book.day or u["hash"] != digest(row["text"]):
            raise ValueError("citation drift")
        if expected is None:
            m = WHEN_RULE.fullmatch(value)
            if not m or m[1] != "135조":
                return prior
            movement = lineage(idx, "137.0", "135.0", "135-2.0", value, OBJECTION)
            if not movement:
                return prior
            u = dict(u, history=movement, limit="timing_only")
        elif value != expected:
            return prior
        units.append(dict(u, action=x.action))
    return "historical_reference", x.positive, tuple(units)
