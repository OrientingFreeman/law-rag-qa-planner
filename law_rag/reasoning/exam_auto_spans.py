"""Additional reviewed propositions with reproducible coordinates in public court records."""

from pathlib import Path
import json
from .exam_authorities import Unit
from .exam_excerpts import audit, FILE
from .exam_sources import fingerprint

PIN = "d83a6a3e1ecef3835ef6f084008f9ee6c633aa608231488121692288882ca16f"


def spans():
    rows = json.loads(FILE.with_name("exam_auto_spans.json").read_text(encoding="utf8"))
    if fingerprint(rows) != PIN:
        raise ValueError("unregistered source edits")
    return rows


def eligible(day, changed):
    for name, row in spans().items():
        if row["day"] <= day and row["ref"] not in changed:
            yield Unit(
                name,
                row["ref"],
                row["section"],
                row["text"],
                row["source"],
                row["day"],
                "precedent_review",
            )


def verify(directory):
    for row in spans().values():
        audit(row, (directory / (row["source"][1:] + ".html")).read_bytes())
    return len(spans())


if __name__ == "__main__":
    import sys

    print(verify(Path(sys.argv[1])))
