"""Replay the 658 review shortlist. Keep text and annotation caches outside Git."""

from collections import Counter, defaultdict
import json
from pathlib import Path
from tools.measure658 import (
    available,
    inputs,
    Reader,
    private,
    digest,
    DATA,
    eng,
    eligible_spans,
)
from law_rag.reasoning import grounded640 as g
from functools import lru_cache


def build(root):
    from law_rag.reasoning.auto588 import changes

    reader, packets = inputs(root, Reader)
    docs = reader.docs
    h = changes(list(docs.values()))

    @lru_cache(maxsize=4096)
    def spans(k):
        return eligible_spans(docs[k]["body"], reader.rules[k])

    rows = []
    for year, _, groups in packets:
        for _, group in groups:
            for _, _, q in group:
                item = dict(year=year, claim=q.text, day=q.day, options=[])
                rows.append(item)
                if q.hold or q.topic or q.context or q.goal:
                    continue
                keys = available(dict(hits=reader.rank(q), day=q.day), docs, h)
                active = {
                    (k, s.start, s.end)
                    for k in keys
                    for rule, s in spans(k)
                    if reader.active(rule, q.day)
                }
                for c in eng.shortlist(q.text, docs, keys):
                    s = c.span
                    d = docs[c.key]
                    check = eng.inspect(q.text, c, d["body"])
                    item["options"].append(
                        dict(
                            key=c.key,
                            ref=d["ref"],
                            start=s.start,
                            text=s.text,
                            doc=s.document,
                            active=(c.key, s.start, s.end) in active,
                            reason=check.reason,
                            score=c.score,
                        )
                    )
    return rows


def baseline(rows):
    ref = json.loads((DATA / "exam_evidence658.json").read_bytes())["658"]["stats"]
    for y, expected in ref.items():
        group = [r for r in rows if str(r["year"]) == y]
        options = [o for r in group for o in r["options"]]
        reasons = Counter("reason_" + o["reason"] for o in options)
        if (
            len(group) != expected["total"]
            or sum(o["active"] for o in options) != expected["eligible"]
            or reasons != {k: v for k, v in expected.items() if k.startswith("reason_")}
        ):
            raise ValueError("658 replay drift")
    return dict(Counter(o["reason"] for r in rows for o in r["options"]))


def prepare(root):
    private(root)
    rows = build(root)
    baseline(rows)
    with (root / "shortlist708.json").open("x") as f:
        json.dump(rows, f, ensure_ascii=False)


PIN = "2b2bc6ea2db3dd90961648a44c0e7d6096cee3bedb990ef7500d26d8053d945b"


def rows(root):
    private(root)
    data = json.loads((root / "shortlist708.json").read_bytes())
    if digest(data) != PIN or len(data) != 243:
        raise ValueError("unbound shortlist")
    return data


from .direct_exam_probe import selection


