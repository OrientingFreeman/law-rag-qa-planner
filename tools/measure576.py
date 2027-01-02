"""Measure grammatical variants separately from actual grade-7 exams."""

from collections import Counter
import re
from law_rag.reasoning.integrated274_core import Query
from law_rag.reasoning.auto570 import compact


def variants(reader):
    scores = Counter()
    for rules in reader.rules.values():
        for r in rules:
            if r.barriers:
                continue
            text = compact(r.text)
            # Fixed transformations independent of reader output.
            for pattern, suffix in (
                ("하여야한다", "할의무가있다"),
                ("할수있다", "하는것이허용된다"),
                ("할수없다", "하는것이허용되지않는다"),
                ("하지아니한다", "하지않는다"),
            ):
                if text.endswith(pattern):
                    query = text[: -len(pattern)] + suffix
                    scores["paraphrases"] += 1
                    scores["retained"] += (
                        reader.decide(Query(query, r.day))[0]["state"] == "TRUE"
                    )
                    break
            if re.search(r"할수있다$|할수없다$", text):
                changed = text[:-4] + (
                    "할수없다" if text.endswith("할수있다") else "할수있다"
                )
                state = reader.decide(Query(changed, r.day))[0]["state"]
                scores["flips"] += 1
                scores["rejected"] += state == "FALSE"
                scores["false_accept"] += state == "TRUE"
                shifted = text[:-4] + "해야한다"
                scores["mode_held"] += (
                    reader.decide(Query(shifted, r.day))[0]["state"] == "UNKNOWN"
                )
    return scores
