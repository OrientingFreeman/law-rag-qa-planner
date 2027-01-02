"""Private development comparison. The reader never receives annotation identifiers."""

from pathlib import Path
from law_rag.reasoning import grounded640 as engine
from .structured_exam_probe import annotations, bind, digest
from .direct_exam_probe import sample, selection
from .measure570 import pages


def manual(text, record):
    bind(text, record)

    def parts(key):
        return tuple(
            engine.Part(a, b, name[0] == "+", name[1:]) for name, a, b in record[key]
        )

    return engine.Reading(digest(text), parts("guards"), parts("effects")).verify(text)


def inputs(root, side):
    records = annotations(root, side)
    ref, plan = selection()
    if side == "claims":
        data = {
            digest(q.text): q.text
            for year, _, groups in pages(root, False)
            if year in (2019, 2020)
            for _, group in groups
            for _, _, q in group
            if digest(q.text) in records
        }
    else:
        import json

        data = {
            d["key"]: d["body"][slice(*plan[d["key"]][:2])]
            for d in json.loads((root / "court570.json").read_bytes())
            if d["key"] in records
        }
    expected = {
        k if side == "claims" else v for k, v in ref.items() if plan[v][2] == "direct"
    }
    if data.keys() != records.keys() or expected != data.keys():
        raise ValueError("incomplete population")
    return [(t, manual(t, records[k])) for k, t in data.items()]


def coverage(items, extract):
    """Recall diagnostic only. Overlap does not imply semantic equivalence."""
    from collections import Counter

    counts = Counter()
    for text, ref in items:
        rows = list(extract(text))
        counts["texts"] += 1
        counts["with_candidate"] += int(bool(rows))
        counts["candidates"] += len(rows)
        for key in ("guards", "effects"):
            for part in getattr(ref, key):
                counts[key] += 1
                if any(
                    x.start <= part.start and part.end <= x.end
                    for row in rows
                    for x in getattr(row, key)
                ):
                    counts[key + "_contained"] += 1
    return dict(counts)


def pairs(root):
    import json

    ref, plan = selection()
    data = {
        d["key"]: d["body"]
        for d in json.loads((root / "court570.json").read_bytes())
        if d["key"] in plan
    }
    laws = annotations(root, "rules")
    for text, claim in inputs(root, "claims"):
        k = ref[digest(text)]
        s = data[k][slice(*plan[k][:2])]
        yield text, claim, s, manual(s, laws[k])


def correspondence(root):
    from collections import Counter

    c = Counter()
    for q, claim, s, law in pairs(root):
        for name, group in zip(("guards", "effects"), engine.links(claim, q, law, s)):
            for a in group:
                c[name] += 1
                if a.evidence:
                    c[name + "_linked"] += 1
                    if a.evidence.concept == a.target.concept:
                        c[name + "_correct"] += 1
                    elif a.similarity >= 0.5:
                        c[name + "_high_wrong"] += 1
                if any(
                    b.concept == a.target.concept
                    for b in getattr(claim if name == "guards" else law, name)
                ):
                    c[name + "_available"] += 1
    return dict(c)


def safety(root):
    from collections import Counter

    c = Counter()
    for q, claim, s, law in pairs(root):
        for group, x, y in zip(engine.links(claim, q, law, s), (s, q), (q, s)):
            for a in group:
                if not a.evidence:
                    continue
                valid = a.target.concept == a.evidence.concept
                reasons = engine.review(a, x, y)
                c[
                    ("valid" if valid else "invalid")
                    + ("_blocked" if reasons else "_kept")
                ] += 1
                c.update(reasons)
    return dict(c)


def model_audit(root, weights):
    from law_rag.reasoning.exam_nli_model import KoreanNLI
    from collections import Counter

    rows = [
        (a, x, y)
        for q, c, s, l in pairs(root)
        for group, x, y in zip(engine.links(c, q, l, s), (s, q), (q, s))
        for a in group
        if a.evidence
    ]

    def strip(p):
        return engine.Part(p.start, p.end, None)

    blind = [
        (engine.Alignment(strip(a.target), strip(a.evidence), a.similarity), x, y)
        for a, x, y in rows
    ]
    c = Counter()
    for tag, (a, x, y) in zip(
        engine.inspect_links(KoreanNLI(weights), blind), rows, strict=True
    ):
        same = a.target.concept == a.evidence.concept
        expected = "entailment" if a.target.sign == a.evidence.sign else "contradiction"
        key = "invalid" if not same else "blocked" if engine.review(a, x, y) else "kept"
        c[
            key
            + "_"
            + (
                "unknown"
                if tag == "unknown"
                else "consistent" if same and tag == expected else "wrong"
            )
        ] += 1
    return dict(c)


