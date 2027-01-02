"""Answer-free inference for a separate, passage-selected development experiment."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

from law_rag.reasoning.auto570 import Rule, terms
from law_rag.reasoning.exam_live import LocalModel, RUNTIME
from law_rag.reasoning.model_isolation import MODELS, prompt, interpret
from law_rag.reasoning.replay630 import Reader
from .measure570 import DATA, RELEVANCE, digest
from .measure606 import inputs
from .prepare_doctrine194 import checked, PIN, private

PLAN = "8a3f12b8936df1d0c0f2aabacb9d0f20db139ecff65d9d26565dff4bd8edcd3a"
ABSTRACTS = "09651cdd6f557bb3f5eb4008603892c28a4f8159ed811ece846b570bd3de25c0"
WEIGHTS = MODELS["2b"]
ARMS = ("direct", "plain", "retrieved", "swapped", "control")


def selection():
    raw = (DATA / "exam_direct_spans.json").read_bytes()
    ref = json.loads((DATA / "exam_passage232_relevance.json").read_bytes())
    plan = json.loads(raw)
    if (
        sha256(raw).hexdigest() != PLAN
        or digest(ref) != RELEVANCE
        or len(ref) != 26
        or len(plan) != 26
        or set(ref.values()) != set(plan)
    ):
        raise ValueError("changed sample")
    return ref, plan


def abstracts():
    raw = (DATA / "exam_direct_abstracts.json").read_bytes()
    _, plan = selection()
    texts = json.loads(raw)
    if sha256(raw).hexdigest() != ABSTRACTS or set(texts) != {
        k for k, (_, _, scope) in plan.items() if scope == "direct"
    }:
        raise ValueError("changed abstract set")
    return texts


def passage(d, k, day, spec):
    start, end, _ = spec
    if not (d["day"] <= day and 0 <= start < end <= len(d["body"])):
        raise ValueError("wrong time or offsets")
    text = d["body"][start:end]
    if (
        not text.endswith(".")
        or text.strip() != text
        or (start and not d["body"][start - 1].isspace())
    ):
        raise ValueError("bad passage boundary")
    return Rule(k, d["day"], digest(d), start, text, "", text, ())


def sample(root, court):
    reader, packets = inputs(root, Reader)
    ref, plan = selection()
    docs = checked(court, PIN)
    cases = {}
    for year, _, groups in packets:
        for _, g in groups:
            for _, _, q in g:
                code = digest(q.text)
                if code not in ref:
                    continue
                if code in cases or q.context or q.hold or q.goal or q.topic:
                    raise ValueError("unexpected context")
                k = ref[code]
                d = docs[k]
                if k in reader.docs and any(
                    d[f] != reader.docs[k][f] for f in ("body", "day", "ref")
                ):
                    raise ValueError("source mismatch")
                r = passage(d, k, q.day, plan[k])
                if q.day >= reader.holds.get(d["ref"], "9999-12-31"):
                    raise ValueError("restricted evidence")
                cases[code] = (year, q, r, plan[k][2])
    if cases.keys() != ref.keys():
        raise ValueError("incomplete population")
    return reader, packets, cases


def best(reader, q):
    query = terms(q.text)
    for key in reader.rank(q):
        choices = [r for r in reader.rules[key] if reader.active(r, q.day)]
        if choices:

            def overlap(r):
                words = terms(r.text)
                return len(query & words) / max(1, len(query | words))

            return max(choices, key=overlap).text
    return ""


def materials(reader, cases):
    jobs = {}
    for code, (year, q, r, _) in cases.items():
        other = [v[2] for v in cases.values() if v[0] == year and v[2].key != r.key]
        other.sort(key=lambda rule: rule.key)
        control = next((s for s in other if s.key > r.key), other[0])
        jobs[code] = dict(
            direct=r.text, retrieved=best(reader, q), control=control.text
        )
    return jobs


def messages(reader, cases):
    jobs = {}
    summaries = abstracts()
    for code, passages in materials(reader, cases).items():
        q = cases[code][1]
        direct = prompt(q.text, material=passages["direct"])
        if direct.count("A 참 B 거짓") != 1:
            raise ValueError("unexpected prompt")
        jobs[code] = dict(
            direct=direct,
            plain=prompt(q.text),
            retrieved=prompt(q.text, material=passages["retrieved"]),
            swapped=direct.replace("A 참 B 거짓", "A 거짓 B 참"),
            control=prompt(q.text, material=passages["control"]),
        )
        if cases[code][2].key in summaries:
            jobs[code]["abstract"] = prompt(
                q.text, material=summaries[cases[code][2].key]
            )
    return jobs


def cache_key(text):
    return digest([PLAN, WEIGHTS.SHA256, RUNTIME, 2, text])


def predict(root, court, weights, out, arms=ARMS + ("abstract",)):
    private(out)
    reader, _, cases = sample(root, court)
    jobs = messages(reader, cases)
    llm = LocalModel(weights / WEIGHTS.WEIGHTS, 2, variant=WEIGHTS)
    for arm in arms:
        for n, job in enumerate(jobs.values(), 1):
            if arm not in job:
                continue
            text = job[arm]
            dest = out / cache_key(text)
            if not dest.exists():
                res = llm.infer(text)
                interpret(res, text)
                with dest.open("x") as f:
                    json.dump({"raw": res, "digest": digest(res)}, f)
            print(arm, n, file=sys.stderr, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("root", "court", "weights", "out"):
        p.add_argument(arg, type=Path)
    p.add_argument(
        "--arms", choices=ARMS + ("abstract",), nargs="+", default=ARMS + ("abstract",)
    )
    predict(**vars(p.parse_args()))
