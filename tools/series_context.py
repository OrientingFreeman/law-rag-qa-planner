"""Add separately verified fact patterns without removing ordinary scope vetoes."""

from pathlib import Path
from collections import Counter
import sys
from . import series as s
from .series import base, digest, read, write, Archive, releases


def apply(q, db, stage, strict=False):
    from law_rag.reasoning.series_546 import context

    return context(q, db, stage, strict)


def run(groups, old, db, stage, backwards):
    v = s.run(groups, old, db, stage, backwards)
    audit = Counter()
    order = range(len(groups))
    for i in reversed(order) if backwards else order:
        task, g = groups[i]
        for j in reversed(range(len(g))) if backwards else range(len(g)):
            q = g[j][-1]
            if not q.context:
                continue
            state, p = apply(q, db, stage)
            audit[state] += 1
            for arm, records in v["records"].items():
                if (
                    arm in ("general", "reduced")
                    and p
                    and any(t["interpretation"] for t in p["trace"])
                ):
                    continue
                rec = records[i]
                checks = rec["checks"]
                checks[j] = s.overlay(q, checks[j], state, p)
                rec["answer"] = base.span.base.project(task.layout, checks)
    v["diagnostics"].update({"context." + k: n for k, n in audit.items()})
    return v


def predict(pool, root, stage):
    folder = root / "series" / str(stage)
    lock = dict(
        stage=stage,
        code=s.code(stage),
        prior=s.prior(stage),
        adapter=digest(Path(__file__).read_text()),
        years={},
    )
    for y, day in base.DAYS.items():
        db = Archive(root, y)
        rows = base.paper(pool, root, y)
        old = s.source(root, y)
        if digest(rows) != old["paper"]:
            raise ValueError("changed paper")
        groups = list(base.projection_groups(rows, day))
        v = run(groups, old["records"], db, stage, False)
        if digest(v) != digest(run(groups, old["records"], db, stage, True)):
            raise ValueError("order drift")
        if y == 2014:
            lock["probes"] = s.probes(db, stage)
        lock[str(y)] = [
            m.verify_cases(db) for m in releases(stage) if hasattr(m, "verify_cases")
        ]
        write(folder / str(y), v)
        lock["years"][str(y)] = digest(v)
    if lock["code"] != s.code(stage):
        raise ValueError("changed code")
    write(folder / "seal", lock)
    print("sealed", stage, digest(lock))


if __name__ == "__main__":
    mode, folder, pool, root, n = sys.argv[1:]
    if mode == "predict":
        predict(Path(pool), Path(root), int(n))
    elif mode == "grade":
        if read(Path(root) / "series" / n / "seal")["adapter"] != digest(
            Path(__file__).read_text()
        ):
            raise ValueError("different adapter")
        s.grade(Path(folder), Path(pool), Path(root), int(n))
    else:
        raise ValueError(mode)
