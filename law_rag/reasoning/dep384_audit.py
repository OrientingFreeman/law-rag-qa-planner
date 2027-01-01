"""379. Attribute failures after inference, retaining overlapping syntax markers."""

from collections import Counter
import re
from .atom378_syntax import classify
from .match366_frame import surface


def blockers(text):
    s = surface(text)
    _, marks = classify(text)
    if not marks:
        return ("unbalanced",)
    flags = {
        "quoted_or_cited": bool(re.search(r"[“‘]|제\d+조", s)),
        "named_scenario": bool(marks["participants"]),
        "reference": bool(marks["references"]),
        "multiple_guards": marks["conditions"] > 1,
        "restriction": bool(marks["restriction"]),
        "joined_predicates": bool(marks["joins"]),
        "temporal": bool(
            re.search("이후|경과|시점|이전|즉시|전후|시마다|다음|직후|기한", s)
        ),
        "nominal_or_passive": bool(
            re.search("되는|된경우|허용|의무|효력|해당|인정|위법|위배|책임|필요", s)
        ),
        "alternatives": bool(re.search("또는|거나|및|이나", s)),
    }
    return tuple(k for k, v in flags.items() if v) or ("other",)


def summarize(rows):
    if len({r["claim"] for r in rows}) != len(rows):
        raise ValueError("duplicate proposition")
    group = [r for r in rows if r["target"]]
    return dict(
        claims=len(rows),
        target=len(group),
        primary=Counter(r["markers"][0] for r in group),
        markers=Counter(k for r in group for k in r["markers"]),
        target_states=Counter(r["state"] for r in group),
        states=Counter(r["state"] for r in rows),
        target_roles=Counter(k for r in group for k in r["roles"]),
        events=sum(r["events"] for r in group),
        formalized=sum(r["formula"] for r in group),
        controls=Counter(k for r in rows for k in r["controls"]),
    )
