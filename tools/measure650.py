"""Measure issue polarity on the pinned court set, separate from exam accuracy."""

import json, re
from pathlib import Path
from collections import Counter
from law_rag.reasoning import semantic650 as sem
from .direct_exam_probe import selection
from .measure570 import SOURCES, digest
from .score_direct_exam import counts

HEAD = re.compile(r"([^()\[\]\n［］【】/]{10,180})여부\s*\((소극|적극)\)\s*")


def eligible(doc):
    m = HEAD.fullmatch(doc["heading"])
    if not m or "여부" in m[1] or re.search(r"소극|적극|가[.]\s|[①-⑩]", m[1]):
        return
    if re.search(r"[(（]\s*(소극|적극)\s*[)）]", doc["body"]):
        return
    return m[1].strip()


def partitions(data):
    # Connected components prevent close paraphrases leaking across the split.
    parent = list(range(len(data)))

    def find(i):
        while parent[i] != i:
            i = parent[i]
        return i

    keys = [sem.terms(q) for q, _, _ in data]
    for i, (_, ref, body) in enumerate(data):
        for j in range(i):
            if (
                (ref and ref == data[j][1])
                or body == data[j][2]
                or sem.dice(keys[i], keys[j]) >= 0.55
            ):
                parent[find(i)] = find(j)
    return [
        (
            "validation"
            if int(digest(data[find(i)][0])[:8], 16) % 4 == 0
            else "development"
        )
        for i in range(len(data))
    ]


def dataset(root, split):
    if split not in {"development", "validation"}:
        raise ValueError(split)
    docs = json.loads((root / "court570.json").read_bytes())
    if digest(docs) != SOURCES:
        raise ValueError("changed corpus")
    excluded = set(selection()[1])
    skip = {d["ref"] for d in docs if d["key"] in excluded}
    records = sorted(
        (q, d["key"], d)
        for d in docs
        if d["key"] not in excluded
        and d["ref"] not in skip
        and (q := eligible(d))
        and list(sem.passages(d["body"]))
    )
    groups = partitions([(q, d["ref"], digest(d["body"])) for q, _, d in records])
    selected = [
        (q, d)
        for (q, _, d), group in zip(records, groups, strict=True)
        if group == split
    ]
    return [(q, d["body"]) for q, d in selected], lambda: {
        i: HEAD.fullmatch(d["heading"])[2] == "적극"
        for i, (_, d) in enumerate(selected)
    }


def bank_for(items):
    rows = [(i, p) for i, (_, body) in enumerate(items) for p in sem.passages(body)]
    return [i for i, _ in rows], [p for _, p in rows]


def measure(items, gold, ranker=sem.lexical):
    owners, bank = bank_for(items)
    hits = Counter()
    guesses = {}
    chosen = []
    for i, (q, _) in enumerate(items):
        values = ranker(q, bank)
        order = sorted(
            range(len(bank)), key=lambda j: (-values[j], digest(bank[j].text))
        )
        docs = list(dict.fromkeys(owners[j] for j in order))
        for k in (1, 5):
            hits[f"top{k}"] += int(i in docs[:k])
        p = bank[next(j for j in order if owners[j] == i)]
        guesses[i] = sem.vote(p.text)
        chosen.append(p)
    seal = digest([guesses, hits, [p.text for p in chosen]])
    labels = gold()
    return dict(
        n=len(items),
        sentences=len(bank),
        seal=seal,
        **hits,
        majority=max(Counter(labels.values()).values()),
        baseline=counts(labels, guesses),
    )


def vectors(items, weights, work):
    import onnxruntime as ort

    ort.disable_telemetry_events()
    from law_rag.reasoning.exam_embeddings import MiniLM
    import numpy as np
    from .prepare_doctrine194 import private

    private(work)
    _, bank = bank_for(items)
    tag = digest(["643", items, [p.text for p in bank]])
    path = work / (tag + ".npz")
    if not path.exists():
        data = sem.retrieval(items, bank, MiniLM(weights), sem.Morphology())
        np.savez(path, **data)
    with np.load(path, allow_pickle=False) as f:
        return {k: f[k] for k in f.files}


