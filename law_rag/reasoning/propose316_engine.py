"""316. Replay isolated proposals into separate, non-bootstrapping proof indices."""

from collections import Counter, defaultdict
from copy import copy
from .exam_live import digest
from .propose316_plan import packet, titles
from .propose316_local import ARMS, MODELS, RUNTIME
from .propose316_match import lexical
from .propose316_gate import verify
from .propose316_extract import parse_record, extract, expected
from .propose316_concepts import Vocabulary

METHODS = ("lexical", "ontology", *ARMS, "cascade", "consensus")


def readings(plan, traces):
    if set(traces) != set(ARMS):
        raise ValueError("missing comparison")
    result = {key: {} for key in plan}
    for arm, data in traces.items():
        meta = dict(
            model=arm,
            weights=MODELS[arm].SHA256,
            runtime=RUNTIME,
            threads=4,
            plan=digest(plan),
        )
        if (
            set(data) != set(meta) | {"records"}
            or any(data[k] != v for k, v in meta.items())
            or set(data["records"]) != set(plan)
        ):
            raise ValueError("different model, prompt plan or coverage")
        for k, task in plan.items():
            result[k][arm] = parse_record(task, data["records"][k])
    return result


def propose(task, vocab, models):
    small, large = models["2b"], models["9b"]
    return dict(
        lexical=lexical(task),
        ontology=vocab.propose(task),
        **models,
        cascade=small if all(small) else large,
        consensus=small if small == large else (0, 0, ""),
    )


def check(index, row, task, labels, names, law_book, graph):
    r = row.r
    obj = extract(index.book.tl.docs[r.key], (r.start, r.end), task, labels)
    return verify(index, row, task, obj, names, law_book, graph)


def ceiling(statuses):
    if "accepted" in statuses:
        return "accepted"
    if "no_independent_support" in statuses:
        return "lacks_support"
    if set(statuses) <= {"unlisted", "ambiguous", "summary", "precedence", "unparsed"}:
        return "unbound"
    return "history_blocked"


def build(index, graph, law_book, plan, models):
    book = index.book
    names = titles(book)
    vocab = Vocabulary(book)
    selected, sweep, eligible = {}, {}, Counter()
    for row, _ in index.reviews:
        value = packet(row, book, names)
        if not value:
            continue
        key, task = value
        eligible[task["kind"]] += 1
        if key in plan and task == plan[key]:
            if key in selected:
                raise ValueError("duplicate source")
            selected[key] = (row, task)
        if task["kind"] == "implicit":
            # Exhaust every in-plan title, assuming perfect structural agreement.
            # This diagnostic never contributes a holding to a proof index.
            sweep[key] = [
                check(index, row, task, (*expected(row.p), a), names, law_book, graph)[
                    0
                ]
                for a in task["options"]
            ]
    if set(models) != set(plan):
        raise ValueError("partial model coverage")
    views = {}
    for method in METHODS:
        target = copy(index)
        target.index = defaultdict(list, {k: list(v) for k, v in index.index.items()})
        views[method] = target
    decisions = {}
    for key, (row, task) in sorted(selected.items()):
        choices = propose(task, vocab, models[key])
        hints = vocab.hints(task)
        outcomes = {}
        for method, labels in choices.items():
            state, units = "control", []
            if task["kind"] == "implicit":
                state, units = check(index, row, task, labels, names, law_book, graph)
                if state == "accepted":
                    target = views[method].index[row.p.key]
                    if not units or any(r == row.r for _, r, _ in target):
                        raise ValueError("empty or duplicate proof")
                    target.append((row.p, row.r, units))
                    target.sort(key=lambda t: (t[1].key, t[1].start))
            outcomes[method] = dict(labels=labels, state=state, proof=digest(units))
        decisions[key] = dict(kind=task["kind"], outcomes=outcomes, hints=hints)
    # Capture the direct source references for subsequent grading only.
    references = {}
    for key, (row, task) in sorted(selected.items()):
        references[key] = dict(
            structure=expected(row.p),
            article=row.link.body[0].unit.article if task["kind"] == "masked" else "",
        )
    return views, dict(
        eligible=eligible,
        vocabulary=vocab.manifest,
        missed=len(plan) - len(selected),
        decisions=decisions,
        references=references,
        sweep=sweep,
    )
