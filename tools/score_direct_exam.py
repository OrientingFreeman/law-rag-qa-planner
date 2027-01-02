"""Compare direct evidence to natural retrieval. No model decision enters the proof engine."""

import argparse
from collections import Counter
import json
import math
from dataclasses import replace
import sys
from pathlib import Path

from .direct_exam_probe import (
    sample,
    abstracts,
    ABSTRACTS,
    messages,
    ARMS,
    WEIGHTS,
    RUNTIME,
    PLAN,
    digest,
    interpret,
    best,
    cache_key,
    materials,
)
from law_rag.reasoning.exam_nli_model import REVISION
from .score_port360 import implied_labels, key_marks, truth
from law_rag.reasoning.meaning606 import parse
from law_rag.reasoning.meaning612 import compile_rule
from law_rag.reasoning.auto594 import propositions


def probe(reader, q, r, summary=None):
    automatic = reader.decide(q)[0]
    eligible = [x for x in reader.rules.get(r.key, ()) if reader.active(x, q.day)]
    direct = reader.relation(q.text, r)
    frame = parse(q.text)
    statements = [parse(s) for s in propositions(r.text)]
    cond = compile_rule(q.text)
    given = compile_rule(r.text)
    return dict(
        retrieved=r.key in reader.rank(q),
        eligible=bool(eligible),
        overlap=any(
            x.start < r.start + len(r.text) and r.start < x.start + len(x.text)
            for x in eligible
        ),
        available=bool(best(reader, q)),
        auto=truth(automatic),
        direct=direct,
        abstract=(
            reader.relation(q.text, replace(r, text=summary, effect=summary))
            if summary
            else None
        ),
        identity=reader.relation(r.text, r),
        guarded=frame.guarded,
        same_scope=any(frame.scope == s.scope for s in statements),
        same_action=any(frame.scope.action == s.scope.action for s in statements),
        condition_pair=bool(cond and given),
        source=r.trace(),
    )


def decision(arm, result):
    if result not in {"true", "false", "insufficient", "conditional"}:
        raise ValueError("unknown rating")
    if result in ("insufficient", "conditional"):
        return None
    return (result == "true") != (arm == "swapped")


def load_model(jobs, out):
    ratings = {}
    raw_digests = {}
    for code, job in jobs.items():
        ratings[code] = {}
        for arm, text in job.items():
            key = cache_key(text)
            record = json.loads((out / key).read_bytes())
            raw = record["raw"]
            if digest(raw) != record["digest"]:
                raise ValueError("changed inference")
            raw_digests[key] = record["digest"]
            ratings[code][arm] = interpret(raw, text)
    return ratings, digest(raw_digests)


def load_klue(reader, cases, out):
    packet = json.loads((out / "klue.json").read_bytes())
    data = packet["data"]
    if packet["checksum"] != digest(data) or data.keys() != cases.keys():
        raise ValueError("incomplete NLI predictions")
    results = {}
    for code, sources in materials(reader, cases).items():
        results[code] = {}
        for arm, text in sources.items():
            item = data[code][arm]
            prediction = item["prediction"]
            if item["binding"] != digest([PLAN, REVISION, (text, cases[code][1].text)]):
                raise ValueError("unbound NLI prediction")
            label = prediction.get("hold") or prediction["label"]
            if label not in (
                "entailment",
                "contradiction",
                "neutral",
                "length",
                "empty",
            ):
                raise ValueError("unknown NLI response")
            results[code][arm] = label
    return results, packet["checksum"]


def score_sheet(root, packets, cases):
    labels = {}
    for year, rows, groups in packets:
        if year not in (2019, 2020):
            continue
        keys = key_marks((root / f"{year}.html").read_bytes(), len(rows))
        for row, (task, g), key in zip(rows, groups, keys, strict=True):
            for (_, _, q), gold in zip(
                g, implied_labels(row, task.layout, key), strict=True
            ):
                code = digest(q.text)
                if code in cases:
                    if code in labels or (gold is not None and type(gold) is not bool):
                        raise ValueError("invalid label")
                    labels[code] = gold
    if labels.keys() != cases.keys():
        raise ValueError("wrong score population")
    return labels


def counts(gold, values):
    if gold.keys() != values.keys() or any(type(v) is not bool for v in gold.values()):
        raise ValueError("unpaired")
    return dict(
        correct=sum(gold[k] is v for k, v in values.items() if v is not None),
        incorrect=sum(gold[k] is not v for k, v in values.items() if v is not None),
        abstained=sum(v is None for v in values.values()),
        positive=sum(v is True for v in values.values()),
        negative=sum(v is False for v in values.values()),
        true_correct=sum(gold[k] and v is True for k, v in values.items()),
        false_correct=sum(not gold[k] and v is False for k, v in values.items()),
    )


