"""Rebuild the primary reader and compare all checks with sealed incremental predictions."""

from pathlib import Path
import sys
from types import SimpleNamespace
from . import series as s
from .series import base, read, write, digest
from law_rag.reasoning.series_564 import Live, Extension


def compare(folder, pool, root, y, idx, info):
    day = base.DAYS[y]
    baseline = base.core.checked(
        root / f"port/normal/port{y}", read(base.old.LOCK)["predictions"][str(y)]
    )
    packet = base.core.checked(root / f"port/channels{y}", baseline["channels"])
    rows = base.paper(pool, root, y)
    groups = list(base.projection_groups(rows, day))
    if (
        info != baseline["info"]
        or base.stamp(idx.book, idx.book.current) != packet["info"]
        or digest(rows) != baseline["paper"]
    ):
        raise ValueError("changed input")
    directory = root / "series/564"
    lock = read(directory / "seal")
    if s.code(564) != lock["code"]:
        raise ValueError("unsealed source")
    frozen = base.core.checked(directory / str(y), lock["years"][str(y)])["records"]
    db = Live(idx)
    summary = {}
    for arm in (*s.ARMS, "strict_full"):
        if arm in ("isolated", "general"):
            reader = idx.alignment if arm == "isolated" else idx.general
            primary = base.Isolated(SimpleNamespace(semantic=reader))
        else:
            primary = base.Engine(idx, "full" if arm == "strict_full" else arm)
        app = Extension(
            primary, db, strict=arm in ("reduced", "general", "strict_full")
        )
        actual = base.old.evaluate(
            groups, app, None if arm == "standalone" else packet["answers"]
        )
        if any(
            r["answer"] is not None
            and any(c["state"] not in ("TRUE", "FALSE") for c in r["checks"])
            for r in actual
        ):
            raise ValueError("partial projection")
        if arm != "strict_full" and digest(actual) != digest(frozen[arm]):
            raise ValueError("replay drift " + arm)
        if arm == "strict_full":
            write(directory / f"strict{y}", actual)
        summary[arm] = digest(actual)
        print(y, arm, summary[arm], flush=True)
    write(directory / f"live{y}", summary)


def report(folder, pool, root):
    report = {}
    directory = root / "series/564"
    for y, day in base.DAYS.items():
        hashes = read(directory / f"live{y}")
        records = base.core.checked(directory / f"strict{y}", hashes["strict_full"])
        rows = base.paper(pool, root, y)
        groups = list(base.projection_groups(rows, day))
        raw = (root / "2014.html" if y == 2014 else folder / f"{y}.html").read_bytes()
        metrics = s.summarize(rows, groups, records, s.key_marks(raw, len(rows)))
        report[y] = dict(hashes=hashes, strict_full=metrics)
        print(y, metrics["correct"], metrics["confirmed"])
    write(s.DATA / "exam_live_series564.json", report)


if __name__ == "__main__":
    folder, pool, root = map(Path, sys.argv[1:4])
    for y, day in base.DAYS.items():
        idx, info = base.build(folder, pool, root, day, base.Matcher, False)
        compare(folder, pool, root, y, idx, info)
        del idx
    report(folder, pool, root)
