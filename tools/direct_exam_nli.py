"""Private KLUE control for the same selected passages. No truncation, labels or fitting."""

import argparse
import json
from pathlib import Path

from law_rag.reasoning.exam_nli_model import KoreanNLI, REVISION
from .direct_exam_probe import sample, materials, digest, private, PLAN


def predict(root, court, weights, out):
    private(out)
    reader, _, cases = sample(root, court)
    model = KoreanNLI(weights)
    results = {}
    for code, sources in materials(reader, cases).items():
        results[code] = {}
        for name, text in sources.items():
            pair = (text, cases[code][1].text)
            prediction = (
                model.predict([pair])[0] if text else dict(label=None, hold="empty")
            )
            results[code][name] = dict(
                binding=digest([PLAN, REVISION, pair]), prediction=prediction
            )
    with (out / "klue.json").open("x") as f:
        json.dump(dict(data=results, checksum=digest(results)), f)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("root", "court", "weights", "out"):
        p.add_argument(arg, type=Path)
    predict(**vars(p.parse_args()))