def paired(gold, before, after):
    if gold.keys() != before.keys() or gold.keys() != after.keys():
        raise ValueError("unpaired")
    gained = sum(before[k] is not v and after[k] is v for k, v in gold.items())
    lost = sum(before[k] is v and after[k] is not v for k, v in gold.items())
    n = gained + lost
    return dict(
        gained=gained,
        lost=lost,
        changed=sum(before[k] is not after[k] for k in gold),
        exact_p=min(
            1, 2 * sum(math.comb(n, i) for i in range(min(gained, lost) + 1)) / 2**n
        ),
    )


def summarize(ids, labels, checks, ratings, nli):
    gold = {k: labels[k] for k in ids if labels[k] is not None}
    arms = {arm: {k: decision(arm, ratings[k][arm]) for k in gold} for arm in ARMS}
    for name in ("direct", "retrieved", "control"):
        arms["nli_" + name] = {
            k: {"entailment": True, "contradiction": False}.get(nli[k][name])
            for k in gold
        }
    arms.update(
        {
            name: {k: checks[k][field] for k in gold}
            for name, field in (("reader630", "auto"), ("reader_supplied", "direct"))
        }
    )
    arms["consistent"] = {
        k: v if v is arms["swapped"][k] else None for k, v in arms["direct"].items()
    }
    abstract = all("abstract" in ratings[k] for k in ids)
    if abstract:
        arms["abstract"] = {
            k: decision("abstract", ratings[k]["abstract"]) for k in gold
        }
        arms["reader_abstract"] = {k: checks[k]["abstract"] for k in gold}
    return dict(
        n=len(ids),
        labelled=len(gold),
        true=sum(gold.values()),
        diagnostics={
            name: sum(checks[k][name] is True for k in ids)
            for name in (
                "retrieved",
                "eligible",
                "overlap",
                "available",
                "guarded",
                "same_scope",
                "same_action",
                "condition_pair",
                "identity",
            )
        },
        scores={name: counts(gold, v) for name, v in arms.items()},
        versus_direct={
            arm: paired(gold, arms[arm], arms["direct"])
            for arm in ("retrieved", "plain", "control", "swapped")
        },
        to_abstract=(
            paired(gold, arms["direct"], arms["abstract"]) if abstract else None
        ),
        nli_comparison={
            arm: paired(gold, arms["nli_" + arm], arms["nli_direct"])
            for arm in ("retrieved", "control")
        },
        nli_classes={
            arm: Counter(nli[k][arm] for k in gold)
            for arm in ("direct", "retrieved", "control")
        },
        classes={arm: Counter(ratings[k][arm] for k in gold) for arm in ARMS},
    )


def run(root, court, out):
    reader, packets, cases = sample(root, court)
    summaries = abstracts()
    checks = {
        k: probe(reader, q, r, summaries.get(r.key))
        for k, (_, q, r, _) in cases.items()
    }
    for k, (_, q, r, _) in reversed(list(cases.items())):
        if checks[k] != probe(reader, q, r, summaries.get(r.key)):
            raise ValueError("order-dependent result")
    ratings, raw = load_model(messages(reader, cases), out)
    nli, fingerprint = load_klue(reader, cases, out)
    seal = digest([PLAN, ABSTRACTS, checks, ratings, raw, nli, fingerprint])
    print("sealed", seal, flush=True, file=sys.stderr)
    labels = score_sheet(root, packets, cases)
    groups = dict(core=[], limited=[], all=list(cases), core2019=[], core2020=[])
    for k, (year, _, _, status) in cases.items():
        if status == "direct":
            groups["core"].append(k)
            groups["core" + str(year)].append(k)
        else:
            groups["limited"].append(k)
    result = dict(
        plan=PLAN,
        abstracts=ABSTRACTS,
        seal=seal,
        raw=raw,
        weights=WEIGHTS.SHA256,
        klue=fingerprint,
        revision=REVISION,
        runtime=RUNTIME,
        groups={
            name: summarize(ids, labels, checks, ratings, nli)
            for name, ids in groups.items()
        },
    )
    if digest([PLAN, ABSTRACTS, checks, ratings, raw, nli, fingerprint]) != seal:
        raise ValueError("changed predictions")
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("root", "court", "out"):
        p.add_argument(arg, type=Path)
    print(json.dumps(run(**vars(p.parse_args())), sort_keys=True, indent=2))
