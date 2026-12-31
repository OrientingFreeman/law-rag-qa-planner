"""255. Private, article-disjoint counterfactuals. No exam text, keys or predictions."""

from pathlib import Path
import argparse
import re

from law_rag.reasoning.exam_nli_model import KoreanNLI, FILES, REVISION
from .challenge_semantics256 import authored
from .run_reuse250 import load_cache, LAW_PIN, private, digest, persist

SUFFIXES = {
    "할 수 있다.": ("하는 것이 허용된다.", "하는 것이 가능하다.", "할 수 없다."),
    "할 수 없다.": ("할 수 없는 것이다.", "하는 것은 허용되지 않는다.", "할 수 있다."),
    "하여야 한다.": ("할 의무가 있다.", "할 의무를 진다.", "할 의무가 없다."),
}
ACTORS = {
    "법원은": "검사는",
    "검사는": "피고인은",
    "피고인은": "검사는",
    "변호인은": "재판장은",
    "재판장은": "변호인은",
    "증인은": "법원은",
}
EXCLUDE = re.compile(
    r"제[0-9]+[조항]|전항|전조|또는|거나|아니|다만|의하여서는|[.] |한하여|에만|에도|없이는|아닌|전2항|준용|각호"
)


def sources(folder):
    laws = load_cache(folder / "laws", LAW_PIN)
    version = max(
        (v for v in laws.values() if v["law"] == "001671" and v["day"] <= "2020-09-26"),
        key=lambda v: v["day"],
    )
    chosen = {}
    used = set()
    for key, row in sorted(version["rows"].items(), key=lambda x: digest(x[0])):
        raw = row["text"]
        article = key.split(".")[1]
        if (
            row.get("caution")
            or row.get("items")
            or len(raw) > 90
            or EXCLUDE.search(raw)
            or not raw.endswith(tuple(SUFFIXES))
            or article in chosen
            or raw in used
        ):
            continue
        chosen[article] = (key, raw)
        used.add(raw)
    if len(chosen) < 120:
        raise ValueError("insufficient independent articles")
    return list(chosen.values())[:120]


def variants(text):
    suffix = next(s for s in SUFFIXES if text.endswith(s))
    body = text[: -len(suffix)]
    simple, novel, flip = SUFFIXES[suffix]
    yield "modal", text, body + simple, "entailment"
    yield "alternate", text, body + novel, "entailment"
    yield "reverse", text, body + flip, "contradiction"
    # Added restrictions exist in the synthetic premise only.
    yield "exception", "특별한 사정이 없는 한 " + text, text, "neutral"
    yield "condition", "신청이 있는 경우에는 " + text, text, "neutral"
    for src, tgt in ACTORS.items():
        if text.startswith(src + " "):
            yield "actor", text, tgt + text[len(src) :], "neutral"
    if re.search(r"\d+(?:일|시간|개월|년)", text):
        yield "time", text, re.sub(
            r"(\d+)(?=일|시간|개월|년)", lambda m: str(int(m[1]) + 1), text, count=1
        ), "neutral"


def cases(folder):
    pairs = {}
    for i, (key, raw) in enumerate(sources(folder)):
        for kind, p, h, label in variants(raw):
            identity = digest([p, h])
            if identity in pairs:
                raise ValueError("duplicate pair")
            pairs[identity] = ("dev" if i < 20 else "evaluation", key, kind, p, h, label)
    for row in authored():
        key = digest(row[3:5])
        if key in pairs:
            raise ValueError("overlap with authored challenge")
        pairs[key] = row
    return pairs


def classify(folder, model, out):
    private(out)
    data = cases(folder)
    nli = KoreanNLI(model)
    outputs = {}
    keys = sorted(data, key=lambda k: (len(data[k][3]) + len(data[k][4]), k))
    for i in range(0, len(keys), 64):
        group = keys[i : i + 64]
        labels = nli.predict([(data[k][3], data[k][4]) for k in group])
        outputs.update({k: r["label"] for k, r in zip(group, labels, strict=True)})
        print(i + len(group), flush=True)
    persist(out / "klue", dict(model=REVISION, files=FILES, labels=outputs))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("folder", "model", "out"):
        p.add_argument(name, type=Path)
    classify(**vars(p.parse_args()))
