"""Boolean constraints and calibrated soft votes are evaluated separately."""

import re
from .exam_composite import split, Split
from .exam_independent import truth


def shared_case(stem):
    raw = stem.partition("?")[2]
    prefix = re.split(
        r"(?<!\S)(?:[ㄱ-ㅎ][.)]|(?:피고인\s*)?[甲乙丙丁戊己庚辛壬癸]\s*[-:–—])", raw, 1
    )[0]
    return (
        re.sub(r"^\s*(?:\(다툼이 (?:있는 경우|있으면) 판례에 의함\))?\s*", "", prefix)
        .removesuffix(" ")
        .removesuffix("<보기>")
        .strip()
    )


def category(stem):
    m = re.fullmatch(
        r"(.{2,90}?)이?\s*되는\s*것\s*\(○\)과\s*그렇지\s*않은\s*것\s*\(×\)을\s*바르게\s*연결한\s*것은",
        stem.partition("?")[0].strip(),
    )
    return m[1] if m else ""


def binary_subject(stem, body):
    topic = category(stem)
    condition = shared_case(stem)
    if topic:
        body = f"‘{body}’은 {topic}이 되는 경우이다."
    return f"공통 사실관계: {condition}\n판단할 진술: {body}" if condition else body


def layout_for(row):
    layout = split(row)
    # Some published matrices append a complete column heading to the last
    # sentence. Strip only the entire ordered heading after terminal punctuation.
    if layout.labels != tuple("ABCD") and all(re.fullmatch(r"[○× /,]+", x) for x in row[1:]):
        columns = r"\s+".join(re.escape(k) for k in layout.labels)
        clean = re.sub(r"(?<=[.。])\s+" + columns + r"\s*$", "", layout.claims[-1])
        layout = Split(layout.kind, layout.labels, (*layout.claims[:-1], clean), layout.patterns)
    if layout.patterns or layout.kind == "unparsed":
        return layout
    # Admit alternate count/group wordings only after every label has been parsed.
    question, _, tail = row[0].partition("?")
    head = re.sub(r"\s+", "", question)
    if category(row[0]) and layout.labels != tuple("ABCD"):
        matrix = [re.sub(r"[ /,]", "", raw) for raw in row[1:]]
        if len(set(matrix)) == 4 and all(
            len(x) == len(layout.labels) and set(x) <= {"○", "×"} for x in matrix
        ):
            return Split(
                "matrix",
                layout.labels,
                layout.claims,
                tuple(tuple(m == "○" for m in x) for x in matrix),
            )
    m = re.search(
        r"(옳지않은|틀린|옳은|맞는)것(만을?모두고른것은|만을?모두고르면|만을?고르면|을모두고르면|의개수는|은몇개인가|은모두몇개인가)$",
        head,
    )
    if not m or layout.labels == tuple("ABCD"):
        return layout
    labels = layout.labels
    first = re.search(r"(?:[ㄱ-ㅎ][.)]|[甲乙丙丁戊己庚辛壬癸]\s*[-:–—])", tail)
    if not first or (shared_case(row[0]) and not tail[: first.start()].strip().endswith("<보기>")):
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


from math import exp, log, isfinite
from collections import Counter


def chance(delta, bias, temperature):
    if not all(isfinite(x) for x in (delta, bias, temperature)) or temperature <= 0:
        raise ValueError("invalid probability input")
    return 1 / (1 + exp(-max(-25, min(25, (delta - bias) / temperature))))


def fit(samples):
    counts = Counter(y for x, y in samples)
    if not counts[True] or not counts[False]:
        raise ValueError("both outcomes required")

    def loss(b, t):
        return sum(
            -log(chance(x, b, t) if y else 1 - chance(x, b, t)) / (2 * counts[y])
            for x, y in samples
        )

    cost, b, t = min(
        (loss(b, t), b, t) for b in (0, 0.5, -0.5, 1, -1, 2, -2) for t in (1, 1.5, 2, 3, 4)
    )
    return dict(bias=b, temperature=t, balanced_loss=round(cost, 6))


def enumerate_mass(layout, checks, deltas, calibration):
    if not layout.patterns or len(deltas) != len(checks) or len(deltas) != len(layout.claims):
        raise ValueError("missing votes")
    # Temper logits from a shared authority, so repeated passages do not supply independent votes.
    counts = Counter(c["source"] for c in checks if c["source"] and truth(c) is None)
    ps = []
    for c, x in zip(checks, deltas, strict=True):
        if c["state"] == "CONFLICT":
            raise ValueError("conflicting votes")
        v = truth(c)
        if v is not None:
            ps.append(float(v))
        else:
            ps.append(
                chance(
                    x, calibration["bias"], calibration["temperature"] * max(1, counts[c["source"]])
                )
            )
    if layout.kind == "count":
        # Poisson binomial distribution, including deterministic votes.
        mass = [1.0]
        for p in ps:
            mass = [a * (1 - p) + b * p for a, b in zip(mass + [0], [0] + mass)]
        weights = [mass[k] for k in layout.patterns]
    else:
        from math import prod

        weights = [
            prod(p if t else 1 - p for p, t in zip(ps, row, strict=True)) for row in layout.patterns
        ]
    if not sum(weights):
        raise ValueError("no consistent choice")
    return ps, [w / sum(weights) for w in weights]