def evaluate_matrix(items, gold, scores):
    if scores.shape != (len(items), len(bank_for(items)[0])):
        raise ValueError("unaligned scores")
    it = iter(scores)
    return measure(items, gold, lambda q, bank: next(it))


def role_audit(items, matrix, morph):
    _, bank = bank_for(items)
    values = [sem.roles(morph.features(q)) for q, _ in items]
    coverage = {
        group: sum(bool(getattr(v, group)) for v in values)
        for group in ("agents", "actions", "objects")
    }
    coverage["complete"] = sum(
        bool(v.agents and v.actions and v.objects) for v in values
    )
    return coverage, sem.adjust(items, bank, matrix, morph)


def pools(items, scores):
    owners, bank = bank_for(items)
    hashes = [digest(p.text) for p in bank]
    for i, (q, body) in enumerate(items):
        order = sorted(range(len(bank)), key=lambda j: (-scores[i, j], hashes[j]))
        own = [(bank[j], float(scores[i, j])) for j in order if owners[j] == i]
        other = next(owners[j] for j in order if owners[j] != i)
        wrong = [(bank[j], float(scores[i, j])) for j in order if owners[j] == other]
        yield q, body, own, wrong


def selected(items, scores):
    return [sem.propose(q, own) for q, _, own, _ in pools(items, scores)]


def grade(gold, values):
    predictions = dict(enumerate(values))
    seal = digest(predictions)
    return dict(seal=seal, **counts(gold(), predictions))


def klue(rows, weights, work):
    from law_rag.reasoning.exam_nli_model import KoreanNLI, REVISION
    from .prepare_doctrine194 import private

    private(work)
    jobs = {}
    for i, (q, _, own, wrong) in enumerate(rows):
        for arm, sentences in (("own", own), ("other", wrong)):
            for key, job in sem.nli_jobs(q, sentences).items():
                if arm == "own" or key == "typed":
                    jobs[i, arm, key] = job
    order = list(dict.fromkeys(jobs.values()))
    path = work / (digest(["646", REVISION, order]) + ".json")
    if not path.exists():
        model = KoreanNLI(weights)
        outputs = model.predict(order)
        packet = [
            (digest(pair), result) for pair, result in zip(order, outputs, strict=True)
        ]
        with path.open("x") as f:
            json.dump(dict(rows=packet, checksum=digest(packet)), f)
    packet = json.loads(path.read_bytes())
    if packet["checksum"] != digest(packet["rows"]):
        raise ValueError("invalid inference cache")
    out = {}
    for job, (key, result) in zip(order, packet["rows"], strict=True):
        if digest(job) != key:
            raise ValueError("unbound query")
        out[job] = sem.rating(result)
    return {k: out[j] for k, j in jobs.items()}


def model_report(gold, rows, outputs):
    indices = range(len(rows))

    def arm(key):
        return [outputs.get((i, "own", key)) for i in indices]

    def consensus(arm, position):
        return [
            sem.agree(
                sem.propose(row[0], row[position]), outputs.get((i, arm, "typed"))
            )
            for i, row in enumerate(rows)
        ]

    return dict(
        top=grade(gold, arm("top")),
        typed=grade(gold, arm("typed")),
        consensus=grade(gold, consensus("own", 2)),
        off_source=sum(x is not None for x in consensus("other", 3)),
    )


def verify_rows(items, rows, outputs, morph):
    # Locate the body for the control without lending it the original source.
    owners = {p: body for _, body in items for p in sem.passages(body)}
    audit = Counter()
    arms = {"veto": [], "both": []}
    for i, (q, body, own, other) in enumerate(rows):
        for group, ranked in (("own", own), ("other", other)):
            p = sem.propose(q, ranked)
            tests = (
                sem.checks(q, p, body if group == "own" else owners[p.span], morph)
                if p
                else {}
            )
            audit.update(group + "_" + k for k, v in tests.items() if not v)
            value = p.value if p and all(tests.values()) else None
            if value is not None:
                audit[group + "_kept"] += 1
            both = (
                sem.agree(p, outputs.get((i, group, "typed")))
                if value is not None
                else None
            )
            if both is not None:
                audit[group + "_both"] += 1
            if group == "own":
                arms["veto"].append(value)
                arms["both"].append(both)
    return arms, dict(audit)


