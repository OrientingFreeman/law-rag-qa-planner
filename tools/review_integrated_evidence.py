"""Offline evidence review or answer-free Legal Choices triage."""

import argparse
import json
from pathlib import Path

from law_rag.reasoning.integrated_choices import PILOTS, audit, compare_pilots
from law_rag.reasoning.integrated_evidence import assess
from .evidence_cli import records


def _read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser(description="형사소송법 통합 증거 검토")
    modes = parser.add_subparsers(dest="mode", required=True)
    single = modes.add_parser("assess")
    single.add_argument("facts", type=Path)
    single.add_argument("--graph", action="store_true")
    batch = modes.add_parser("audit")
    batch.add_argument("questions", type=Path)
    batch.add_argument("concepts", type=Path)
    batch.add_argument("--pilots", type=Path)
    out = batch.add_mutually_exclusive_group()
    out.add_argument("--summary", action="store_true")
    out.add_argument("--jsonl", action="store_true")
    args = parser.parse_args()
    try:
        if args.mode == "assess":
            review = assess(**_read(args.facts))
            result = review.graph().to_dict() if args.graph else review.to_dict()
        else:
            result = audit(records(args.questions), records(args.concepts))
            if args.pilots:
                if args.jsonl:
                    parser.error("--pilots requires report or summary output")
                result["pilots"] = compare_pilots(
                    result,
                    {
                        key: _read(args.pilots / f"{prefix}_review_pilot.json")
                        for key, prefix in PILOTS.items()
                    },
                )
            if args.jsonl:
                for row in result["rows"]:
                    print(json.dumps(row, ensure_ascii=False, sort_keys=True))
                return
            if args.summary:
                result.pop("rows")
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
