"""Bind a fact fragment only to a positively stated, recognized legal test."""

import re

UNAVAILABLE = "cpa.314.0"
CONDITION = re.compile(
    r"(?:다음중)?(?:「형사소송법」|형사소송법)제314조(?:에규정된|의)"
    r"(?:‘진술을요하는자가사망[·ㆍ․]질병[·ㆍ․]외국거주[·ㆍ․]소재불명그밖에이에준하는사유로인하여진술할수없는때’|진술불능사유)"
    r"에해당하는경우만을모두고(?:른것은|르면)\?"
)
PREDICATE = "형사소송법제314조의진술불능사유에해당한다"


def asks_unavailability(stem):
    return bool(CONDITION.fullmatch(re.sub(r"\s+", "", stem)))


def scoped_statement(q):
    return bool(
        q["units"]
        and not q["extra"].strip()
        and all(a["kind"] == "statement" for a in q["units"])
        and asks_unavailability(q["stem"])
    )
