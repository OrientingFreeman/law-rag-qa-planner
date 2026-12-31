"""248. Paired perturbations of full claims. Hold retrieval fixed, re-run proof search."""

from collections import Counter, defaultdict
from types import SimpleNamespace

from .exam_live import digest
from .subsumption_engine import CATALOG
from .subsumption_match import EQUIVALENTS, VARIANTS, readings

# Probe-only paraphrases, kept out of both the matcher and the retriever.
OTHER = {
    "피고인이": "피고인자신이",
    "단독으로": "스스로단독으로",
    "경우에는": "경우라면",
    "그후": "그뒤",
    "이루어진": "이뤄진",
    "공판절차에서": "공판절차내에서",
    "증거능력이없다": "증거능력을인정할수없다",
}
CHANGES = {
    "role": {"피고인": "고소인", "검사": "판사", "변호인": "참고인", "피해자": "피의자"},
    "time": {"6개월": "5개월", "10년": "11년", "판결선고전": "판결선고후", "항소심": "상고심"},
    "condition": {
        "성년이": "미성년이",
        "자발적인": "강제적인",
        "동의한": "거부한",
        "정당한": "부당한",
    },
}


def ending(pattern):
    first = pattern.split("|")[0]
    if first.startswith("@"):
        return VARIANTS[first.strip("@")][0]
    return first


def variants(raw, path):
    s = readings(raw)
    a = path["assertion"]
    schema = next(c for c in CATALOG if c.relation == path["method"])
    stem = s[: a["effect"][0]]
    flip = ending(schema.negative if a["positive"] else schema.positive)
    yield "effect", stem + flip, not path["truth"]
    for _, (i, j), _ in a["slots"]:
        yield "drop", s[:i] + s[j:], None
    for src, alts in EQUIVALENTS.items():
        if src in stem:
            yield "known", s.replace(src, alts[0], 1), path["truth"]
    for src, target in OTHER.items():
        if src in s:
            yield "alternate", s.replace(src, target, 1), path["truth"]
    for kind, changes in CHANGES.items():
        for src, target in changes.items():
            if src in stem and not (src == "성년이" and "미성년" in stem):
                yield kind, s.replace(src, target, 1), None


def probes(engine, entries):
    stats = defaultdict(Counter)
    records = []
    for raw, keys, path in entries:
        seen = set()
        for kind, text, want in variants(raw, path):
            if text in seen or text == readings(raw):
                continue
            seen.add(text)
            paths, _ = engine.review(SimpleNamespace(text=text), keys)
            got = paths[0]["truth"] if paths else None
            state = "pass" if got is want else ("abstain" if got is None else "unexpected")
            stats[kind][state] += 1
            records.append((digest(raw), kind, digest(text), want, got, digest(paths)))
    return dict(seeds=len(entries), pairs=len(records), by_kind=dict(stats), trace=digest(records))
