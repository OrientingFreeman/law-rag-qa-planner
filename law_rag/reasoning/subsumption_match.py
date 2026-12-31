"""Bidirectional lexical variants with explicit modality and polarity."""

import re
from .exam_live import digest
from .passage_sections import readings

# Only within the corresponding slot, never a global substitution on the assertion.
VARIANTS = {
    "void": ("효력이없다", "무효이다", "무효다", "효력이인정되지않는다"),
    "valid": ("효력이있다", "유효하다", "효력이인정된다"),
    "excluded": ("증거능력이없다", "증거능력이인정되지않는다"),
    "admitted": ("증거능력이있다", "증거능력이인정된다"),
    "cannot": ("할수없다", "하지못한다"),
    "may": ("할수있다", "하는것이가능하다"),
    "accused": ("피고인", "피고인측"),
    "appeal": ("항소심", "항소법원"),
    "closed": ("종료되어", "마무리되어", "끝나"),
    "detained": ("구속된", "구속중인"),
}


def expand(s):
    def sub(m):
        return "(?:" + "|".join(map(re.escape, VARIANTS[m[1]])) + ")"

    return re.sub(r"@(\w+?)@", sub, s)


def match(text, schema):
    s = readings(text)
    prefix = "".join(f"(?P<slot{i}>{expand(e.claim)})" for i, e in enumerate(schema.elements))
    results = []
    for polarity, end in [(True, schema.positive), (False, schema.negative)]:
        m = re.fullmatch(prefix + "(?P<effect>" + expand(end) + ")", s)
        if not m:
            continue
        # Retain every bound span, including the negative predicate. No token subset match.
        slots = []
        for i, e in enumerate(schema.elements):
            key = f"slot{i}"
            if not m[key]:
                raise ValueError("empty requirement")
            slots.append((e.axis, m.span(key), digest(m[key])))
        results.append(
            dict(
                text=digest(text),
                relation=schema.relation,
                slots=slots,
                effect=m.span("effect"),
                positive=polarity,
            )
        )
    if len(results) == 1:
        return results[0]
