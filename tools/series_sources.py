"""Prepare private, dated material once. Never store exam answers here."""

import json
from pathlib import Path
from .run_issue486 import DAYS, core, digest, build, Matcher
from law_rag.reasoning.ratio396_read import contested
from law_rag.reasoning.series import provision as statute
from law_rag.reasoning.bridge328_index import current


def snapshot(idx):
    book = idx.book
    cases = {}
    for key, d in sorted(book.tl.docs.items()):
        if not contested(d, idx, key):
            cases[key] = d
    laws = {}
    for k in book.current["rows"]:
        pair = statute(idx, k)
        if pair:
            laws[k] = pair
    for family in ("rules", "jury"):
        ed = current(idx.laws, family, book.day)
        if ed:
            for key in ed.rows:
                k = family + "." + key
                if pair := statute(idx, k):
                    laws[k] = pair
    return dict(day=book.day, cases=cases, laws=laws)


def prepare(folder, pool, root, year):
    idx, info = build(folder, pool, root, DAYS[year], Matcher, False)
    base = core.read(root / "port/normal" / f"port{year}")
    if info != base["info"]:
        raise ValueError("changed source inventory")
    data = snapshot(idx)
    directory = root / "series" / str(year)
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    manifest = {"day": data["day"], "laws": data["laws"], "cases": {}}
    for k, d in data["cases"].items():
        if not k.isalnum():
            raise ValueError("invalid key")
        manifest["cases"][k] = digest(d)
        (directory / k).write_text(json.dumps(d, ensure_ascii=False))
    (directory / "manifest").write_text(json.dumps(manifest, ensure_ascii=False))
    print(year, digest(manifest), flush=True)


if __name__ == "__main__":
    import sys

    prepare(*(Path(v) for v in sys.argv[1:4]), int(sys.argv[4]))
