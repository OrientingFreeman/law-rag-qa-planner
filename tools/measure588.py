"""Run independent projections over the same three diagnostic papers as 582."""

import argparse
from collections import Counter
import json
from pathlib import Path
from .measure570 import (
    SOURCES,
    DATA,
    RELEVANCE,
    pages,
    infer,
    key_marks,
    summarize,
    digest,
    Query,
)
from law_rag.reasoning.auto588 import Reader
from law_rag.reasoning.auto576 import analyze
from law_rag.reasoning.auto570 import terms


def breakdown(log, reader):
    labels = json.loads((DATA / "exam_passage232_relevance.json").read_bytes())
    if digest(labels) != RELEVANCE or not labels.keys() <= log.keys():
        raise ValueError("wrong reference population")

    def status(i, k):
        if k not in reader.docs:
            return "absent"
        if k not in log[i]["hits"]:
            return "below_cutoff"
        if k not in log[i]["eligible"]:
            return "no_rule"
        return "with_rule" if reader.docs[k]["summary"] else "without_summary_with_rule"

    return dict(
        references=len(labels),
        hits={
            str(n): sum(k in log[i]["hits"][:n] for i, k in labels.items())
            for n in (1, 5, 20)
        },
        breakdown=Counter(status(i, k) for i, k in labels.items()),
    )


def nearest(reader, packets, frozen):
    # Diagnostics only. Similarity must never initiate or suppress proof.
    counts = Counter()
    for y, _, groups in packets:
        records, log = frozen[y]
        for (_, g), rec in zip(groups, records, strict=True):
            for (_, _, q), c in zip(g, rec["checks"], strict=True):
                if c["stop"] != "unaligned":
                    continue
                a = analyze(q.text)[0]
                words = terms(a.stem)

                def score(r):
                    other = terms(analyze(r.text)[0].stem)
                    return len(words & other) / max(1, len(words | other))

                detail = log[digest(q.text)]
                best = max(
                    (score(r) for r in reader.candidates(q, detail["hits"])), default=0
                )
                counts[
                    "high" if best >= 0.7 else "medium" if best >= 0.4 else "low"
                ] += 1
    return counts


def intrinsic(reader):
    # Content-hash sample, fixed independently of the papers.
    sample = sorted(
        (digest([r.key, r.start]), r) for rules in reader.rules.values() for r in rules
    )[:64]
    return Counter(reader.decide(Query(r.text, r.day))[0]["state"] for _, r in sample)


def score(root, packets, frozen):
    return {
        str(y): summarize(
            rows,
            groups,
            frozen[y][0],
            key_marks((root / f"{y}.html").read_bytes(), len(rows)),
        )
        for y, rows, groups in packets
    }


def measure(root, cls=Reader, adapter=None, controls=None):
    docs = json.loads((root / "court570.json").read_bytes())
    if digest(docs) != SOURCES:
        raise ValueError("unexpected corpus")
    reader = cls(docs)
    packets = list(pages(root, False))
    frozen = {y: infer(groups, reader) for y, _, groups in packets}
    extra = adapter(reader, packets) if adapter else {}
    seal = digest([frozen, extra])
    print("sealed", seal, flush=True)
    log = {i: d for _, details in frozen.values() for i, d in details.items()}
    if len(log) != 243:
        raise ValueError("incomplete proposition set")
    rules = [r for rr in reader.rules.values() for r in rr]
    result = dict(
        stage=reader.stage,
        source=SOURCES,
        documents=len(docs),
        seal=seal,
        extraction=dict(
            sentences=len(rules),
            documents=sum(bool(rs) for rs in reader.rules.values()),
            linked=sum("다." in r.text or "다。" in r.text for r in rules),
            without_summary=sum(not reader.docs[r.key]["summary"] for r in rules),
        ),
        years=score(root, packets, frozen),
        retrieval=breakdown(log, reader),
        unaligned=nearest(reader, packets, frozen),
        sample=intrinsic(reader),
    )
    if controls:
        result["probes"] = controls(reader)
    if extra:
        result["integration"] = {k: score(root, packets, v) for k, v in extra.items()}
    if digest([frozen, extra]) != seal:
        raise ValueError("changed after freeze")
    return result


def save(result):
    (DATA / f"exam_auto{result['stage']}.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n"
    )
    print(json.dumps(result))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("root", type=Path)
    save(measure(p.parse_args().root))
