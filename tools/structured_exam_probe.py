"""Evaluation only. Bind two human annotations to the frozen direct-passage sample."""

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import sys

from .direct_exam_probe import (
    WEIGHTS,
    LocalModel,
    cache_key,
    digest,
    interpret,
    private,
    prompt,
    sample,
)

PINS = {
    "rules": "f420c052dc7c15cf1f9e48117504f67fd33f08113eb42136dc716f5173fd81cd",
    "claims": "da216484c13dfadb7b0886aa5545c1bb7af9591469adcfb59b044b7ae46d63cc",
}


def annotations(root, name):
    private(root)
    rows = json.loads((root / f"exam_structured_{name}.json").read_bytes())
    if len(rows) != 17 or digest(rows) != PINS[name]:
        raise ValueError("changed annotations")
    return rows


@dataclass(frozen=True)
class Frame:
    guards: tuple[str, ...]
    effects: tuple[str, ...]

    def render(self):
        def phrase(items):
            return ", ".join(
                x[1:] + (" 성립" if x[0] == "+" else " 불성립") for x in items
            )

        return (
            "조건 ["
            + phrase(self.guards)
            + "]일 때 효과 ["
            + phrase(self.effects)
            + "]"
        )


def bind(text, row, normalize=("guards", "effects")):
    if set(row) != {"guards", "effects", "digest"} or digest(text) != row["digest"]:
        raise ValueError("unbound annotation")

    def field(name):
        values = []
        for atom, a, b in row[name]:
            if (
                len(atom) < 2
                or atom[0] not in "+-"
                or not (0 <= a < b <= len(text))
                or not text[a:b].strip()
            ):
                raise ValueError("invalid span")
            values.append(
                atom if name in normalize else atom[0] + "".join(text[a:b].split())
            )
        if not values or len({v[1:] for v in values}) != len(values):
            raise ValueError("missing or duplicate atom")
        return tuple(values)

    return Frame(field("guards"), field("effects"))


def frames(root, cases, normalize=("guards", "effects")):
    laws = annotations(root, "rules")
    claims = annotations(root, "claims")
    core = {k: v for k, v in cases.items() if v[3] == "direct"}
    if claims.keys() != core.keys() or laws.keys() != {v[2].key for v in core.values()}:
        raise ValueError("misaligned sample")
    return {
        k: (bind(q.text, claims[k], normalize), bind(r.text, laws[r.key], normalize))
        for k, (_, q, r, _) in core.items()
    }


def jobs(pairs):
    result = {}
    for code, (claim, law) in pairs.items():
        text = prompt(claim.render(), material=law.render())
        if text.count("A 참 B 거짓") != 1:
            raise ValueError("unexpected prompt")
        result[code] = dict(
            direct=text, swapped=text.replace("A 참 B 거짓", "A 거짓 B 참")
        )
    return result


def predict(root, court, weights, out, arm):
    private(out)
    _, _, cases = sample(root, court)
    prompts = jobs(frames(root, cases))
    model = LocalModel(weights / WEIGHTS.WEIGHTS, 2, variant=WEIGHTS)
    for n, job in enumerate(prompts.values(), 1):
        text = job[arm]
        path = out / cache_key(text)
        if not path.exists():
            raw = model.infer(text)
            interpret(raw, text)
            with path.open("x") as f:
                json.dump(dict(raw=raw, digest=digest(raw)), f)
        print(arm, n, file=sys.stderr, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("root", "court", "weights", "out"):
        p.add_argument(arg, type=Path)
    p.add_argument("arm", choices=("direct", "swapped"))
    predict(**vars(p.parse_args()))