def partition(data):
    """Keep source aliases, identical passages and direct references together."""
    _, plan = selection()
    parent = {}

    def find(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def join(a, b):
        x, y = sorted((find(a), find(b)))
        parent[y] = x

    group = []
    for r in data:
        for o in r["options"]:
            key = o["key"]
            for token in (o["doc"], o["ref"], digest(eng.compact(o["text"]))):
                if token:
                    join(key, token)
            if o["reason"] == "law_missing":
                group.append(o)
    seen = {find(k) for k in plan}
    splits = {"dev": [], "check": []}
    for o in group:
        family = find(o["key"])
        splits[
            "dev" if family in seen or int(digest(family)[:8], 16) % 4 else "check"
        ].append(o)
    return splits


def partition_counts(data):
    return {
        k: dict(
            pairs=len(v),
            sources=len({x["key"] for x in v}),
            texts=len({x["text"] for x in v}),
        )
        for k, v in partition(data).items()
    }


from .measure640 import pairs


def legacy(t, side):
    extract = g.extract_law if side == "rules" else g.extract_claim
    return {
        role: [(p.start, p.end) for z in extract(t) for p in getattr(z, role)]
        for role in ("guards", "effects")
    }


def annotations(root):
    path = root / "spans708.json"
    private(root)
    if not path.exists():
        records = [
            (
                t,
                side,
                {
                    role: [[p.start, p.end] for p in getattr(z, role)]
                    for role in ("guards", "effects")
                },
            )
            for q, c, s, l in pairs(root)
            for t, side, z in ((q, "claims", c), (s, "rules", l))
        ]
        with path.open("x") as f:
            json.dump(records, f)
    result = json.loads(path.read_bytes())
    if (
        digest(result)
        != "cca954f2d890bc58b6a4f7a9317c5c40c7433a63dcf9f994e310167377f0fd11"
    ):
        raise ValueError("missing annotations")
    return result


def annotated(root, extract):
    by_side = defaultdict(Counter)
    for t, side, labels in annotations(root):
        c = by_side[side]
        pred = extract(t, side)
        for role, targets in labels.items():
            for a, b in targets:
                c[role] += 1
                for tag, spans in pred.items():
                    hit = any(i <= a and b <= j for i, j in spans)
                    c[("found_" if tag == role else "cross_") + role] += hit
    return dict(by_side)


from law_rag.reasoning import structure708 as st


def dev(root, split="dev"):
    return sorted({o["text"] for o in partition(rows(root))[split]})


def triage(root, split="dev"):
    return dict(Counter(st.route(t) for t in dev(root, split)))


def syntax(root):
    c = Counter()
    for t in dev(root):
        if st.route(t) not in {"other", "topic"}:
            continue
        v = st.surface(t)
        c["unbalanced" if v is None else "masked" if "■" in v.flat else "plain"] += 1
    return dict(c)


def marks(root, split="dev"):
    c = Counter()
    for t in dev(root, split):
        if st.route(t) in {"other", "topic"}:
            c.update(set(kind for kind, a, b in st.markers(t)) or {"unclassified"})
    return dict(c)


def frame_metrics(root):
    a = annotated(root, st.segments)
    return {
        **{
            side: [
                v[k]
                for k in (
                    "found_guards",
                    "found_effects",
                    "cross_guards",
                    "cross_effects",
                )
            ]
            for side, v in a.items()
        },
        "recovered": sum(
            bool(st.segments(t, "rules")["guards"])
            for t in dev(root)
            if st.route(t) in ("topic", "other")
        ),
    }


def support_metrics(root):
    return annotated(root, lambda t, s: st.segments(t, s, support=True))


def iou(x, y):
    a, b = x
    i, j = y
    return max(0, min(b, j) - max(a, i)) / max(1, max(b, j) - min(a, i))


def quality(root, extract=None):
    if extract is None:
        extract = lambda t, s: st.segments(t, s, support=True)
    sums = defaultdict(list)
    for t, s, labels in annotations(root):
        z = extract(t, s)
        for tag, targets in labels.items():
            for target in targets:
                sums[s + "_" + tag].append(
                    max((iou(target, c) for c in z[tag]), default=0)
                )
    return {k: round(sum(v) / len(v), 4) for k, v in sums.items()}


def budget(root, extract):
    result = Counter()
    for t, s, labels in annotations(root):
        found = extract(t, s)
        for role, targets in labels.items():
            slots = found[role]
            result[s + "_proposed"] += len(slots)
            # Match each slot and each target once, preferring greater overlap.
            used = set()
            seen = set()
            for score, x, y in sorted(
                ((iou(x, y), x, tuple(y)) for x in slots for y in targets), reverse=True
            ):
                if score >= 0.5 and x not in used and y not in seen:
                    used.add(x)
                    seen.add(y)
            result[s + "_matched"] += len(used)
            result[s + "_reference"] += len(targets)
    return dict(result)


def compare_slots(root, extract):
    return {**budget(root, extract), **quality(root, extract)}


def paired(root, extract):
    # The two texts are selected externally. Do not expose reference slots.
    records = annotations(root)
    material = {}
    for i, (t, side, _) in enumerate(records):
        if (t, side) in material:
            raise ValueError("nonunique comparison")
        material[t, side] = extract(t, side, records[i ^ 1][0])
    return lambda t, side: material[t, side]


def tokens(root):
    from law_rag.reasoning.semantic650 import Morphology

    private(root)
    texts = [t for t, _, _ in annotations(root)]
    path = root / "kiwi708.json"
    if not path.exists():
        morph = Morphology()
        table = {t: morph.features(t) for t in texts}
        with path.open("x") as f:
            json.dump(table, f, ensure_ascii=False)
    table = json.loads(path.read_bytes())
    if (
        digest(table)
        != "1ae690363c8b304ae9e246bcd5ddbb21c995bd2e8e6748f8effcf3d0637d3c3b"
        or set(texts) != table.keys()
    ):
        raise ValueError("unbound tokens")
    return table


def endings(root):
    tag_counts = Counter()
    for t, features in tokens(root).items():
        for w, tag, a, b in features:
            if tag == "EC":
                tag_counts[w] += 1
    return dict(tag_counts.most_common(12))


def morph_score(root):
    table = tokens(root)
    return compare_slots(root, lambda t, side: st.refined(t, side, table[t]))


def links(root, method):
    table = tokens(root)
    c = Counter()
    for q, claim, s, law in pairs(root):
        x, y = st.refined(q, "claims", table[q]), st.refined(s, "rules", table[s])
        for role in ("guards", "effects"):
            # Reference concepts are consulted only after text-only alignment.
            proposed = method(q, s, x[role], y[role])
            true = set()
            c[role + "_proposed"] += len(proposed)
            for a, b in proposed:
                for p in getattr(claim, role):
                    for r in getattr(law, role):
                        if (
                            p.concept == r.concept
                            and min(iou(a, (p.start, p.end)), iou(b, (r.start, r.end)))
                            >= 0.5
                        ):
                            true.add(p.concept)
            c[role + "_matched"] += len(true)
            c[role + "_possible"] += len(
                {p.concept for p in getattr(claim, role)}
                & {p.concept for p in getattr(law, role)}
            )
    return dict(c)


def oracle_links(root, method):
    c = Counter()
    for q, claim, s, law in pairs(root):
        for role in ("guards", "effects"):
            left, right = (
                {(p.start, p.end): p.concept for p in getattr(z, role)}
                for z in (claim, law)
            )
            proposed = method(q, s, list(left), list(right))
            c[role + "_proposed"] += len(proposed)
            c[role + "_matched"] += len(
                {left[a] for a, b in proposed if left[a] == right[b]}
            )
    return dict(c)


def anchor_hits(root, method):
    c = Counter()
    for q, claim, s, law in pairs(root):
        anchors = method(q, s)
        c["anchors"] += len(anchors)
        for role in ("guards", "effects"):
            matched = set()
            for a, b in anchors:
                for p in getattr(claim, role):
                    for r in getattr(law, role):
                        if (
                            p.concept == r.concept
                            and min(iou(a, (p.start, p.end)), iou(b, (r.start, r.end)))
                            >= 0.5
                        ):
                            matched.add(p.concept)
            c[role] += len(matched)
    return dict(c)


def combined(root, method):
    table = tokens(root)

    def candidates(q, s):
        x = st.refined(q, "claims", table[q])
        y = st.refined(s, "rules", table[s])
        return sorted(
            set(method(q, s)) | {pair for k in x for pair in st.link(q, s, x[k], y[k])}
        )

    return anchor_hits(root, candidates)


def tagged(root, method):
    table = tokens(root)
    counts = Counter()
    for q, claim, s, law in pairs(root):
        x = st.refined(q, "claims", table[q])
        y = st.refined(s, "rules", table[s])
        cand = {role: set(st.link(q, s, x[role], y[role])) for role in x}
        for a, b in method(q, s):
            k = st.classify(q, a, x)
            if k:
                cand[k].add((a, b))
        for role, proposed in cand.items():
            counts[role + "_proposed"] += len(proposed)
            counts[role + "_matched"] += len(
                {
                    p.concept
                    for p in getattr(claim, role)
                    for r in getattr(law, role)
                    if p.concept == r.concept
                    and any(
                        min(iou(a, (p.start, p.end)), iou(b, (r.start, r.end))) >= 0.5
                        for a, b in proposed
                    )
                }
            )
    return dict(counts)


def contrast(root, method):
    sample = list(pairs(root))
    stats = Counter()
    for i, (q, *_) in enumerate(sample):
        for j, (_, _, s, _) in enumerate(sample):
            prefix = "paired" if i == j else "other"
            hits = method(q, s)
            stats[prefix + "_hits"] += len(hits)
            stats[prefix + "_active"] += bool(hits)
            stats[prefix + "_total"] += 1
    return dict(stats)


def retrieval(root, ranker=None):
    ref, plan = selection()
    c = Counter()
    for r in rows(root):
        q = r["claim"]
        k = ref.get(digest(q))
        if not k:
            continue
        choices = r["options"]
        if ranker:
            choices = ranker(q, choices)
        c["queries"] += 1
        c["nonempty"] += bool(choices)
        for n in (1, 3, 10):
            c[f"top_{n}"] += any(o["key"] == k for o in choices[:n])
        c["active_source"] += any(o["key"] == k and o["active"] for o in choices)
        a, b, tag = plan[k]
        if tag == "direct":
            c["direct"] += 1
            c["overlap"] += any(
                o["key"] == k and o["start"] < b and o["start"] + len(o["text"]) > a
                for o in choices
            )
    if c["queries"] != len(ref):
        raise ValueError("lost query")
    return dict(c)


def rankings(root):
    from .measure570 import pages
    from .measure606 import RANKS

    table = json.loads((root / "ranks606.json").read_bytes())
    if digest(table) != RANKS:
        raise ValueError("ranking drift")
    index = {
        q.text: table[q.key]
        for _, _, groups in pages(root, False)
        for _, group in groups
        for _, _, q in group
    }
    return index


def upstream(root):
    index = rankings(root)
    ref, _ = selection()
    ranks = [
        (keys.index(k) + 1 if k in keys else 21)
        for q, keys in index.items()
        if (k := ref.get(digest(q)))
    ]
    if len(ranks) != len(ref):
        raise ValueError("incomplete ranks")
    return dict(
        queries=len(ranks),
        **{f"top_{n}": sum(x <= n for x in ranks) for n in (1, 3, 10, 20)},
    )


from .measure658 import sources


def loss(root):
    docs, h = sources(root)
    idx = rankings(root)
    ref, plan = selection()
    c = Counter()
    for r in rows(root):
        q = r["claim"]
        k = ref.get(digest(q))
        if not k:
            continue
        a, b, tag = plan[k]
        if k not in docs:
            c[tag + "_missing_doc"] += 1
            continue
        body = docs[k]["body"]

        def overlap(p):
            return tag != "direct" or (p.start < b and p.end > a)

        keys = available(dict(hits=idx[q], day=r["day"]), docs, h)
        ps = [p for p in eng.passages(body) if overlap(p)]
        clean = [p for p in ps if not set(eng.warnings(body, p)) - {"reference"}]
        final = [
            o
            for o in r["options"]
            if o["key"] == k
            and (
                tag != "direct" or (o["start"] < b and o["start"] + len(o["text"]) > a)
            )
        ]
        reason = (
            "retrieval"
            if k not in idx[q]
            else (
                "date"
                if k not in keys
                else (
                    "sentence"
                    if not ps
                    else (
                        "attribution"
                        if not clean
                        else "ranking" if not final else "retained"
                    )
                )
            )
        )
        c[tag + "_" + reason] += 1
    return dict(c)


def passage_eval(root, extract):
    docs, h = sources(root)
    c = Counter()
    for key, (a, b, kind) in selection()[1].items():
        if kind != "direct":
            continue
        body = docs[key]["body"]
        options = [p for p in extract(body) if p.start < b and p.end > a]
        c["overlap"] += bool(options)
        c["clean"] += any(
            not (set(eng.warnings(body, p)) - {"reference"}) for p in options
        )
        c["full"] += any(p.start <= a and b <= p.end for p in options)
        c["segments"] += len(options)
    return dict(c)


def windows(root):
    private(root)
    cache = root / "windows708.json"
    if not cache.exists():
        idx = rankings(root)
        docs, h = sources(root)

        @lru_cache(maxsize=3000)
        def candidates(k):
            body = docs[k]["body"]
            return [
                (p, eng.terms(p.text), list(eng.warnings(body, p)))
                for p in st.passages(body)
            ]

        table = {}
        for r in rows(root):
            if not r["options"]:
                continue
            q = r["claim"]
            keys = available(dict(hits=idx[q], day=r["day"]), docs, h)
            terms = eng.terms(q)
            options = []
            for rank, k in enumerate(keys):
                for p, features, w in candidates(k):
                    score = eng.dice(features, terms)
                    if score:
                        options.append(
                            dict(
                                key=k,
                                start=p.start,
                                text=p.text,
                                doc=p.document,
                                rank=rank,
                                flags=w,
                                score=score,
                            )
                        )
            options.sort(key=lambda z: -z["score"])
            table[q] = options[:50]
        with cache.open("x") as f:
            json.dump(table, f, ensure_ascii=False)
    records = json.loads(cache.read_bytes())
    if (
        digest(records)
        != "5f6e01111d00b4ce7ba2d231c03cf109a900573199dc1c1a6ca68bd84efbc8f4"
    ):
        raise ValueError("stale passage cache")
    return records


def window_stats(root):
    table = windows(root)
    return dict(
        queries=len(table),
        candidates=sum(map(len, table.values())),
        fingerprint=digest(table),
    )


def located(root, rank):
    table = windows(root)
    ref, plan = selection()
    c = Counter()
    for q, options in table.items():
        key = ref.get(digest(q))
        if not key:
            continue
        ranked = rank(q, options)
        a, b, tag = plan[key]
        c["queries"] += 1
        for n in (1, 3, 10):
            own = [o for o in ranked[:n] if o["key"] == key]
            c["source_" + str(n)] += bool(own)
            if tag == "direct":
                c["overlap_" + str(n)] += any(
                    o["start"] < b and o["start"] + len(o["text"]) > a for o in own
                )
    return dict(c)


def chosen(root):
    table = windows(root)
    docs, h = sources(root)
    for r in rows(root):
        q = r["claim"]
        options = st.ranked(q, table.get(q, []))
        for o in options:
            d = docs[o["key"]]
            a = o["start"]
            p = eng.Span(a, a + len(o["text"]), o["text"], o["doc"]).verify(d["body"])
            if not d["day"] <= r["day"] < h.get(d["ref"], "9999-12-31"):
                raise ValueError("date drift")
            if set(eng.warnings(d["body"], p)) - {"reference"}:
                raise ValueError("screening drift")
        yield r, options


def selection_stats(root):
    c = Counter()
    for r, items in chosen(root):
        c["total"] += 1
        c["selected"] += bool(items)
        c["passages"] += len(items)
        if items and r["options"]:
            a, b = r["options"][0], items[0]
            c["document_changed"] += a["key"] != b["key"]
            c["text_changed"] += a["text"] != b["text"]
    return dict(c)


from .measure658 import infer, labels, evaluate


def predict(root, entries):
    jobs = {}
    for i, (r, items) in enumerate(entries):
        for arm, choices in (("before", r["options"]), ("after", items)):
            if choices:
                jobs[arm, i] = choices[0]["text"], r["claim"]
    values = infer(jobs, root / "nli", root)
    return {
        arm: [values.get((arm, i)) for i in range(len(entries))]
        for arm in ("before", "after")
    }


def model_report(root):
    entries = list(chosen(root))
    frozen = predict(root, entries)
    seal = digest(frozen)
    gold = labels(root, [r for r, _ in entries])
    return dict(seal=seal, scores=evaluate(frozen, gold))


def transitions(root):
    entries = list(chosen(root))
    frozen = predict(root, entries)
    if (
        digest(frozen)
        != "b2fe2154b04db460106327e61fcb33593031ff8ff8a8fbe32e1d750459dda61e"
    ):
        raise ValueError("NLI drift")
    gold = labels(root, [r for r, _ in entries])
    c = Counter()
    years = defaultdict(Counter)
    for (r, _), a, b, y in zip(
        entries, frozen["before"], frozen["after"], gold, strict=True
    ):
        if y is None:
            raise ValueError("unscored")

        def tag(v):
            return "hold" if v is None else "correct" if v is y else "wrong"

        c[tag(a) + "_to_" + tag(b)] += 1
        years[r["year"]][tag(b)] += 1
    return dict(transitions=c, after=years)


def supported_model(root):
    entries = list(chosen(root))
    frozen = predict(root, entries)
    votes = [
        v if options and st.supported(r["claim"], options[0]["text"]) else None
        for (r, options), v in zip(entries, frozen["after"], strict=True)
    ]
    pin = digest(votes)
    return dict(
        seal=pin, **evaluate({"gated": votes}, labels(root, [r for r, _ in entries]))
    )


def proof_counts(root):
    c = Counter()
    for r, options in chosen(root):
        q = r["claim"]
        c["unchanged_context_hold"] += not options
        for o in options:
            t = o["text"]
            c[g.decide(q, t).reason] += 1
            c["verbatim"] += q == t
            c["equal_compact"] += eng.compact(q) == eng.compact(t)
            p = g.prove(q, t)
            if p and g.replay(p, q, t):
                c["replayed"] += 1
    return dict(c)


def verify_pool(root):
    docs, h = sources(root)
    for r, options in chosen(root):
        q = r["claim"]
        proofs = []
        for o in options:
            if o["text"] != q:
                continue
            # Require independent 658 active eligibility at these exact coordinates.
            for active in r["options"]:
                if not active["active"]:
                    continue
                if not all(o[k] == active[k] for k in ("doc", "key", "start", "text")):
                    continue
                d = docs[o["key"]]
                if not d["day"] <= r["day"] < h.get(d["ref"], "9999-12-31"):
                    continue
                trace = st.identify(q, d, o["start"])
                if trace and trace.replay(q, d):
                    proofs.append((trace, d))
        yield r, proofs


def literal_report(root):
    answers = list(verify_pool(root))
    scores = [True if pp else None for _, pp in answers]
    return dict(
        seal=digest(scores),
        **evaluate({"identity": scores}, labels(root, [r for r, _ in answers])),
    )


def controls(root):
    from dataclasses import replace

    c = Counter()
    for r, proofs in verify_pool(root):
        for p, doc in proofs:
            q = r["claim"]
            c["valid"] += p.replay(q, doc)
            for text in (q[1:], q[:-1], q[:-2] + "지 않다.", "다른 주체가 " + q, q + q):
                c["mutations"] += 1
                c["accepted"] += p.replay(text, doc)
            for other in (
                dict(doc, key="other"),
                dict(doc, body=doc["body"] + " "),
                dict(doc, body=doc["body"].replace(q, "")),
            ):
                c["mutations"] += 1
                c["accepted"] += p.replay(q, other)
            for changed in (
                replace(p, start=p.start + 1),
                replace(p, end=p.end - 1),
                replace(p, statement=""),
            ):
                c["mutations"] += 1
                c["accepted"] += changed.replay(q, doc)
    if c["accepted"]:
        raise ValueError("unsafe identity")
    return dict(c)


def check_partition(root):
    groups = partition(rows(root))
    for field in ("key", "doc", "ref", "text"):

        def keys(split):
            return {
                eng.compact(o[field]) if field == "text" else o[field]
                for o in groups[split]
                if o[field]
            }

        if keys("dev") & keys("check"):
            raise ValueError("shared source")
    stats = {}
    for name, items in groups.items():
        c = Counter()
        for t in sorted({o["text"] for o in items}):
            c["unique"] += 1
            category = st.route(t)
            c[category] += 1
            if category not in ("topic", "other"):
                continue
            if st.segments(t, "rules")["guards"]:
                c["explicit"] += 1
            elif st.segments(t, "rules", support=True)["guards"]:
                c["rationale_only"] += 1
            else:
                c["unresolved"] += 1
        stats[name] = dict(c)
    return stats


def incremental(root):
    reader, packets = inputs(root, Reader)
    grouped = [
        q for _, _, groups in packets for _, group in groups for _, _, q in group
    ]
    before = []
    after = []
    metadata = Counter()
    data = []
    for query, (r, proofs) in zip(grouped, verify_pool(root), strict=True):
        if r["claim"] != query.text:
            raise ValueError("misaligned inputs")
        data.append(r)
        result, _ = reader.decide(query)
        for proof in result["proofs"]:
            reader.verify(query, proof)
        value = {"TRUE": True, "FALSE": False}.get(result["state"])
        before.append(value)
        if proofs:
            if value is True:
                metadata["redundant"] += 1
            elif result["state"] == "UNKNOWN" and not result["review"]:
                value = True
                metadata["new"] += 1
            else:
                metadata["conflict_or_review"] += 1
        after.append(value)
    frozen = dict(reader630=before, with_identity=after)
    return dict(
        seal=digest(frozen),
        counts=metadata,
        scores=evaluate(frozen, labels(root, data)),
    )


def verdict(report, inc, diagnostic, stress):
    reasons = []
    base = inc["scores"]["reader630"]
    trial = inc["scores"]["with_identity"]
    if trial.get("correct", 0) <= base.get("correct", 0):
        reasons.append("no_incremental_correct")
    if trial.get("wrong", 0) > base.get("wrong", 0):
        reasons.append("new_error")
    if not diagnostic.get("replayed", 0):
        reasons.append("no_conditional_proof")
    if not stress["valid"] or stress["accepted"]:
        reasons.append("replay_safety")
    if report["scores"]["after"].get("wrong", 0):
        reasons.append("model_errors")
    return dict(blockers=reasons, status="retain" if reasons else "needs_review")


def final_run(root):
    ref = json.loads((DATA / "exam_structure708.json").read_bytes())
    reports = {
        "700": model_report(root),
        "703": proof_counts(root),
        "705": controls(root),
        "707": incremental(root),
    }
    for stage, report in reports.items():
        if report != ref[stage]:
            raise ValueError("performance drift at " + stage)
    return verdict(reports["700"], reports["707"], reports["703"], reports["705"])


# Current checkpoint
STAGE = 708


def measure(root):
    return final_run(root)


if __name__ == "__main__":
    import sys

    path = Path(sys.argv[1]).resolve()
    if not (path / "shortlist708.json").exists():
        prepare(path)
    print(json.dumps(measure(path), sort_keys=True))
