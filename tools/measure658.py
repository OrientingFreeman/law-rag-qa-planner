"""Private blind review of 650 candidates. Publish counts only."""

from collections import Counter
from pathlib import Path
import json
import sys
from law_rag.reasoning import evidence658 as eng
from law_rag.reasoning import semantic650 as sem
from law_rag.reasoning.replay630 import Reader
from .measure606 import inputs
from .measure650 import eligible_spans
from .prepare_doctrine194 import private
from .direct_exam_probe import DATA, digest


def rebuild(root):
    from sklearn.feature_extraction.text import TfidfVectorizer
    from functools import lru_cache

    reader, packets = inputs(root, Reader)

    @lru_cache(maxsize=4096)
    def candidates(k):
        return eligible_spans(reader.docs[k]["body"], reader.rules[k])

    rows = []
    morph = sem.Morphology()
    for y, _, groups in packets:
        for _, g in groups:
            for _, _, query in g:
                q = query.text
                if query.hold or query.topic or query.context or query.goal:
                    continue
                hits = reader.rank(query)
                sources = [
                    (k, p)
                    for k in hits
                    for rule, p in candidates(k)
                    if reader.active(rule, query.day)
                ]
                if not sources:
                    continue
                t = TfidfVectorizer(analyzer=lambda text: sorted(sem.terms(text)))
                X = t.fit_transform([p.text for k, p in sources])
                sims = (X @ t.transform([q]).T).toarray().ravel()
                j = int(sims.argmax())
                key = sources[j][0]
                if sims[j] <= 0 or not sem.issue(q):
                    continue
                own = [
                    (p, float(v))
                    for (k, p), v in zip(sources, sims, strict=True)
                    if k == key
                ]
                prop = sem.propose(q, own)
                if not prop:
                    continue
                checks = sem.checks(q, prop, reader.docs[key]["body"], morph)
                rows.append(
                    dict(
                        year=y,
                        claim=q,
                        day=query.day,
                        source=key,
                        offset=prop.span.start,
                        quote=prop.span.text,
                        failed=[k for k, v in checks.items() if not v],
                        ranked=[
                            (k, p.start, p.end, float(v))
                            for (k, p), v in zip(sources, sims, strict=True)
                        ],
                        hits=hits,
                    )
                )
    return rows


def verify(rows):
    ref = json.loads((DATA / "exam_semantic650.json").read_bytes())["exam"]["stats"]
    if len({digest(r["claim"]) for r in rows}) != 42 or len(rows) != 42:
        raise ValueError("changed population")
    for y, counts in ref.items():
        group = [r for r in rows if str(r["year"]) == y]
        veto = Counter("veto_" + key for r in group for key in r["failed"])
        if len(group) != counts["effect_candidate"] or veto != {
            k: v for k, v in counts.items() if k.startswith("veto_")
        }:
            raise ValueError("baseline drift")
    return digest(rows)


def prepare(root, work):
    private(work)
    rows = rebuild(root)
    pin = verify(rows)
    with (work / "cases.json").open("x") as f:
        json.dump(rows, f, ensure_ascii=False)
    return (
        pin,
        Counter(x["year"] for x in rows),
        Counter(k for x in rows for k in x["failed"]),
    )


CASES = "b15dbfe0750986b1a65f58b6ee1dab5d8eeca2f190d6c2a8a2c2702eed11a29f"


def cases(work):
    rows = json.loads((work / "cases.json").read_bytes())
    if verify(rows) != CASES:
        raise ValueError("query or source changed")
    return rows


def bind(rows, lines):
    notes = {}
    if verify(rows) != CASES:
        raise ValueError("review order changed")
    for row, line in zip(rows, lines, strict=True):
        tag, reason = line.strip().split(" ", 1)
        if tag not in {"other", "partial", "direct", "context"} or not reason.strip():
            raise ValueError("incomplete review")
        notes[digest(row)] = dict(category=tag, reason=reason)
    return notes


REVIEW = "4c5d358079ec9802c0ac7cc4d890f7ca10c233568a1e82a4384c900aab015fa9"


def notes_for(work, rows):
    notes = json.loads((work / "review.json").read_bytes())
    if digest(notes) != REVIEW or notes.keys() != {digest(r) for r in rows}:
        raise ValueError("review mismatch")
    return [notes[digest(r)]["category"] for r in rows]


def audit(work):
    rows = cases(work)
    tags = notes_for(work, rows)
    return {
        tag: dict(
            n=len(group),
            role_veto=sum("roles" in r["failed"] for r in group),
            terms_veto=sum("terms" in r["failed"] for r in group),
            top_document=sum(r["hits"][0] == r["source"] for r in group),
        )
        for tag in sorted(set(tags))
        for group in [[r for r, t in zip(rows, tags, strict=True) if t == tag]]
    }


def sources(root):
    from .measure570 import SOURCES
    from law_rag.reasoning.auto588 import changes

    raw = json.loads((root / "court570.json").read_bytes())
    if digest(raw) != SOURCES:
        raise ValueError("corpus drift")
    return {d["key"]: d for d in raw}, changes(raw)


