"""273. Check query isolation and project only complete independent decisions."""

from dataclasses import replace
import re

from .integrated274_core import Query
from .trial268_review import render


def isolated(stem, layout, data):
    q = Query.parse(stem, layout, data)
    # Keep the public task and shared facts (data.context), remove the choices.
    bare = re.split(r"(?<=\?)", stem, maxsplit=1)[0]
    masked = replace(
        layout,
        claims=("",) * len(layout.claims),
        labels=tuple(reversed(layout.labels)),
        patterns=tuple(reversed(layout.patterns)),
    )
    for alternative in (bare, bare + " ㄱ. 다수설 ㄴ. 가장 옳은 것은? 정답 ④"):
        if Query.parse(alternative, masked, data) != q:
            raise ValueError("sibling-dependent request")
    return q


def project(layout, checks):
    if len(checks) != len(layout.labels) or len({c["claim"] for c in checks}) != len(checks):
        raise ValueError("incomplete or repeated claim")
    answer = render(layout, checks)
    moved = replace(
        layout,
        labels=layout.labels[::-1],
        claims=layout.claims[::-1],
        patterns=tuple(p[::-1] if isinstance(p, tuple) else p for p in layout.patterns),
    )
    if render(moved, checks[::-1]) != answer:
        raise ValueError("sensitive to claim order")
    options = replace(layout, patterns=layout.patterns[::-1])
    expected = None if answer is None else len(layout.patterns) + 1 - answer
    if render(options, checks) != expected:
        raise ValueError("sensitive to option number")
    # A correct-looking truth vector without even one justification is unusable.
    for i, check in enumerate(checks):
        masked = list(checks)
        masked[i] = dict(check, proofs=[])
        if render(layout, masked) is not None:
            raise ValueError("accepted missing proof")
    return answer
