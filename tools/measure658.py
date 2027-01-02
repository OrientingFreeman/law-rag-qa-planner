"""Private blind review of 650 candidates. Publish counts only."""

from collections import Counter
from pathlib import Path
import json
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


from law_rag.reasoning import evidence658 as eng


def diagnose(root, work):
    docs, h = sources(root)
    rows = cases(work)
    groups = notes_for(work, rows)
    summary = Counter()
    for row, t in zip(rows, groups, strict=True):
        keys = available(row, docs, h)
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


def signals(root, work):
    rows, docs, results = variants(root, work)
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
