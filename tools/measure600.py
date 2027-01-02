"""600. Paired live integration replay. Distinguish court-only inputs from the full archive."""

import argparse
from pathlib import Path
from law_rag.reasoning.auto600 import Reader, Integrated
from law_rag.reasoning.series_564 import Extension, Live
from law_rag.reasoning.doctrine_lineage import Timeline
from law_rag.reasoning.exam_precedent_sources import OPINION
from .series import base, digest, read, DATA
from .prepare_doctrine194 import checked, PIN
from .measure588 import measure, save


class Archive:
    """Rebuild the 564 court channel only. Never supply an unverified statute."""

    def __init__(self, docs, day):
        self.day = day
        self.laws = {}
        self.line = Timeline(docs, day, [], {})

    def case(self, k):
        d = self.line.docs.get(k)
        if (
            d
            and d["ref"] not in self.line.held
            and not OPINION.search(d["summary"] + d["issue"])
        ):
            return d


class Unresolved:
    def decide(self, q, primary, extra):
        return dict(state="UNKNOWN", proofs=[], review=bool(q.hold)), dict(
            stop=q.hold or "unresolved"
        )


def confirmed(db, reader, k):
    d = db.case(k)
    source = reader.docs[k]
    return bool(
        d
        and all(d[f] == source[f] for f in ("body", "summary", "ref", "day"))
        and d["issue"] == source["heading"]
    )


def pair(reader, groups, app, db, answers):
    old = base.old.evaluate(groups, app, answers)
    combined = Integrated(app, reader, authority=lambda k: confirmed(db, reader, k))
    new = base.old.evaluate(groups, combined, answers)
    for (task, g), before, after in zip(groups, old, new, strict=True):
        for (_, key, q), a, b in zip(g, before["checks"], after["checks"], strict=True):
            if a["claim"] != key or b["query"] != q.key:
                raise ValueError("misaligned projection")
            if a != b and (
                a["review"] or (a["state"] != "UNKNOWN" and b["state"] != "CONFLICT")
            ):
                raise ValueError("changed settled decision")
            if after["answer"] is not None and (
                not b["proofs"] or b["review"] or b["state"] not in {"TRUE", "FALSE"}
            ):
                raise ValueError("partial projection")
    return (old, {}), (new, {})


def limited(reader, packets, path):
    docs = checked(path, PIN)
    results = {k: {} for k in ("court564", "court600", "strict564", "strict600")}
    for y, _, groups in packets:
        db = Archive(docs, base.DAYS[y])
        inputs = {
            q.key: dict(primary=None, extra=None) for _, g in groups for _, _, q in g
        }
        for name, strict in (("court", False), ("strict", True)):
            app = Extension(Unresolved(), db, strict=strict)
            results[name + "564"][y], results[name + "600"][y] = pair(
                reader, groups, app, db, inputs
            )
    return results


def full(reader, packets, folder, pool, root):
    """Use the original 486 live build and refuse partial or mismatched baselines."""
    expected = read(DATA / "exam_live_series564.json")
    results = {"full564": {}, "full600": {}}
    for y, rows, groups in packets:
        day = base.DAYS[y]
        idx, info = base.build(folder, pool, root, day, base.Matcher, False)
        prior = base.core.checked(
            root / f"port/normal/port{y}", read(base.old.LOCK)["predictions"][str(y)]
        )
        packet = base.core.checked(root / f"port/channels{y}", prior["channels"])
        if (
            info != prior["info"]
            or base.stamp(idx.book, idx.book.current) != packet["info"]
            or digest(rows) != prior["paper"]
        ):
            raise ValueError("different source inventory")
        db = Live(idx)
        old, new = pair(
            reader,
            groups,
            Extension(base.Engine(idx, "full"), db),
            db,
            packet["answers"],
        )
        if digest(old[0]) != expected[str(y)]["hashes"]["full"]:
            raise ValueError("unreproduced full baseline")
        results["full564"][y] = old
        results["full600"][y] = new
        del db, idx
    return results


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    sources = p.add_mutually_exclusive_group(required=True)
    sources.add_argument("--court", type=Path)
    sources.add_argument(
        "--full", type=Path, nargs=3, metavar=("FOLDER", "POOL", "ARCHIVE")
    )
    args = p.parse_args()

    def replay(reader, packets):
        if args.full:
            return full(reader, packets, *args.full)
        return limited(reader, packets, args.court)

    report = measure(args.root, Reader, replay)
    if args.full:
        import json

        print(json.dumps(report))
    else:
        report["archive_pin"] = PIN
        save(report)
