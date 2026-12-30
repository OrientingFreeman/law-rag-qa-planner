"""Stress each newly used rule on its frozen source, without invoking retrieval or grading."""

import argparse, re
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from law_rag.reasoning.exam_scope_pairs import clean, project, ROLE
from law_rag.reasoning.exam_guard_proof import consequence, reference_class, statutory
from .run_proof175 import DATA, digest, read, save, freeze, truth, prior


def variants(text):
    yield "spacing", re.sub(r"\s+", "", text)
    yield "universal", "예외 없이 " + text
    yield "condition", "서면 신청이 있는 경우에만 " + text
    if match := re.search(ROLE, text):
        swap = "검사" if match[0] != "검사" else "법원"
        yield "participant", text[: match.start()] + swap + text[match.end() :]
    if match := re.search(r"[0-9]+", text):
        yield "number", text[: match.start()] + str(int(match[0]) + 1) + text[match.end() :]


def apply(p, sources, cert, text):
    key = p["ids"][0]
    laws = {k: clean(u["body"]) for k, u in sources.items() if k.startswith("cpa.")}
    units = {k: SimpleNamespace(text=u["body"], title=u["title"]) for k, u in sources.items()}
    # Inference already verifies the original authority and all companion sources.
    if key in laws:
        options = [f(key, clean(text), laws) for f in (statutory, reference_class)]
    else:
        binding = next(item for item in cert[key] if digest(item) == p["trace"][0]["certificate"])
        options = [project(binding, text, units), consequence(binding, clean(text), laws)]
    return next(
        (r[1] for r in options if r and r[0] == p["method"] and list(r[2]) == p["ids"][1:]), None
    )


def stress(folder, out):
    stats = {}
    trace = []
    for y in prior.YEARS:
        s = str(y % 100)
        r = read(out / ("experiment" + s))
        lock = read(DATA / f"exam_proof175_lock_{y}.json")
        packet = read(out / ("packet" + s))
        cert = read(out / ("check" + s))
        if (
            freeze(r) != lock
            or digest(packet) != lock["packet"]
            or digest(cert) != lock["certificates"]
        ):
            raise ValueError("unregistered trace")
        items = {item["id"]: item["input"] for item in packet}
        from law_rag.reasoning.exam_asof import versions

        edition = max(
            (doc for doc in versions(folder) if doc["day"] <= r["day"]), key=lambda d: d["day"]
        )
        for row in r["records"]:
            for c, log in zip(row["checks"], row["audit"], strict=True):
                if log["prior"] not in {"UNKNOWN", "CONDITIONAL"} or truth(c) is None:
                    continue
                item = items[log["id"]]
                for path in c["proofs"]:
                    sources = {
                        k: dict(
                            item["sources"][k], title=edition["rows"].get(k, {}).get("title", "")
                        )
                        for k in path["ids"]
                    }
                    text = item["claim"]
                    if apply(path, sources, cert["verified"], text) != truth(c):
                        raise ValueError("original unmatched")
                    for kind, new in variants(text):
                        result = apply(path, sources, cert["verified"], new)
                        metric = stats.setdefault(kind, Counter())
                        metric["tested"] += 1
                        metric["unchanged"] += result == truth(c)
                        metric["reversed"] += result is not None and result != truth(c)
                        metric["abstained"] += result is None
                        trace.append((log["id"], kind, digest(new), result))
    return dict(role="matched_rule_only", metrics=stats, trace=digest(trace))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("folder", "out"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    report = stress(a.folder, a.out)
    print(report)
    path = a.out / "variants"
    if path.exists():
        if read(path) != report:
            raise ValueError("changed variants")
    else:
        save(path, report)
