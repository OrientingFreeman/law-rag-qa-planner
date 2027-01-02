"""629–630. End-to-end public replay with a distinct optional original archive check."""

from pathlib import Path
import argparse, json
from law_rag.reasoning.replay630 import Reader, Rebuilt
from .measure624 import Archive, Extension, base, select, Statutes, pair, run, save
from .measure606 import measure
from .measure588 import DATA
from .measure600 import full


def public(reader, packets, docs, versions):
    results = {k: {} for k in ("combined624", "rebuilt", "combined630", "strict630")}
    for y, _, groups in packets:
        day = base.DAYS[y]
        db = Archive(docs, day)
        db.laws = select(versions, day)
        inputs = {
            q.key: dict(primary=None, extra=None) for _, g in groups for _, _, q in g
        }
        _, old = pair(reader, groups, Extension(Statutes(db), db), db, inputs)
        results["combined624"][y] = old
        restored = Rebuilt(db)
        for strict in (False, True):
            before, after = pair(
                reader, groups, Extension(restored, db, strict=strict), db, inputs
            )
            if not strict:
                results["rebuilt"][y] = before
            results["strict630" if strict else "combined630"][y] = after
    return results


def compare(result):
    old = base.core.read(DATA / "exam_auto624.json")
    if old["paths"]["combined"] != result["paths"]["combined624"]:
        raise ValueError("unreproduced 624 baseline")
    if old["paths"]["direct"] != result["paths"]["direct"]:
        raise ValueError("unexpected change in the independent branch")
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--court", type=Path)
    g.add_argument("--historical", nargs=3, type=Path)
    p.add_argument("--repo", type=Path)
    args = p.parse_args()
    if args.historical:

        def legacy(reader, packets):
            comparison = full(reader, packets, *args.historical)
            return {
                "historical564": comparison["full564"],
                "historical630": comparison["full600"],
            }

        print(json.dumps(measure(args.root, Reader, legacy, live=True)))
    else:
        save(compare(run(args.root, args.court, args.repo, Reader, True, public)))
