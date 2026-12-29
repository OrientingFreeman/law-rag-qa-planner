"""Fuse independent predictions and solve a single-key exam without opening the key."""

import argparse
import json
from pathlib import Path
import re
from law_rag.reasoning.exam_transfer import topic, compact
from law_rag.reasoning.exam_transfer_model import parse, PROMPT
from law_rag.reasoning.exam_evaluation import digest
from tools.transfer_exam import units, check, MANIFEST
from tools.run_transfer import save

MODES = ("prior", "local", "cited", "assisted")


def project(row, truths):
    """Unique selection or elimination. Unknowns stay unknown even on a solved question."""
    if len(units(row)) != len(truths) or any(t is not None and type(t) is not bool for t in truths):
        raise ValueError("invalid truth vector")
    head, *options = row
    stem, _, passage = head.partition("?")
    target = re.search(
        r"(옳지않은|적절하지않은|아닌|옳은|적절한|있는)(것은|(?:것)?만을모두고른것은)$",
        compact(stem),
    )
    if not target:
        return None
    wanted = target[1] not in ("옳지않은", "적절하지않은", "아닌")
    matches = []
    if passage.strip():
        if target[2] == "것은":
            return None
        marks = "ㄱㄴㄷㄹㅁㅂㅅㅇㅈㅊㅋㅌㅍㅎ"[: len(truths)]
        seen = set()
        for n, choice in enumerate(options, 1):
            keys = compact(choice).split(",")
            selected = frozenset(keys)
            if not selected <= set(marks) or len(keys) != len(selected) or selected in seen:
                return None
            seen.add(selected)
            if all(
                t is None or (m in selected) == (t == wanted)
                for m, t in zip(marks, truths, strict=True)
            ):
                matches.append(n)
    else:
        if target[2] != "것은":
            return None
        matches = [i for i, t in enumerate(truths, 1) if t is wanted]
        if not matches:
            matches = [i for i, t in enumerate(truths, 1) if t is None]
    return matches[0] if len(matches) == 1 else None


def resolve(mode, item, result):
    votes = {}
    if item["prior"] is not None:
        votes["prior"] = item["prior"]
    if mode != "prior" and item["literal"]:
        votes["literal"] = item["literal"]["truth"]
    if (
        mode in ("cited", "assisted")
        and result["truth"] is not None
        and (result["reference"] or mode == "assisted")
    ):
        votes["cited" if result["reference"] else "memory"] = result["truth"]
    if len(set(votes.values())) > 1:
        return None, "conflict"
    if not votes:
        return None, "held"
    return next(iter(votes.values())), next(iter(votes))


def freeze(batch, plan, requests, lines, model):
    if plan["batch"] != digest(batch):
        raise ValueError("wrong paper")
    outputs = parse(requests, lines)
    lookup = {r["id"]: r for r in requests}
    if set(outputs) != {i["id"] for g in plan["groups"] for i in g["items"]}:
        raise ValueError("different sets")
    results = {k: [] for k in MODES}
    for row, g in zip(batch["rows"], plan["groups"], strict=True):
        for body, item in zip(units(row), g["items"], strict=True):
            req = lookup[item["id"]]
            if (
                req["claim"] != body
                or req["context"] != topic(row[0])
                or int(req["as_of"][:4]) != batch["year"]
            ):
                raise ValueError("mixed inputs")
        for mode in results:
            judgments = [resolve(mode, i, outputs[i["id"]]) for i in g["items"]]
            truths = [t for t, _ in judgments]
            origins = [s for _, s in judgments]
            choice = (
                g["prior"]
                if mode == "prior"
                else (None if "conflict" in origins else project(row, truths))
            )
            results[mode].append(dict(choice=choice, truths=truths, origins=origins))
    return dict(
        batch=digest(batch),
        plan=digest(plan),
        requests=digest(requests),
        model=model,
        prompt=digest(PROMPT),
        responses=digest(outputs),
        results=results,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("paper", "plan", "requests", "responses", "output"):
        p.add_argument(name, type=Path)
    p.add_argument("--model", required=True)
    p.add_argument("--custom", action="store_true")
    a = p.parse_args()
    data = json.loads(a.paper.read_text())
    if not a.custom:
        check(data)
    plan = json.loads(a.plan.read_text())
    requests = json.loads(a.requests.read_text())
    if not a.custom:
        pins = json.loads(MANIFEST.with_name("exam_transfer_lock.json").read_text())
        if digest(plan) != pins["plan"] or digest(requests) != pins["requests"]:
            raise ValueError("benchmark inputs changed")
    result = freeze(
        data,
        plan,
        requests,
        a.responses.read_text().splitlines(),
        a.model,
    )
    save(a.output, result)