def experiment(q, c, s, l):
    return {
        name: engine.decide(q, s, claim=a, law=b)
        for name, a, b in (
            ("manual_both", c, l),
            ("manual_claim", c, None),
            ("manual_law", None, l),
            ("automatic", None, None),
        )
    }


def broad(reader, packets):
    """Evaluate the new path in isolation including context holds, never infer via siblings."""
    from collections import Counter

    results = {}
    for y, _, groups in packets:
        stats = Counter()
        answers = []
        for _, g in groups:
            for _, _, q in g:
                stats["total"] += 1
                value = None
                if q.context or q.hold or q.goal or q.topic:
                    stats["context_hold"] += 1
                else:
                    claim = list(engine.extract_claim(q.text))
                    stats["claim_candidate"] += int(bool(claim))
                    stats["claim_ready"] += int(any(c.complete for c in claim))
                    sources = [
                        rule.text
                        for key in reader.rank(q)
                        for rule in reader.rules[key]
                        if reader.active(rule, q.day)
                    ]
                    stats["has_source"] += int(bool(sources))
                    if claim and any(any(engine.extract_law(s)) for s in sources):
                        stats["both_candidate"] += 1
                    proofs = engine.search(q.text, sources)
                    if proofs:
                        value = proofs[0].value
                answers.append((digest(q.text), value))
        results[y] = (stats, answers)
    return results


def score_broad(root, packets, results):
    from .score_port360 import implied_labels, key_marks

    output = {}
    for y, rows, groups in packets:
        stats, answers = results[y]
        keys = key_marks((root / f"{y}.html").read_bytes(), len(rows))
        expected = [
            (digest(q.text), label)
            for row, (task, g), key in zip(rows, groups, keys, strict=True)
            for (_, _, q), label in zip(
                g, implied_labels(row, task.layout, key), strict=True
            )
        ]
        correct = wrong = hold = unknown = 0
        for (code, value), (key, label) in zip(answers, expected, strict=True):
            if code != key:
                raise ValueError("wrong order")
            if label is None:
                unknown += 1
            elif value is None:
                hold += 1
            elif value is label:
                correct += 1
            else:
                wrong += 1
        output[str(y)] = dict(
            stats, correct=correct, incorrect=wrong, abstained=hold, unscorable=unknown
        )
    return output


def measure(root, court, weights):
    from .score_direct_exam import score_sheet, counts
    from collections import Counter
    from dataclasses import asdict
    import sys

    reader, packets, cases = sample(root, court)
    core = {k: v for k, v in cases.items() if v[3] == "direct"}
    full = broad(reader, packets)
    results = {}
    for q, c, s, l in pairs(root):
        k = digest(q)
        if core[k][2].text != s:
            raise ValueError("passage mismatch")
        values = experiment(q, c, s, l)
        if engine.decide(q, s) != values["automatic"]:
            raise ValueError("automatic arm depends on annotations")
        results[k] = {name: asdict(v) for name, v in values.items()}
    if results.keys() != core.keys():
        raise ValueError("missing claim")
    analysis = dict(
        law=coverage(inputs(root, "rules"), engine.extract_law),
        claim=coverage(inputs(root, "claims"), engine.extract_claim),
        links=correspondence(root),
        safety=safety(root),
        model=model_audit(root, weights),
    )

    def seal():
        return digest([results, full, analysis])

    frozen = seal()
    print("sealed", frozen, file=sys.stderr, flush=True)
    gold = score_sheet(root, packets, core)
    arms = {}
    for name in next(iter(results.values())):
        values = {k: v[name]["value"] for k, v in results.items()}
        arms[name] = dict(
            counts(gold, values),
            reasons=Counter(v[name]["reason"] for v in results.values()),
        )
    years = score_broad(root, packets, full)
    if frozen != seal():
        raise ValueError("predictions changed")
    return dict(seal=frozen, analysis=analysis, arms=arms, development=years)


if __name__ == "__main__":
    import argparse, json

    parser = argparse.ArgumentParser(description=__doc__)
    for a in ("root", "court", "weights"):
        parser.add_argument(a, type=Path)
    print(json.dumps(measure(**vars(parser.parse_args())), indent=2, sort_keys=True))
