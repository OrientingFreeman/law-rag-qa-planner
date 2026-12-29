"""Offline single-key inference. No answer keys or model replies are accepted."""

import argparse
import json
from pathlib import Path
from law_rag.reasoning.exam_evaluation import digest
from law_rag.reasoning.exam_auto import Engine
from tools.exam_independent import assessed
from tools.freeze_transfer import project
from tools.run_transfer import save, load, load_cases, AuthorityIndex, PrecedentIndex, probe


def prepare(batch, docs, cases, extra):
    if set(batch) - {"rows", "year", "overlaps"} or type(batch["year"]) != int:
        raise ValueError("answer-free input required")
    year = batch["year"]
    answers = []
    result = probe(
        batch["rows"],
        year,
        raw_paper=True,
        bank=AuthorityIndex(docs, year),
        precedents=PrecedentIndex(cases, year),
        supplement=extra,
        reviewed_rules=True,
        authority_trace=True,
        on_frozen=answers.extend,
    )
    trace = iter(result["authority_trace"])
    groups = []
    for n, row in enumerate(batch["rows"], 1):
        prior = []
        blocked = []
        for _ in assessed(row):
            t = next(trace)
            if not t["unit"].startswith(f"probe-{n}:"):
                raise ValueError("trace mismatch")
            prior.append(t.get("truth"))
            blocked.append("conflict" in str(t.get("hold") or ""))
        groups.append(dict(prior=prior, blocked=blocked, choice=dict(answers).get(n)))
    if (
        next(trace, None) is not None
        or sum(t is not None for g in groups for t in g["prior"]) != result["proposed"]
    ):
        raise ValueError("baseline drift")
    return dict(batch=digest(batch), groups=groups)


def solve(row, group, engine=None):
    stem, _, context = row[0].partition("?")
    supported = not context.strip() or context.strip().startswith("ㄱ.")
    truths = []
    audit = []
    conflict = False
    for claim, prior, blocked in zip(assessed(row), group["prior"], group["blocked"], strict=True):
        proofs = engine.prove(stem, claim) if engine and supported and not blocked else []
        votes = {p["truth"] for p in proofs}
        if prior is not None:
            votes.add(prior)
        conflict |= blocked or len(votes) > 1
        truths.append(next(iter(votes)) if len(votes) == 1 else None)
        audit.append(proofs)
    choice = group["choice"]
    if conflict:
        choice = None
    elif not choice and supported:
        # A category in the positive stem supplies the predicate for each document.
        projected = row
        if context.strip() and stem.replace(" ", "").endswith(
            "당연히증거능력이있는서류만을모두고른것은"
        ):
            projected = ["옳은 것만을 모두 고른 것은?" + context, *row[1:]]
        choice = project(projected, truths)
    return dict(choice=choice, truths=truths, proofs=audit, conflict=conflict)


def predict(batch, baseline, engine=None):
    if baseline["batch"] != digest(batch):
        raise ValueError("unrelated baseline")
    records = [
        solve(row, group, engine)
        for row, group in zip(batch["rows"], baseline["groups"], strict=True)
    ]
    return dict(batch=digest(batch), baseline=digest(baseline), records=records)


def rank_remaining(batch, run, archive):
    from tools.train_exam_ranker import train

    if digest(batch) != run["batch"]:
        raise ValueError("ranker cohort mismatch")
    model = train(archive, batch["year"], batch["rows"])
    return dict(
        run,
        training=dict(examples=model.n, digest=model.corpus),
        estimates=[
            model.estimate(row, record)
            for row, record in zip(batch["rows"], run["records"], strict=True)
        ],
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("batch", "bank", "cases", "supplement", "output"):
        p.add_argument(k, type=Path)
    p.add_argument("--date", required=True)
    p.add_argument("--historical-db", type=Path)
    a = p.parse_args()
    batch = json.loads(a.batch.read_text())
    docs = load(a.bank)
    cases = load_cases(a.cases)
    extra = load_cases(a.supplement, supplement=True)
    baseline = prepare(batch, docs, cases, extra)
    if int(a.date[:4]) != batch["year"]:
        raise ValueError("wrong year")
    run = predict(batch, baseline, Engine(docs | cases | extra, a.date))
    if a.historical_db:
        run = rank_remaining(batch, run, a.historical_db)
    save(a.output, run)


if __name__ == "__main__":
    main()
