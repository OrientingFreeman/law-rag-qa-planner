"""Check both frozen prediction sets before reading the development keys."""

import argparse
from pathlib import Path
from .run_rules186 import code, DATA, LOCK, digest, read, prior, persist
from .score_rebuttal181 import labels, truth


def validated(out):
    lock = read(LOCK)
    old = read(DATA / "exam_rebuttal181_lock.json")
    if lock != read(out / "lock186") or lock["code"] != code():
        raise ValueError("unregistered run")
    before = []
    after = []
    for y in prior.YEARS:
        a = read(out / f"baseline{y}")
        b = read(out / f"rules{y}")
        if (
            digest(a) != old["predictions"][str(y)]
            or b["baseline"] != digest(a)
            or digest(b) != lock["predictions"][str(y)]
        ):
            raise ValueError("changed predictions")
        if digest(read(out / f"registry{y}")) != b["registry"]["manifest"]:
            raise ValueError("changed registry")
        before.append(a)
        after.append(b)
    return before, after


def summarize(folder, runs):
    scores, _ = labels(folder, runs)
    for part in [*scores["years"].values(), scores["overall"]]:
        # The inherited audit describes only the earlier search stage.
        del part["diagnostic"], part["top_differences"]
    return scores


def score(folder, out):
    before, after = validated(out)
    result = dict(
        lock=digest(read(LOCK)), baseline=summarize(folder, before), rules=summarize(folder, after)
    )
    result["registries"] = {str(r["year"]): r["registry"] for r in after}

    def checks(runs):
        return {c["claim"]: truth(c) for r in runs for row in r["records"] for c in row["checks"]}

    a, b = checks(before), checks(after)
    result["added"] = sum(a[k] is None and b[k] is not None for k in a)
    result["lost_or_changed"] = sum(a[k] is not None and a[k] != b[k] for k in a)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    scores = score(args.folder, args.out)
    persist(args.out / "scores186", scores)
    print(scores["rules"]["overall"])
