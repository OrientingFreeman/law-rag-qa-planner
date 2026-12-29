"""Boolean constraints and calibrated soft votes are evaluated separately."""

import re
from .exam_composite import split, Split, LETTERS
from .exam_independent import truth


def layout_for(row):
    layout = split(row)
    if layout.patterns or layout.kind == "unparsed":
        return layout
    # Admit alternate count/group wordings only after every label has been parsed.
    question, _, tail = row[0].partition("?")
    head = re.sub(r"\s+", "", question)
    m = re.search(
        r"(옳지않은|틀린|옳은|맞는)것(만을?모두고른것은|만을?고르면|을모두고르면|의개수는|은몇개인가|은모두몇개인가)$",
        head,
    )
    if not m or layout.labels == tuple("ABCD"):
        return layout
    labels = layout.labels
    first = re.search(r"(?:[ㄱ-ㅎ][.)]|[甲乙丙丁戊己庚辛壬癸]\s*[-:–—])", tail)
    if not first or re.sub(
        r"\s+|<보기>|\(다툼이 (?:있는 경우|있으면) 판례에 의함\)", "", tail[: first.start()]
    ):
        return layout
    positive = m[1] in ("옳은", "맞는")
    count = "개" in m[2]
    patterns = []
    for raw in row[1:]:
        if count:
            n = re.fullmatch(r"\s*(\d+)\s*개\s*", raw)
            if not n or int(n[1]) > len(labels):
                return layout
            patterns.append(int(n[1]) if positive else len(labels) - int(n[1]))
        else:
            marked = re.split(r"[,ㆍ·\s]+", raw.strip())
            if len(marked) != len(set(marked)) or not set(marked) <= set(labels):
                return layout
            patterns.append(tuple((l in marked) == positive for l in labels))
    if len(set(patterns)) != 4:
        return layout
    return Split("count" if count else "group", labels, layout.claims, tuple(patterns))


def constrain(layout, checks, relative=False):
    if tuple(c["label"] for c in checks) != layout.labels:
        raise ValueError("changed proposition order")
    votes = [truth(c) for c in checks]
    known = sum(x is not None for x in votes)
    conflict = any(c["state"] == "CONFLICT" for c in checks)
    feasible = layout.feasible(votes) if layout.patterns and not relative else list(range(1, 5))
    conflict = conflict or not feasible
    return dict(
        known=known,
        conflict=conflict,
        feasible=[] if conflict else feasible,
        rule_choice=feasible[0] if len(feasible) == 1 and known >= 2 and not conflict else None,
    )
