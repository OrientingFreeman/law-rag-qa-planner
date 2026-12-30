"""Mechanical controls on dated statute text only. No development exam claims or labels."""

from collections import Counter
from pathlib import Path
import argparse
import re

from .run_rules186 import digest, persist, load_cache, LAW_PIN
from law_rag.reasoning.exam_claims import ROLES
from law_rag.reasoning.joint_relations import compare, Relations, CLOSED
from law_rag.reasoning.joint_atoms import split
from law_rag.reasoning.exam_modality import standard
from law_rag.reasoning.rule_graph import Authorities

ENDINGS = {
    "할 수 있다.": ("하는 것이 허용된다.", "할 수 없다."),
    "할 수 없다.": ("하는 것이 금지된다.", "할 수 있다."),
    "하여야 한다.": ("할 의무가 있다.", "할 의무가 없다."),
}


def probe(laws, day):
    graph = Authorities(day, laws, {}, {}, {})
    engine = Relations(graph)
    counts = Counter()
    variants = []
    trace = []
    for k, u in engine.units.items():
        m = re.match(rf"^({ROLES})[은는] ", u.text)
        if not m or CLOSED.search(standard(u.text)):
            continue
        for suffix, (alias, opposite) in ENDINGS.items():
            if not u.text.endswith(suffix):
                continue
            stem = u.text[: -len(suffix)]
            changed = ("법원은 " if m[1] != "법원" else "검사는 ") + u.text[m.end() :]
            tests = [stem + alias, stem + opposite, changed]
            results = [compare(u.text, x) for x in tests]
            trace.append([k, [digest(t) for t in tests], results])
            counts["sources"] += 1
            counts["alias"] += results[0] in ("equivalent", "identical")
            counts["opposite"] += results[1] == "contradicts"
            counts["role_leak"] += results[2] in (
                "equivalent",
                "identical",
                "entails",
                "contradicts",
            )
            variants.append((k, u.text, stem + opposite))
    # Construct two independent, unrelated statements; the first is reversed.
    # An unsupported second statement must prevent even a negative conclusion.
    for (k, _, rev), (j, text, _) in zip(variants[::2], variants[1::2]):
        pair = rev + " 그리고 " + text
        missing = rev + " 그리고 검사는 미등록가상자료를 제출해야 한다."
        if not split(pair) or not split(missing):
            continue
        paths, _ = engine.prove(pair)
        leak, _ = engine.prove(missing)
        counts["pairs"] += 1
        counts["both_located"] += bool(
            paths and not paths[0]["truth"] and {k, j} <= set(paths[0]["ids"])
        )
        counts["partial_leak"] += bool(leak)
        trace.append([k, j, digest(paths), digest(leak)])
    return dict(day=day, controls=dict(counts), trace=digest(trace), laws=LAW_PIN)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    r = probe(load_cache(a.folder / "laws", LAW_PIN), "2020-09-26")
    print(r)
    persist(a.out / "controls190", r)