def available(row, docs, holds):
    return [
        key
        for key in row["hits"]
        if docs[key]["day"] <= row["day"] < holds.get(docs[key]["ref"], "9999-12-31")
    ]


def diagnose(root, work):
    docs, h = sources(root)
    rows = cases(work)
    summary = Counter()
    for row in rows:
        keys = available(row, docs, h)
        summary["dated_hits"] += len(keys)
        summary["hits"] += len(row["hits"])
        if keys[0] != row["hits"][0]:
            summary["restricted_first"] += 1
        if not any(k == keys[0] for k, *_ in row["ranked"]):
            summary["first_excluded"] += 1
        if row["source"] != keys[0]:
            summary["first_lost"] += 1
        for mode in ("first", "lexical"):
            p = eng.choose(row["claim"], docs, keys, mode)
            if not p:
                continue
            summary[mode + "_available"] += 1
            if p.key != row["source"]:
                summary[mode + "_new_doc"] += 1
            if p.span.text != row["quote"]:
                summary[mode + "_new_text"] += 1
            if eng.expand(docs[p.key]["body"], p.span) != p.span:
                summary[mode + "_expanded"] += 1
    return dict(summary)


def options(r, docs, h, morph):
    q = r["claim"]
    ranked = eng.pool(q, docs, available(r, docs, h))
    clean = list(eng.screened(q, docs, ranked))
    return dict(
        lexical=eng.best(ranked),
        screened=eng.best(clean),
        hybrid=eng.rerank(q, clean, morph),
    )


def variants(root, work):
    docs, h = sources(root)
    rows = cases(work)
    morph = sem.Morphology()
    return rows, docs, [options(r, docs, h, morph) for r in rows]


def signals(root, work, bundle=None):
    rows, docs, results = bundle or variants(root, work)
    summary = {}
    morph = sem.Morphology()
    for mode in results[0]:
        c = Counter()
        for r, arms in zip(rows, results, strict=True):
            q = r["claim"]
            x = arms[mode]
            c["frames_query"] += int(bool(eng.frames(q)))
            if x is None:
                continue
            c["spans"] += 1
            c["changed"] += int(x != arms["lexical"])
            c.update(eng.warnings(docs[x.key]["body"], x.span))
            c["frames_source"] += int(bool(eng.frames(x.span.text)))
            a, b = (sem.roles(morph.features(s)) for s in (q, x.span.text))
            c["overlap_action"] += int(bool(a.actions & b.actions))
            c["overlap_role"] += int(
                bool((a.agents & b.agents) | (a.objects & b.objects))
            )
            c["all_terms_75"] += int(
                eng.coverage(morph.words(q), morph.words(x.span.text)) >= 0.75
            )
            c["changed_from_screened"] += int(x != arms["screened"])
            c["proposals"] += int(bool(sem.propose(q, [(x.span, x.score)])))
        summary[mode] = dict(c)
    return summary


def labels(root, rows):
    from .score_port360 import implied_labels, key_marks
    from .measure570 import pages

    table = {}
    for y, raw, groups in pages(root, False):
        keys = key_marks((root / f"{y}.html").read_bytes(), len(raw))
        for row, (task, g), key in zip(raw, groups, keys, strict=True):
            for (_, _, q), label in zip(
                g, implied_labels(row, task.layout, key), strict=True
            ):
                k = y, q.text
                if k in table and label != table[k]:
                    raise ValueError("ambiguous scoring")
                table[k] = label
    return [table[r["year"], r["claim"]] for r in rows]


def evaluate(frozen, gold):
    return {
        mode: dict(
            Counter(
                (
                    "unscorable"
                    if b is None
                    else "hold" if a is None else "correct" if a is b else "wrong"
                )
                for a, b in zip(values, gold, strict=True)
            )
        )
        for mode, values in frozen.items()
    }


def infer(jobs, weights, work):
    private(work)
    from law_rag.reasoning.exam_nli_model import KoreanNLI, REVISION

    order = sorted(set(jobs.values()), key=lambda pair: (sum(map(len, pair)), pair))
    pin = digest([REVISION, order])
    path = work / (pin + ".json")
    if not path.exists():
        print("KLUE pairs", len(order), file=sys.stderr, flush=True)
        data = KoreanNLI(weights).predict(order)
        with path.open("x") as f:
            json.dump(dict(results=data, seal=digest([pin, data])), f)
    obj = json.loads(path.read_bytes())
    if digest([pin, obj["results"]]) != obj["seal"]:
        raise ValueError("unbound inference")
    lookup = dict(zip(order, obj["results"], strict=True))
    return {k: sem.rating(lookup[j]) for k, j in jobs.items()}


