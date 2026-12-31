"""249. Static risk indicators. Literal reuse alone cannot establish data leakage."""

import ast
from collections import Counter
from pathlib import Path
import re

from .exam_live import digest
from .ratio_sections import readings

CATALOGS = (
    "passage_links",
    "subsumption_catalog",
    "subsumption_match",
    "compound_relations",
    "compound_history",
)
FORBIDDEN = {
    "key_marks",
    "implied_labels",
    "answer_key",
    "correct_answer",
    "gold",
    "exam_id",
    "question_id",
    "choice_index",
}
LITERAL = re.compile("[가-힣0-9]{8,}")


def scan(source):
    tree = ast.parse(source)
    fragments = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and "score_" in (node.module or ""):
            raise ValueError("scoring dependency")
        if isinstance(node, ast.Import) and any("score_" in a.name for a in node.names):
            raise ValueError("scoring dependency")
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            value = node.value
            if value.endswith(".html") and value != "-20080101.html":  # pinned statute history
                raise ValueError("exam input dependency")
            fragments.update(LITERAL.findall(readings(value)))
        elif isinstance(node, ast.Name):
            value = node.id
        elif isinstance(node, ast.Attribute):
            value = node.attr
        elif isinstance(node, ast.alias):
            value = node.name
        else:
            continue
        if value in FORBIDDEN:
            raise ValueError("label or position dependency")
    return fragments


def overlap(text, fragments):
    s = readings(text)
    covered = set()
    for f in fragments:
        if f in s:
            for m in re.finditer(re.escape(f), s):
                covered.update(range(*m.span()))
    return len(covered) / max(1, len(s))


def audit(claims):
    root = Path(__file__).parent
    numbers = {}
    for name, files in (("legacy", CATALOGS), ("automatic", ("reuse_rules", "reuse_crosscheck"))):
        fragments = set().union(
            *(scan((root / (p + ".py")).read_text(encoding="utf8")) for p in files)
        )
        values = [overlap(text, fragments) for text in claims]
        numbers[name] = dict(
            files=len(files),
            at_least_half=sum(x >= 0.50 for x in values),
            at_least_80=sum(x >= 0.80 for x in values),
            full=values.count(1.0),
        )
    counts = Counter(digest(readings(t)) for t in claims)
    return dict(
        claims=len(claims), duplicates=sum(n - 1 for n in counts.values()), literal_coverage=numbers
    )