def integration(items, rows, morph):
    owners = {p: body for _, body in items for p in sem.passages(body)}
    suggestions = []
    proofs = []
    controls = []
    for q, b, own, other in rows:
        x, y = sem.integrate(q, b, own, morph)
        suggestions.append(x)
        proofs.append(y)
        controls.append(sem.integrate(q, owners[other[0][0]], other, morph))
    return (
        suggestions,
        proofs,
        dict(
            off_source=sum(a is not None for a, b in controls),
            off_proof=sum(b is not None for a, b in controls),
        ),
    )


def eligible_for_exam(review):
    """Set before validation. Independent proofs are mandatory for every submitted claim."""
    proof = review["proof"]
    return proof["correct"] > 0 and proof["incorrect"] == 0 and review["off_proof"] == 0


def benchmark(root, weights, work, split):
    import sys

    items, key = dataset(root, split)
    # All channels run independently. No model weights or thresholds fitted here.
    mat = vectors(items, weights / "mini", work)
    morph = sem.Morphology()
    scores = mat["char_idf"]
    roles, adjusted = role_audit(items, scores, morph)
    rows = list(pools(items, scores))
    ratings = klue(rows, weights / "nli", work)
    proposed = [p.value if p else None for p in selected(items, scores)]
    other = sum(sem.propose(q, w) is not None for q, _, o, w in rows)
    filtered, audit = verify_rows(items, rows, ratings, morph)
    suggests, proofs, controls = integration(items, rows, morph)

    def seal():
        return digest(
            [
                items,
                proposed,
                filtered,
                audit,
                suggests,
                proofs,
                controls,
                sorted(ratings.items()),
                {k: digest(v.tolist()) for k, v in mat.items()},
                digest(adjusted.tolist()),
            ]
        )

    frozen = seal()
    print(split, "sealed", frozen, flush=True, file=sys.stderr)
    result = dict(
        seal=frozen,
        n=len(items),
        families=Counter(
            t.family if (t := sem.issue(q)) else "unknown" for q, _ in items
        ),
        lexical=measure(items, key),
        morphology=measure(items, key, sem.concept_ranker(morph)),
        retrieval={k: evaluate_matrix(items, key, v) for k, v in mat.items()},
        roles=roles,
        reranked=evaluate_matrix(items, key, adjusted),
        relation=grade(key, proposed),
        other=other,
        nli=model_report(key, rows, ratings),
        audit=audit,
        filtered={k: grade(key, v) for k, v in filtered.items()},
        integration=dict(
            suggestions=grade(key, suggests), proof=grade(key, proofs), **controls
        ),
    )
    if frozen != seal():
        raise ValueError("prediction drift")
    return result


def eligible_spans(body, rules):
    # Upstream paragraph rules omit final punctuation and sometimes the list marker.
    # Keep the full verified sentence, allowing only a numbering prefix or final stop.
    spans = list(sem.passages(body))
    results = []
    for r in rules:
        a = r.start
        b = a + len(r.text)
        if a < 0 or body[a:b] != r.text:
            raise ValueError("unaligned rule")
        for p in spans:
            if (
                p.start <= a
                and b <= p.end
                and body[b : p.end] in ("", ".")
                and re.fullmatch(
                    r"(?:(?:[(][0-9가-하]+[)]|[0-9가-하]+[.])\s*)?", body[p.start : a]
                )
            ):
                results.append((r, p))
    return results