def compare(root, work, weights, bundle=None):
    rows, docs, results = bundle or variants(root, work)
    jobs = {}
    for i, (r, arms) in enumerate(zip(rows, results, strict=True)):
        q = r["claim"]
        jobs[i, "rejected"] = r["quote"], q
        for arm, c in arms.items():
            if not c:
                continue
            body = docs[c.key]["body"]
            jobs[i, arm] = c.span.verify(body).text, q
            if arm == "hybrid":
                jobs[i, "expanded"] = eng.expand(body, c.span).text, q
    values = infer(jobs, weights, work)
    frozen = {
        mode: [values.get((i, mode)) for i in range(len(rows))]
        for mode in sorted({m for _, m in jobs})
    }
    for mode in results[0]:
        agreements = []
        for r, arms, v in zip(rows, results, frozen[mode], strict=True):
            c = arms[mode]
            p = sem.propose(r["claim"], [(c.span, c.score)]) if c else None
            agreements.append(sem.agree(p, v))
        frozen[mode + "_agreement"] = agreements
    seal = digest(frozen)
    return dict(
        seal=seal,
        unique_pairs=len(set(jobs.values())),
        scores=evaluate(frozen, labels(root, rows)),
    )


def trace(q, docs, keys, eligible, *, selected=None):
    counts = Counter()
    accepted = []
    for i, c in enumerate(
        selected if selected is not None else eng.shortlist(q, docs, keys)
    ):
        check = eng.inspect(q, c, docs[c.key]["body"])
        counts["examined"] += 1
        counts["reason_" + check.reason] += 1
        if check.reason == "law_missing":
            topic = next(sem.grounded640.extract_claim(c.span.text), None)
            counts["topic_only_review"] += int(
                bool(topic and "topic_only" in topic.issues)
            )
        if i == 0:
            counts["first_" + check.reason] += 1
        is_active = (c.key, c.span.start, c.span.end) in eligible
        counts["eligible"] += int(is_active)
        if is_active and check.value is not None:
            accepted.append(check.value)
    counts["conflict"] += int(len(set(accepted)) > 1)
    return eng.consensus(accepted), counts


def proof_review(root, work):
    rows = cases(work)
    docs, h = sources(root)
    stats = Counter()
    values = []
    for r in rows:
        value, c = trace(
            r["claim"],
            docs,
            available(r, docs, h),
            {(k, a, b) for k, a, b, _ in r["ranked"]},
        )
        stats.update(c)
        stats["any_eligible"] += int(c["eligible"] > 0)
        values.append(value)
    seal = digest(values)
    return dict(
        stats=dict(stats),
        seal=seal,
        scores=evaluate({"replay": values}, labels(root, rows)),
    )


def full(root, work, weights):
    """Freeze every decision, including abstentions, before consulting the keys."""
    from .measure640 import score_broad
    from law_rag.reasoning.auto588 import changes
    from functools import lru_cache

    private(work)
    reader, packets = inputs(root, Reader)
    docs = reader.docs
    h = changes(list(docs.values()))

    @lru_cache(maxsize=4096)
    def candidates(k):
        return eligible_spans(docs[k]["body"], reader.rules[k])

    jobs = {}
    results = {}
    stats = {}
    for y, _, groups in packets:
        stats[y] = c = Counter()
        results[y] = []
        for _, g in groups:
            for _, _, query in g:
                q = query.text
                i = len(results[y])
                result = dict(code=digest(q), model=None, proof=None)
                results[y].append(result)
                c["total"] += 1
                if query.hold or query.topic or query.context or query.goal:
                    c["context_hold"] += 1
                    continue
                keys = available(dict(hits=reader.rank(query), day=query.day), docs, h)
                selected = eng.shortlist(q, docs, keys)
                if not selected:
                    c["empty"] += 1
                    continue
                jobs[y, i] = selected[0].span.text, q
                eligible = {
                    (k, p.start, p.end)
                    for k in keys
                    for rule, p in candidates(k)
                    if reader.active(rule, query.day)
                }
                result["proof"], counts = trace(
                    q, docs, keys, eligible, selected=selected
                )
                c.update(counts)
                c["any_eligible"] += int(counts["eligible"] > 0)
                c["model_inputs"] += 1
        print(y, dict(c), file=sys.stderr, flush=True)
    values = infer(jobs, weights, work)
    for (y, i), v in values.items():
        results[y][i]["model"] = v
    seal = digest(results)
    scores = {
        name: score_broad(
            root,
            packets,
            {y: ({}, [(r["code"], r[name]) for r in rr]) for y, rr in results.items()},
        )
        for name in ("proof", "model")
    }
    return dict(stats=stats, scores=scores, seal=seal)


def study(root, work, weights):
    private(work)
    if not (work / "cases.json").exists():
        prepare(root, work)
    rows = cases(work)
    report = {
        "651": dict(
            population=Counter(r["year"] for r in rows),
            vetoes=Counter(k for r in rows for k in r["failed"]),
        )
    }
    if (work / "review.json").exists():
        report["652"] = audit(work)
    report["653"] = diagnose(root, work)
    bundle = variants(root, work)
    metrics = signals(root, work, bundle)
    report["655"] = metrics.pop("hybrid")
    report["654"] = metrics
    report["656"] = compare(root, work, weights, bundle)
    report["657"] = proof_review(root, work)
    return report


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "work", "weights"):
        parser.add_argument(name, type=Path)
    args = vars(parser.parse_args())
    report = study(**args)
    report["658"] = full(**args)
    print(json.dumps(report, indent=2, sort_keys=True))
