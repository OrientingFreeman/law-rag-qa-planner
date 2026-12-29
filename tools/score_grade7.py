"""Check a frozen prediction and the identity of the paper before extracting any answers."""

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
from tools.prepare_grade7 import BATCH, DAY, PAGE, questions
from tools.live_results import totals
from tools.verify_exam import MODES, lock, digest, save


def sheet(page):
    if sha256(page).hexdigest() != PAGE:
        raise ValueError("wrong source")
    text = page.decode()
    table = re.findall(r'<td class="ans">([①-④])</td>', text)
    marked = re.findall(r'<ol class="qc">(.*?)</ol>', text, re.S)
    indicators = [re.findall(r'<li class="ok"><span class="m">([①-④])</span>', s) for s in marked]
    if len(table) != 20 or indicators != [[x] for x in table]:
        raise ValueError("answer table and option marks disagree")
    return ["①②③④".index(x) + 1 for x in table]


def metrics(batch, run, keys, omit=()):
    rows = run["records"]
    if len(rows) != len(batch["rows"]) or len(rows) != len(keys):
        raise ValueError("incomplete exam")
    outputs = {k: totals([r[k] for r in rows], keys, omit) for k in MODES}
    subset = [(r, k) for i, (r, k) in enumerate(zip(rows, keys, strict=True), 1) if i not in omit]
    by_kind = {}
    for r, k in subset:
        c = by_kind.setdefault(r["review"]["kind"], Counter())
        c["questions"] += 1
        c["correct"] += r["integrated"] == k
    return dict(
        scores=outputs,
        retrieved=sum(bool(r["evidence"]) for r, _ in subset),
        fixed=sum(r["direct"] != k and r["integrated"] == k for r, k in subset),
        lost=sum(r["direct"] == k and r["integrated"] != k for r, k in subset),
        by_kind=by_kind,
    )


def score(batch, run, expected, path):
    if (
        digest(batch) != BATCH
        or run["batch"] != BATCH
        or run["date"] != DAY
        or len(run["records"]) != 20
        or lock(run) != expected
    ):
        raise ValueError("wrong batch or changed prediction")
    page = path.read_bytes()
    if questions(page) != batch["rows"]:
        raise ValueError("different paper")
    keys = sheet(page)
    return dict(
        source=PAGE,
        lock_digest=digest(expected),
        primary="integrated",
        overlap_count=len(batch["overlaps"]),
        all=metrics(batch, run, keys),
        distinct=metrics(batch, run, keys, batch["overlaps"]),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("batch", "predictions", "lock", "page", "output"):
        p.add_argument(key, type=Path)
    a = p.parse_args()
    data = [json.loads(f.read_text()) for f in (a.batch, a.predictions, a.lock)]
    save(a.output, score(*data, a.page))
