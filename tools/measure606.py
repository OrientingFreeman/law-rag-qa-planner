"""Compare independently scored decisions using frozen retrieval only."""

import argparse, json
from collections import Counter
from pathlib import Path
from .measure588 import pages, infer, score, breakdown, SOURCES, digest, save
from law_rag.reasoning.meaning606 import Reader, parse

RANKS = "ea760e99b31166681ececfaf8748dd91c391bbcb705395bedc05fca888b23ffb"


def inputs(root, cls, live=False):
    docs = json.loads((root / "court570.json").read_bytes())
    ranks = json.loads((root / "ranks606.json").read_bytes())
    if digest(docs) != SOURCES or digest(ranks) != RANKS:
        raise ValueError("changed sources or ranking")
    packets = list(pages(root, False))
    if live:
        reader = cls(docs)
        for _, _, groups in packets:
            for _, g in groups:
                for _, _, q in g:
                    if reader.rank(q) != ranks[q.key]:
                        raise ValueError("search drift")
    else:

        class Replay(cls):
            def build_search(self):
                pass

            def rank(self, q):
                return list(ranks[q.key])

        reader = Replay(docs)
    return reader, packets


def diagnose(reader, frozen, packets):
    failure = Counter()
    forms = Counter()
    for y, _, groups in packets:
        for (_, g), rec in zip(groups, frozen[y][0], strict=True):
            for (_, _, q), c in zip(g, rec["checks"], strict=True):
                target = parse(q.text)
                scope = target.scope
                forms[scope.modality] += 1
                if c["stop"] != "unaligned":
                    failure[c["stop"]] += 1
                    continue
                log = frozen[y][1][digest(q.text)]
                choices = [
                    parse(r.text).scope for r in reader.candidates(q, log["hits"])
                ]
                same = [
                    s
                    for s in choices
                    if s.modality == scope.modality and s.action == scope.action
                ]
                if target.guarded:
                    reason = "guarded"
                elif same:
                    reason = "different_scope"
                elif not any(s.modality == scope.modality for s in choices):
                    reason = "no_modality"
                else:
                    reason = "different_predicate"
                failure[reason] += 1
    return dict(stops=failure, forms=forms)


def measure(root, cls=Reader, extension=None, live=False):
    reader, packets = inputs(root, cls, live)
    runs = {"direct": {y: infer(groups, reader) for y, _, groups in packets}}
    if extension:
        runs.update(extension(reader, packets))
    seal = digest(runs)
    print("sealed", seal, flush=True)
    log = {t: v for _, details in runs["direct"].values() for t, v in details.items()}
    if len(log) != 243:
        raise ValueError("missing assertion")
    result = dict(
        stage=reader.stage,
        source=SOURCES,
        ranks=RANKS,
        live=live,
        seal=seal,
        retrieval=breakdown(log, reader),
        **diagnose(reader, runs["direct"], packets),
        paths={k: score(root, packets, v) for k, v in runs.items()},
    )
    if reader.stage >= 612:
        result["requirements"] = Counter(
            v.get("requirements", {}).get("operator", "outside") for v in log.values()
        )
    if reader.stage >= 618:
        result["event_mentions"] = sum(bool(v["events"]) for v in log.values())
        result["bindings"] = Counter(v["binding"] for v in log.values())
    if digest(runs) != seal:
        raise ValueError("changed predictions")
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    p.add_argument("--stage", type=int, default=606, choices=(606, 612, 618))
    a = p.parse_args()
    if a.stage == 612:
        from law_rag.reasoning.meaning612 import Reader
    if a.stage == 618:
        from law_rag.reasoning.meaning618 import Reader
    save(measure(a.root, Reader))