def exam(root, weights, work):
    """Blind transfer. Use only past, eligible cases in the pinned reader's hits."""
    from .measure606 import inputs
    from .measure640 import score_broad
    from .prepare_doctrine194 import private
    from law_rag.reasoning.replay630 import Reader
    from law_rag.reasoning.exam_nli_model import KoreanNLI, REVISION
    from sklearn.feature_extraction.text import TfidfVectorizer
    from functools import lru_cache
    import sys

    private(work)
    reader, packets = inputs(root, Reader)

    @lru_cache(maxsize=4096)
    def candidates(key):
        body = reader.docs[key]["body"]
        return eligible_spans(body, reader.rules[key])

    stats = {}
    jobs = {}
    frozen = {}
    morph = sem.Morphology()
    for y, _, groups in packets:
        c = stats[y] = Counter()
        frozen[y] = []
        for _, g in groups:
            for _, _, query in g:
                q = query.text
                c["total"] += 1
                entry = {
                    "code": digest(q),
                    "proof": None,
                    "review": None,
                    "model": None,
                }
                frozen[y].append(entry)
                if query.hold or query.topic or query.context or query.goal:
                    c["context_hold"] += 1
                    continue
                sources = [
                    (key, p)
                    for key in reader.rank(query)
                    for rule, p in candidates(key)
                    if reader.active(rule, query.day)
                ]
                if not sources:
                    continue
                c["with_candidate"] += 1
                t = TfidfVectorizer(analyzer=lambda text: sorted(sem.terms(text)))
                X = t.fit_transform([p.text for _, p in sources])
                sim = (X @ t.transform([q]).T).toarray().ravel()
                j = int(sim.argmax())
                if sim[j] <= 0:
                    continue
                key, p = sources[j]
                body = reader.docs[key]["body"]
                p.verify(body)
                entry["source"] = (p.document, p.start, p.end)
                jobs[y, len(frozen[y]) - 1] = (p.text, q)
                c["nli_input"] += 1
                if not sem.issue(q):
                    continue
                c["typed"] += 1
                own = [
                    (part, float(v))
                    for (k, part), v in zip(sources, sim, strict=True)
                    if k == key
                ]
                proposed = sem.propose(q, own)
                if proposed:
                    c["effect_candidate"] += 1
                    vetoes = sem.checks(q, proposed, body, morph)
                    c.update(
                        "veto_" + name for name, value in vetoes.items() if not value
                    )
                entry["review"], entry["proof"] = sem.integrate(q, body, own, morph)
    if not jobs:
        raise ValueError("no active evidence reached inference")
    print("model inputs", len(jobs), dict(stats), file=sys.stderr, flush=True)
    order = sorted(jobs, key=lambda k: sum(map(len, jobs[k])))
    pairs = [jobs[k] for k in order]
    token = digest([REVISION, pairs])
    path = work / (token + ".json")
    if not path.exists():
        predictions = KoreanNLI(weights / "nli").predict(pairs)
        with path.open("x") as f:
            json.dump(
                dict(token=token, data=predictions, checksum=digest(predictions)), f
            )
    record = json.loads(path.read_bytes())
    if record["token"] != token or digest(record["data"]) != record["checksum"]:
        raise ValueError("stale results")
    for (year, i), prediction in zip(order, record["data"], strict=True):
        frozen[year][i]["model"] = sem.rating(prediction)
        stats[year]["nli_" + (prediction.get("hold") or prediction["label"])] += 1
    seal = digest(frozen)
    print("exam sealed", seal, file=sys.stderr, flush=True)
    scores = {
        arm: score_broad(
            root,
            packets,
            {
                y: ({}, [(r["code"], r[arm]) for r in rows])
                for y, rows in frozen.items()
            },
        )
        for arm in ("review", "proof", "model")
    }
    if seal != digest(frozen):
        raise ValueError("prediction drift")
    return dict(seal=seal, scores=scores, stats=stats)


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("root", "weights", "work"):
        p.add_argument(arg, type=Path)
    p.add_argument("split", choices=("development", "validation", "exam"))
    args = vars(p.parse_args())
    if args["split"] == "exam":
        del args["split"]
        result = exam(**args)
    else:
        result = benchmark(**args)
    print(json.dumps(result, indent=2, sort_keys=True))
