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


# Use alternatives only at known phrase boundaries. Longer phrases go first.
EQUIVALENTS = {
    "피고인이출석하지않은상태에서": ("피고인이불출석한상태에서",),
    "법원이피고인에대한공소장부본이송달되지않아서": ("법원이피고인에게공소장부본을송달하지않아",),
    "공판절차를진행하고": ("공판절차를진행하여",),
    "공판절차에서": ("공판절차중",),
    "그후이루어진": ("이후실시한", "그후실시된"),
    "경찰서로이동중": ("경찰서로이동하던중",),
    "자발적인의사로": ("자발적으로", "자의로"),
    "피고인이반대신문을하지못한경우": ("피고인이반대신문할수없었던경우",),
    "단독으로": ("혼자서",),
    "성인인피해자": ("성년인피해자",),
    "상고심에서성년이되었다고하더라도": ("상고심계속중성년이되더라도",),
    "공소를제기한후": ("공소제기후", "기소한뒤"),
    "판결선고전에": ("판결을선고하기전에",),
    "범행을부인하더라도": ("범행을부인하여도", "범행을부인할지라도"),
    "증거로함에동의한다는": ("증거로하는데동의한다는",),
    "임의동행은적법하고": ("임의동행이적법하며",),
    "고소장을반환받았더라도": ("고소장을돌려받았더라도",),
}
PHRASE = re.compile("|".join(sorted(EQUIVALENTS, key=len, reverse=True)))


def expand(s):
    s = PHRASE.sub(lambda m: "(?:" + "|".join((m[0], *EQUIVALENTS[m[0]])) + ")", s)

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
