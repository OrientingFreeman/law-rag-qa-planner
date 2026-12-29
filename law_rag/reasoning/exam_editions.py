"""Explicit, independently dated versions for the Act, Rules and Jury Act."""

import re
from .exam_authorities import Unit
from .exam_provisions import NAMES, extract
from .exam_sources import Page, parse, fingerprint
from .exam_library import load_cache, CASE_PIN, extend_cases
from .exam_auto import Engine
from .exam_sources import load
from .exam_precedent_sources import load_cases

EDITIONS = {
    "001671": {"l199774": "2017-12-19", "l213019": "2019-12-31", "l281865": "2026-07-01"},
    "005988": {
        "l219867": "2020-06-26",
        "l228983": "2021-01-29",
        "l269633": "2025-02-28",
        "l286683": "2026-07-01",
        "l290807": "2026-10-02",
    },
    "010458": {"l195047": "2017-07-26", "l290679": "2026-10-02"},
}
LAW_PIN = "5bd1d7870826a3850f99ebad34859d5648bc479d15b0762b2584589674c022e0"


def read_editions(folder):
    data = {}
    for law, versions in EDITIONS.items():
        for key, expected in versions.items():
            raw = (folder / (key + ".html")).read_bytes()
            if law == "001671":
                doc = parse(key, raw)
            else:
                day, rows = extract(raw, key, law)
                page = Page()
                page.feed(raw.decode("utf8"))
                page.close()
                titles = {}
                for kind, _, s in page.rows:
                    if kind == "pty1_p4":
                        m = re.match(r"제(\d+)조(?:의(\d+))?\s*(?:\(([^()]*)\))?", s)
                        number = m[1] + ("-" + m[2] if m[2] else "")
                        titles[number] = m[3] or ""
                doc = dict(day=day, id=key, rows=rows, titles=titles)
            if doc["day"] != expected:
                raise ValueError("wrong effective date")
            data[key] = dict(doc, law=law)
    return data


def supplements(versions, day):
    for law in ("005988", "010458"):
        eligible = [d for d in versions.values() if d["law"] == law and d["day"] <= day]
        if not eligible:
            continue
        eligible.sort(key=lambda x: x["day"])
        current = eligible[-1]
        for n, text in current["rows"].items():
            if not text or text.startswith("삭제"):
                continue
            article, para = n.split(".")
            ref = (
                NAMES[law] + " 제" + article.replace("-", "조의") + ("" if "-" in article else "조")
            )
            if para != "0":
                ref += f" 제{para}항"
            changes = tuple(d["id"] for d in eligible[:-1] if d["rows"].get(n) != text)
            yield Unit(
                "law." + law + "." + n,
                ref,
                current["titles"][article],
                text,
                current["id"],
                current["day"],
                "discovery",
                previous=changes,
            )


def build(bank, cases, supplement, expansion, extra, laws, day):
    versions = load_cache(laws, LAW_PIN)
    docs = (
        load(bank)
        | load_cases(cases)
        | load_cases(supplement, supplement=True)
        | load_cases(expansion, expansion=True)
    )
    docs.update({k: d for k, d in versions.items() if d["law"] == "001671"})
    engine = Engine(docs, day)
    extend_cases(engine, load_cache(extra, CASE_PIN))
    prior = {u.text for u in engine.sources.values() if u.key.startswith("rule.")}
    for u in supplements(versions, day):
        if u.text not in prior:
            engine.sources[u.key] = u
    return engine
