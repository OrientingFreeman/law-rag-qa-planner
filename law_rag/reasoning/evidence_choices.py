"""Read-only joins and issue label checks for Legal Choices exports."""

import re
from collections import Counter
from datetime import date

from .evidence_review import EFFECTIVE, CHECKED


class SegmentationReview(ValueError):
    """A valid export whose propositions cannot be split safely."""


def _units(row):
    units = row["units"]
    if any(u.get("kind") == "context" for u in units):
        raise SegmentationReview("unsegmented context requires manual review")
    if not units or len({u["id"] for u in units}) != len(units):
        raise ValueError("empty or duplicate units")
    if any(not u["id"].startswith(row["question_id"] + ":") or not u["body"].strip() for u in units):
        raise ValueError("invalid unit")
    marks = [re.sub(r"\s+", "", u["body"]) for u in units]
    symbolic = [bool(re.fullmatch("[○◯×✕OX]+", m)) for m in marks]
    if not any(symbolic):
        for u in units:
            yield u["id"], u["body"], "export"
        return
    # Derived identifiers must never be posted back as original option IDs.
    clauses = re.split(r"(?m)^\s*([ㄱ-ㅎ])[.]\s*", row.get("passage", ""))
    labels = clauses[1::2]
    if (
        not all(symbolic)
        or clauses[0].strip()
        or not labels
        or labels != list("ㄱㄴㄷㄹㅁㅂㅅㅇㅈㅊㅋㅌㅍㅎ"[: len(labels)])
        or any(len(m) != len(labels) for m in marks)
    ):
        raise SegmentationReview("ambiguous symbolic options")
    for label, part in zip(labels, clauses[2::2]):
        body = part.split("[[밑줄]]")[0].strip()
        if not body:
            raise SegmentationReview("empty clause")
        yield row["question_id"] + ":derived:" + label, body, "passage"


def _key(row):
    if not all(isinstance(row[k], str) and row[k].strip() for k in ("release", "question_id")):
        raise ValueError("missing release or question ID")
    return row["release"], row["question_id"]


def audit_topic(questions, concepts, *, topic, suggest, checked=CHECKED):
    wanted = set()
    for c in concepts:
        if c["schema"] != "legal_choices.concept.v1":
            raise ValueError("unknown concept export")
        if c["concept_id"] == topic and c["primary"] is True and c["ready"] is True:
            key = _key(c)
            if key in wanted or c["subject"] != "형사소송법":
                raise ValueError("duplicate or unexpected concept")
            wanted.add(key)
    if not wanted:
        raise ValueError(f"no eligible {topic} questions")
    seen, rows = set(), []
    for q in questions:
        if q["schema"] != "legal_choices.retrieval.v1":
            raise ValueError("unknown retrieval export")
        key = _key(q)
        if key not in wanted:
            continue
        if key in seen or q["paper"]["subject"] != "형사소송법":
            raise ValueError("duplicate or unexpected question")
        seen.add(key)
        when = q["as_of"]
        if when is not None and date.fromisoformat(when).isoformat() != when:
            raise ValueError("invalid as_of")
        for uid, body, origin in _units(q):
            suggested = suggest(body, q["stem"])
            rows.append(
                dict(
                    release=key[0],
                    question_id=key[1],
                    unit_id=uid,
                    year=q["paper"]["year"],
                    origin=origin,
                    as_of=when,
                    date_review=not when or not EFFECTIVE <= when <= checked,
                    **suggested,
                )
            )
    if seen != wanted:
        raise ValueError("incomplete join: check releases and exam filters")
    return {
        "questions": len(seen),
        "units": len(rows),
        "derived": sum(x["origin"] == "passage" for x in rows),
        "with_candidates": sum(bool(x["issues"]) for x in rows),
        "date_review": sum(x["date_review"] for x in rows),
        "counts": dict(Counter(i for x in rows for i in x["issues"])),
        "rows": rows,
    }


def compare_labels(report, pilot, issues):
    """In-sample sanity check against provisional issue annotations, not grading."""
    expected = pilot["primary_issue"]
    observed = {r["unit_id"]: r for r in report["rows"]}
    if (
        not expected
        or set(expected) != set(observed)
        or len(observed) != len(report["rows"])
        or any(r["release"] != pilot["release"] for r in observed.values())
        or any(k is not None and k not in issues for k in expected.values())
    ):
        raise ValueError("pilot release, unit IDs or labels do not match")
    included = [k for k, v in expected.items() if v is not None]
    misses = [k for k in included if expected[k] not in observed[k]["issues"]]
    extras = [k for k, v in expected.items() if v is None and observed[k]["issues"]]
    return {
        "in_scope": len(included),
        "primary_issue_found": len(included) - len(misses),
        "missed": misses,
        "outside_scope": len(expected) - len(included),
        "flagged_outside_scope": extras,
    }
