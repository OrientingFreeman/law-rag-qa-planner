"""263. Rebuild deterministic evidence from source files only, in a separate process."""

import argparse
from pathlib import Path
from hashlib import sha256
from collections import Counter

from . import run_ground262 as base
from .run_ground262 import (
    private,
    read,
    persist,
    digest,
    load_cache,
    LAW_PIN,
    checked,
    PIN,
    SUPPLEMENT,
    HISTORY,
    load_pool,
    load,
    Book,
    Timeline,
    validate,
    assertions,
    layout_for,
)
from .run_rules186 import INVENTORY
from .run_rebuttal181 import category, SECONDARY, requested, allegations
from .run_logic210 import revision_index, NOTE_PIN
from .run_compound244 import enactment
from .restore_proofs187 import AsOf, corpus, versions, Synthesis, metadata, PIN as LINKS
from law_rag.reasoning.trial268_fresh import Fresh

YEARS = (2019, 2020)


def code():
    root = Path(__file__).resolve().parents[1]
    return digest(
        [
            base.code(),
            {
                p.name: sha256(p.read_bytes()).hexdigest()
                for p in (root / "tools/fresh268.py", root / "law_rag/reasoning/trial268_fresh.py")
            },
        ]
    )


def materials(folder, pool, court, supplement, source):
    docs = checked(court / "court", PIN)
    extra = checked(supplement / "supplement", SUPPLEMENT)
    if docs.keys() & extra.keys():
        raise ValueError("duplicate judgment")
    docs.update(extra)
    laws = load_cache(folder / "laws", LAW_PIN)
    history = checked(folder / "historical", HISTORY)
    history += [v for v in laws.values() if v["law"] == "001671" and v["day"] > history[-1]["day"]]
    data = load_pool(pool)
    return docs, laws, history, data["cases"], data["warnings"], load(source)


def queries(batch):
    stream = iter(assertions(batch))
    for row in batch["rows"]:
        layout = layout_for(row)
        blocked = bool(
            not layout.patterns
            or category(row[0])
            or "가장" in row[0]
            or set(requested(row[0])) & (SECONDARY | {"constitutional"})
        )
        for _ in layout.labels:
            key, data = next(stream)
            yield key, data, blocked or bool(allegations(data["claim"]))


def run(engine, batch):
    # Use a single constant label. Real option labels are attached only during assembly.
    decisions = {}
    for k, d, blocked in queries(batch):
        c, log = engine.decide(d["claim"], d["context"], blocked=blocked)
        if k in decisions or c["claim"] != digest([d["claim"], d["context"], d["day"]]):
            raise ValueError("detached or duplicate query")
        decisions[k] = dict(check=c, log=log)
    return dict(batch=digest(batch), day=validate(batch), code=code(), decisions=decisions)


def replay(folder, pool, rules, links, court, supplement, source, out):
    private(out)
    docs, laws, history, cases, warnings, decisions = materials(
        folder, pool, court, supplement, source
    )
    inventory = checked(rules / "opinions", INVENTORY)
    notes = revision_index(
        (folder / "editions/l199774.html").read_text(encoding="utf8"), laws["l199774"]
    )
    if digest(notes) != NOTE_PIN:
        raise ValueError("changed law")
    for y in YEARS:
        batch = read(pool / str(y))
        day = validate(batch)
        if batch["year"] != y:
            raise ValueError("wrong year")
        book = Book(Timeline(docs, day, [], warnings), history)
        system = Synthesis(
            AsOf(corpus(folder, day), versions(folder)),
            metadata(folder),
            checked(links / "opinion_links", LINKS),
        )
        engine = Fresh(
            book,
            laws,
            cases,
            warnings,
            inventory,
            notes,
            enactment(folder / "archive"),
            decisions,
            system,
        )
        print(y, "ready", flush=True)
        result = run(engine, batch)
        print(Counter(x["log"]["stop"] for x in result["decisions"].values()), flush=True)
        persist(out / f"fresh{y}", result)
        del engine, book, system


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "pool", "rules", "links", "court", "supplement", "source", "out"):
        p.add_argument(name, type=Path)
    replay(**vars(p.parse_args()))
