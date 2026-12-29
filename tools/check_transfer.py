"""Verify a private prediction record against the pre-score public lock and source PDFs."""

import argparse
import json
from pathlib import Path
from tools.transfer_exam import MANIFEST, extract, layout, digest, check, PAPER
from tools.score_transfer import score


def verify(paper, record, key):
    manifest = json.loads(MANIFEST.read_text())
    anchor = json.loads(MANIFEST.with_name("exam_transfer_lock.json").read_text())
    prediction = json.loads(record.read_text())
    if digest(prediction) != anchor["lock"]:
        raise ValueError("not the registered predictions")
    batch = check(
        dict(
            year=2024,
            rows=extract(layout(paper, PAPER), manifest["questions"]),
            overlaps=manifest["overlaps"],
        )
    )
    result = score(batch, prediction, anchor["lock"], key)
    expected = json.loads(MANIFEST.with_name("exam_transfer_results.json").read_text())
    if result != expected:
        raise ValueError("scoring drift")
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("paper", "record", "key"):
        p.add_argument(name, type=Path)
    args = p.parse_args()
    print(json.dumps(verify(args.paper, args.record, args.key), indent=2))
    print("PASS locked transfer")
