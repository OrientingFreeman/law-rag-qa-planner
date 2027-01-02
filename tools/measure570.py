"""Run the autonomous court path only. No sealed papers, no historical predictions."""

from collections import Counter
from pathlib import Path
from hashlib import sha256
import json
import argparse
from law_rag.reasoning.auto570 import Reader, digest
from law_rag.reasoning.integrated274_core import Query
from .prepare_reasoning import extract
from .run_issue486 import DAYS, projection_groups, span
from .score_port360 import summarize, key_marks
from .score_passage232 import DATA, RELEVANCE

SOURCES = "2a3485bee7a3642e1bd806d1666b4c8d63719126c7d1104043c00bcd6e355409"
PAGES = {
    2014: "f115fa520cdd0034f343572457392cd90d0717b549404f84d10b8adf1c580472",
    2019: "ac2fc4803a74913a5a37ceea746cacf836c697458d67583b33d0b424fe638d33",
    2020: "79429de9e79a85e50866ecaa48d83455dd6e4e4e3968b208d85cb07a990eb5f2",
}


def pages(root, download):
    from urllib.parse import quote
    from tools.prepare_discovery import fetch

    for y, pin in PAGES.items():
        path = root / f"{y}.html"
        if download:
            fetch(
                [
                    "https://alltests.ai.kr/gong7/"
                    + quote(f"{y}-국가직-7급-형사소송법/")
                ],
                path,
                checksum=pin,
            )
        raw = path.read_bytes()
        if sha256(raw).hexdigest() != pin:
            raise ValueError("wrong paper")
        rows = extract(raw, 20)
        yield y, rows, list(projection_groups(rows, DAYS[y]))


def infer(groups, reader):
    flat = [q for _, g in groups for _, _, q in g]
    predictions = [reader.decide(q) for q in flat]
    for q, pred in zip(reversed(flat), reversed(predictions), strict=True):
        if reader.decide(q) != pred:
            raise ValueError("order dependence")
    records = []
    log = {}
    it = iter(predictions)
    for task, g in groups:
        checks = []
        for label, key, q in g:
            c, details = next(it)
            checks.append(dict(c, label=label, claim=key))
            if digest(q.text) in log:
                raise ValueError("duplicate assertion")
            log[digest(q.text)] = details
        answer = span.base.project(task.layout, checks)
        if answer is not None and any(
            c["review"] or not c["proofs"] or c["state"] not in ("TRUE", "FALSE")
            for c in checks
        ):
            raise ValueError("partial answer")
        records.append(dict(kind=task.kind, checks=checks, answer=answer))
    return records, log


def relevance(log, reader):
    labels = json.loads((DATA / "exam_passage232_relevance.json").read_bytes())
    if digest(labels) != RELEVANCE or not labels.keys() <= log.keys():
        raise ValueError("reference mismatch")

    def status(i, k):
        if k not in reader.docs:
            return "absent"
        if k not in log[i]["hits"]:
            return "below_cutoff"
        if not reader.docs[k]["summary"]:
            return "missing_summary"
        if not reader.rules[k]:
            return "no_aligned_sentence"
        if k not in log[i]["eligible"]:
            return "guarded"
        return "retrieved_with_rule"

    scores = dict(
        references=len(labels),
        present=sum(k in reader.docs for k in labels.values()),
        hits={
            str(n): sum(k in log[i]["hits"][:n] for i, k in labels.items())
            for n in (1, 5, 20)
        },
        with_eligible_sentence=sum(
            k in log[i]["eligible"] and k in log[i]["hits"] for i, k in labels.items()
        ),
    )
    if reader.stage >= 582:
        scores["breakdown"] = Counter(status(i, k) for i, k in labels.items())
    return scores


def probes(reader):
    # Intrinsic recovery, not accuracy. Send the same full rule as a proposition.
    count = Counter()
    for k in sorted(reader.rules):
        for rule in reader.rules[k]:
            if rule.barriers:
                continue
            count[reader.decide(Query(rule.text, rule.day))[0]["state"]] += 1
    return count


def measure(root, cls, download=False):
    docs = json.loads((root / "court570.json").read_bytes())
    if digest(docs) != SOURCES:
        raise ValueError("wrong private corpus")
    reader = cls(docs)
    papers = list(pages(root, download))
    frozen = {y: infer(groups, reader) for y, _, groups in papers}
    seal = digest(frozen)
    print("sealed", seal, flush=True)
    log = {}
    years = {}
    for y, rows, groups in papers:
        records, details = frozen[y]
        if details.keys() & log.keys():
            raise ValueError("duplicate across papers")
        log.update(details)
        keys = key_marks((root / f"{y}.html").read_bytes(), len(rows))
        years[str(y)] = summarize(rows, groups, records, keys)
    result = dict(
        stage=reader.stage,
        route="autonomous_court_only",
        documents=len(docs),
        source=SOURCES,
        extraction=reader.counts,
        seal=seal,
        years=years,
        retrieval=relevance(log, reader),
        exact_recovery=probes(reader),
    )
    if reader.stage >= 576:
        from .measure576 import variants

        result["transformations"] = variants(reader)
    if digest(frozen) != seal:
        raise ValueError("prediction drift")
    return result


if __name__ == "__main__":
    from law_rag.reasoning.auto576 import Reader as Scope
    from law_rag.reasoning.auto582 import Reader as Hybrid

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--download", action="store_true")
    stages = parser.add_mutually_exclusive_group()
    stages.add_argument("--576", dest="reader", action="store_const", const=Scope)
    stages.add_argument("--582", dest="reader", action="store_const", const=Hybrid)
    args = parser.parse_args()
    report = measure(args.root, args.reader or Reader, args.download)
    print(json.dumps(report, ensure_ascii=False))
    (DATA / f"exam_auto{report['stage']}.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n"
    )
