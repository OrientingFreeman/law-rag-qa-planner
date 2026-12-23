"""Offline CLI. stdout contains no book pages, question text, learner data or answer keys."""

import argparse
import json
from pathlib import Path

from law_rag.reasoning.hearsay import StatementUse, assess
from law_rag.reasoning.hearsay_choices import audit, compare_pilot


def records(path):
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            if line.strip():
                yield json.loads(line)


def main():
    parser = argparse.ArgumentParser(description="전문법칙 조건 검토 및 기출 쟁점 후보 생성")
    commands = parser.add_subparsers(dest="mode", required=True)
    single = commands.add_parser("assess")
    single.add_argument("facts", type=Path)
    single.add_argument("--graph", action="store_true")
    batch = commands.add_parser("audit")
    batch.add_argument("questions", type=Path)
    batch.add_argument("concepts", type=Path)
    batch.add_argument("--pilot", type=Path)
    batch.add_argument("--summary", action="store_true")
    args = parser.parse_args()
    try:
        if args.mode == "assess":
            result = assess(StatementUse(**json.loads(args.facts.read_text(encoding="utf-8"))))
            data = result.graph().to_dict() if args.graph else result.to_dict()
        else:
            data = audit(records(args.questions), records(args.concepts))
            if args.pilot:
                data["pilot"] = compare_pilot(data, json.loads(args.pilot.read_text(encoding="utf-8")))
            if args.summary:
                data.pop("rows")
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        parser.error(str(exc))
    print(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
