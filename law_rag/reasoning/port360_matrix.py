"""358. Bind circled exhibits to their own factual scene, never to the answer grid."""

from dataclasses import replace
import re
from .port360_tasks import Task, QUALIFIER, task

MARKS = "㉠㉡㉢㉣㉤㉥㉦㉧㉨㉩"
RANGE = re.compile(
    r"다음중㉠[~∼]([㉡-㉩])에대해증거능력이있는것\(○\)과없는것\(×\)을순서대로바르게나열한것은"
)
EXHIBIT = re.compile(
    r"([㉠-㉩])\s*([가-힣甲乙丙丁0-9·]+(?:\s+[가-힣甲乙丙丁0-9·]+){0,5}?)\s+(?=(?:에|를|을|이|가|은|는|의|로|으로)(?:\s|[.,]))"
)


def parse(row):
    original = task(row)
    head, _, tail = row[0].partition("?")
    match = RANGE.fullmatch("".join(head.split()))
    if not match:
        return original
    labels = tuple(MARKS[: MARKS.index(match[1]) + 1])
    tail = re.sub("^" + QUALIFIER, "", tail.strip(), count=1)
    tail = re.sub(r"\s+" + r"\s+".join(labels) + r"\s*$", "", tail)
    cases = re.split(r"(?:^|\s)○\s+", tail)
    if cases[0] or len(cases) < 2:
        raise ValueError("ambiguous exhibit boundaries")
    seen = []
    claims = []
    contexts = []
    for scene in cases[1:]:
        exhibits = list(EXHIBIT.finditer(scene))
        if not exhibits or re.findall("[㉠-㉩]", scene) != [m[1] for m in exhibits]:
            raise ValueError("unbound exhibit")
        for m in exhibits:
            # The marked phrase is a factual mention. Strip every column marker.
            context = re.sub("[㉠-㉩]", "", scene).strip()
            if context.count(m[2]) != 1:
                raise ValueError("ambiguous exhibit")
            seen.append(m[1])
            claims.append(m[2])
            contexts.append(context)
    if tuple(seen) != labels:
        raise ValueError("missing or repeated exhibit")
    patterns = []
    for option in row[1:]:
        cells = re.split(r"\s*/\s*|\s+", option.strip())
        if len(cells) != len(labels) or set(cells) - {"○", "×"}:
            raise ValueError("bad grid")
        patterns.append(tuple(v == "○" for v in cells))
    if len(patterns) != 4 or len(set(patterns)) != 4:
        raise ValueError("nonunique grid")
    return Task(
        replace(
            original.layout,
            kind="matrix",
            labels=labels,
            claims=tuple(claims),
            patterns=tuple(patterns),
        ),
        "exhibit",
        "증거능력이 있다",
        tuple(contexts),
    )
