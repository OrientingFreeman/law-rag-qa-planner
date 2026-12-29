"""Create auditable, date-filtered soft features separately from model inference."""

import argparse
import json
from pathlib import Path

from law_rag.reasoning.exam_auto import Engine
from law_rag.reasoning.exam_contrast import Contrasts, direction
from tools.auto_exam import prepare, predict, load, load_cases, save, digest
from tools.live_exam import inputs
from tools.train_exam_ranker import train


def signals(row, record, model, index):
    positive = direction(row)
    history = [0.0] * 4
    matches = [None] * 4
    eligible = [True] * 4
    if positive is not None:
        sign = 1 if positive else -1
        history = [sign * model.score(option) for option in row[1:]]
        matches = [index.feature(option) for option in row[1:]]
        eligible = [t is None or t is positive for t in record["truths"]]
        if len(eligible) != 4:
            raise ValueError("unexpected truth positions")
    return dict(
        rule=record["choice"],
        conflict=record["conflict"],
        eligible=eligible,
        history=history,
        matches=matches,
        positive=positive,
    )


def build(batch, bank, cases, supplement, archive, day):
    inputs(batch)
    if int(day[:4]) != batch["year"]:
        raise ValueError("date mismatch")
    docs = load(bank)
    case = load_cases(cases)
    extra = load_cases(supplement, supplement=True)
    engine = Engine(docs | case | extra, day)
    base = prepare(batch, docs, case, extra, day)
    prior = predict(batch, base, engine)
    model = train(archive, batch["year"], batch["rows"])
    index = Contrasts(engine)
    records = [
        signals(r, record, model, index)
        for r, record in zip(batch["rows"], prior["records"], strict=True)
    ]
    estimates = [
        model.estimate(r, record, index)
        for r, record in zip(batch["rows"], prior["records"], strict=True)
    ]
    baseline = dict(
        prior, training=dict(examples=model.n, digest=model.corpus), estimates=estimates
    )
    return dict(
        batch=digest(batch),
        prior=digest(baseline),
        date=day,
        training=baseline["training"],
        records=records,
        previous=[
            r["rule"] or (e["candidate"] if e else None)
            for r, e in zip(records, estimates, strict=True)
        ],
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("batch", "bank", "cases", "supplement", "archive", "output"):
        p.add_argument(arg, type=Path)
    p.add_argument("--date", required=True)
    a = p.parse_args()
    save(
        a.output,
        build(json.loads(a.batch.read_text()), a.bank, a.cases, a.supplement, a.archive, a.date),
    )


if __name__ == "__main__":
    main()
