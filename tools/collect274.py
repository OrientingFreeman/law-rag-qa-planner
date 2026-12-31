"""Run the source-only first pass, without reading scores or historical predictions."""

from pathlib import Path
from hashlib import sha256
import argparse
from . import fresh268 as src
from .fresh268 import (
    YEARS,
    read,
    checked,
    persist,
    digest,
    private,
    Book,
    Timeline,
    validate,
    layout_for,
    assertions,
    versions,
    AsOf,
    corpus,
    metadata,
    Synthesis,
    Fresh,
    LINKS,
    INVENTORY,
    revision_index,
    NOTE_PIN,
    enactment,
)
from .run_doctrine194 import revision_notes, NOTES_PIN
from law_rag.reasoning.integrated274_core import Query, Core


def code():
    root = Path(__file__).resolve().parents[1]
    return digest(
        [
            src.code(),
            [
                sha256(p.read_bytes()).hexdigest()
                for p in (Path(__file__), root / "law_rag/reasoning/integrated274_core.py")
            ],
        ]
    )


def tasks(batch):
    stream = iter(assertions(batch))
    items = []
    for row in batch["rows"]:
        layout = layout_for(row)
        for _ in layout.labels:
            _, data = next(stream)
            items.append(Query.parse(row[0], layout, data))
    if next(stream, None) is not None:
        raise ValueError("extra assertion")
    return items


def subjects(pool, y):
    if y not in YEARS or YEARS != (2019, 2020):
        raise ValueError("development only")
    batch = read(pool / str(y))
    if batch["year"] != y:
        raise ValueError("different year")
    return batch, validate(batch)


def system(folder, links, day):
    return Synthesis(
        AsOf(corpus(folder, day), versions(folder)),
        metadata(folder),
        checked(links / "opinion_links", LINKS),
    )


def collect(folder, pool, rules, links, court, supplement, source, out, reverse=False):
    private(out)
    docs, laws, history, cases, warnings, decisions = src.materials(
        folder, pool, court, supplement, source
    )
    inventory = checked(rules / "opinions", INVENTORY)
    html = (folder / "editions/l199774.html").read_text(encoding="utf8")
    notes = revision_index(html, laws["l199774"])
    revisions = revision_notes(html, laws["l199774"])
    if digest(notes) != NOTE_PIN or digest(revisions) != NOTES_PIN:
        raise ValueError("changed history")
    for y in YEARS:
        batch, day = subjects(pool, y)
        # Expansion needs a continuous edition history, not just the current statute.
        timeline = Timeline(docs, day, versions(folder), warnings, revisions)
        book = Book(timeline, history)
        core = Core(
            Fresh(
                book,
                laws,
                cases,
                warnings,
                inventory,
                notes,
                enactment(folder / "archive"),
                decisions,
                system(folder, links, day),
            )
        )
        print(day, "ready", flush=True)
        items = tasks(batch)
        answers = {}
        for q in reversed(items) if reverse else items:
            result = core.search(q)
            if answers.setdefault(q.key, result) != result:
                raise ValueError("non-repeatable query")
        persist(out / f"channels{y}", dict(code=code(), day=day, answers=answers))
        del core, book, timeline


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "pool", "rules", "links", "court", "supplement", "source", "out"):
        p.add_argument(name, type=Path)
    p.add_argument("--reverse", action="store_true")
    collect(**vars(p.parse_args()))
