"""Four-way evidence reading. The local judge has no access to scoring or answer positions."""

from math import isfinite
from .exam_live import digest, probabilities
from .exam_decisions import layout_for, category
from .exam_generalization import remove_heading
from .exam_application import common
from .exam_independent import truth
from .exam_readings import coordinate
from .exam_modality import predicate
from .exam_elements import elements

OUTCOMES = ("supports", "refutes", "conditional", "insufficient")


def prompt(claim, source, day, kind, complete, context=""):
    if (
        not source.strip()
        or not claim.strip()
        or any("<|" in s for s in (claim, source, context, day))
    ):
        raise ValueError("invalid data")
    label = {"law": "조문", "case": "판례"}[kind] + ("" if complete else " 발췌")
    return (
        "<|im_start|>system\n한국 형사소송법 근거 검토. 주어진 근거에 한정해 진술의 요건·주체·예외와 결론을 비교한다. "
        "A 지지, B 반박, C 조건 추가 필요, D 판단 근거 부족. 한 글자만 답한다.<|im_end|>\n"
        f"<|im_start|>user\n기준일 {day}\n{label} {source}\n"
        + ("맥락 " + context + "\n" if context else "")
        + f"진술 {claim}<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
    )


def reading(raw, text):
    if (
        raw["prompt"] != digest(text)
        or type(raw["tokens"]) != int
        or not 0 < raw["tokens"] < 3072
        or len(raw["logits"]) != 4
        or not all(isfinite(x) for x in raw["logits"])
    ):
        raise ValueError("bad model binding")
    p = probabilities(raw["logits"])
    best = max(p)
    outcome = OUTCOMES[p.index(best)] if p.count(best) == 1 else "insufficient"
    return dict(
        outcome=outcome, p=[round(x, 8) for x in p], prompt=raw["prompt"], tokens=raw["tokens"]
    )


def route_jobs(report):
    # At most one secondary reading per proposition. Avoid spending inference on irrelevant hits.
    picks = sorted(
        {v["id"]: v for v in report["selected"].values()}.values(),
        key=lambda x: (-x["score"], x["id"]),
    )
    if not picks or picks[0]["score"] < 0.16:
        return []
    top = picks[0]
    other = [
        h
        for h in picks[1:]
        if h["excerpt"] != top["excerpt"]
        and h["score"] >= 0.20
        and (h["contrary"] or h["kind"] != top["kind"])
    ]
    return [top] + other[:1]


def plan(search, batch, base):
    for row, control in zip(batch["rows"], base["records"], strict=True):
        layout = layout_for(row)
        shared = common(row[0])
        context = " ".join(p for p in (category(row[0]), shared) if p)
        if layout.kind == "context" and not context:
            context = row[0].partition("?")[0]
        selected = []
        for label, t, c in zip(layout.labels, layout.claims, control["checks"], strict=True):
            if c["claim"] != digest([row[0], label, t]):
                raise ValueError("different claim")
            claim = remove_heading(t, layout)
            report = search.search(row[0], claim, context)
            report.update(
                claim=c["claim"],
                components=[digest(v) for v in coordinate(claim)],
                frame=elements(claim).fingerprint(),
                mode=predicate(claim).mode,
            )
            jobs = []
            if (
                not control["limits"]["conflict"]
                and control["limits"]["rule_choice"] is None
                and truth(c) is None
            ):
                for h in route_jobs(report):
                    text = prompt(
                        claim,
                        search.resolve(h),
                        search.index.day,
                        h["kind"],
                        h["complete"],
                        context,
                    )
                    jobs.append((h, text))
            selected.append((report, jobs))
        yield selected
