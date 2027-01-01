"""426. Count unresolved scenes and co-occurring gaps without consulting keys."""

import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
from .run_scene426 import DAYS, digest, paper, projection_groups, span
from .score_scene426 import registered
from law_rag.reasoning.scene426_index import graph
from law_rag.reasoning.dep384_audit import blockers
from law_rag.reasoning.scene426_evidence import parse, barrier


def analyze(rows, run):
    if digest(rows) != run["paper"]:
        raise ValueError("different paper")
    groups = list(projection_groups(rows, DAYS[run["year"]]))
    queries = ((n, k, q) for n, (_, g) in enumerate(groups) for _, k, q in g)
    pending = Counter()
    gaps = defaultdict(set)
    improved = set()
    by_scene = Counter()
    unmet = Counter()
    patterns = Counter()
    stages = defaultdict(list)
    marks = Counter()
    checks = Counter()
    contexts = Counter()
    for (n, k, q), r, c in zip(
        queries, run["audit"], span.flatten(run["records"]["full"]), strict=True
    ):
        if (
            (n, k, q.key) != (r["group"], r["claim"], c["query"])
            or k != c["claim"]
            or r["pending"] != (c["state"] not in ("TRUE", "FALSE"))
            or any(r[a] != b for a, b in graph(q).items())
        ):
            raise ValueError("unbound scene")
        if not r["pending"]:
            if r["target"]:
                improved.add(n)
            continue
        pending[n] += 1
        if not r["scene"]:
            gaps[n].add("other")
            patterns[r["baseline"]] += 1
            stages[n].append(r["baseline"])
            if r["baseline"] == "unsupported":
                marks.update(blockers(q.text))
            continue
        by_scene[n] += 1
        f = parse(q.text)
        if r["context"]:
            issue = "separate_context"
        elif f:
            issue = barrier(f) or r["state"]
        elif not r["screens"]:
            issue = "empty_search"
        else:
            issue = "untyped_consequence"
        unmet[issue] += 1
        stages[n].append("scene_" + issue)
        gaps[n].add(issue)
        contexts[r["alignment"]] += 1
        checks.update(r["screens"])
    return dict(
        questions=len(groups),
        pending_questions=len(pending),
        pending_scenes=sum(by_scene.values()),
        scene_questions=len(by_scene),
        only_scene_questions=sum(pending[n] == v for n, v in by_scene.items()),
        pending_scene_causes=unmet,
        pending_alignment=contexts,
        scene_candidates=checks,
        other_baseline=patterns,
        unsupported_markers=marks,
        near_complete=Counter(
            "+".join(sorted(v)) for v in stages.values() if len(v) <= 2
        ),
        overlap=Counter("+".join(sorted(v)) for v in gaps.values()),
        remaining_in_improved_questions=Counter(str(pending[n]) for n in improved),
    )


def report(pool, root, mode):
    return {
        str(r["year"]): analyze(paper(pool, root, r["year"]), r)
        for _, r in registered(root, mode)
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("pool", type=Path)
    p.add_argument("root", type=Path)
    p.add_argument("mode", choices=("normal", "reverse"))
    print(json.dumps(report(**vars(p.parse_args())), indent=2, sort_keys=True))
