"""Reject explicit scope collisions before the prompt and rule projection, not after voting."""

import re
from .exam_auto import normal
from .exam_budget import pack
from .exam_requirement_alignment import usable
from .exam_decisions import layout_for

# These are contrasts for ranking, not mutually exclusive rules of law.
FAMILIES = {
    "custody": ("보석", "구속취소", "구속집행정지", "구속기간", "구속적부심사", "체포적부심사"),
    "appeal": ("즉시항고", "준항고", "재항고", "보통항고", "비상상고", "항소심", "상고심"),
    "charge": ("공소취소", "공소장변경", "공소시효", "공소기각"),
    "counsel": ("국선변호인", "사선변호인", "특별변호인"),
    "record": ("공판조서", "피의자신문조서", "검증조서", "압수조서"),
    "evidence": ("증거능력", "증명력"),
}
VARIANTS = (
    (r"구속(?:의|을)?취소", "구속취소"),
    (r"구속(?:의)?집행(?:의|을)?정지", "구속집행정지"),
    (r"공소(?:의|를)?취소", "공소취소"),
    (r"공소장(?:의|을)?변경", "공소장변경"),
    (r"구속(?:의)?적부(?:의)?심사", "구속적부심사"),
    (r"체포(?:의)?적부(?:의)?심사", "체포적부심사"),
    (r"공소(?:의)?시효", "공소시효"),
)


def concepts(text):
    s = normal(text)
    for pattern, canonical in VARIANTS:
        s = re.sub(pattern, canonical, s)
    return {family: {x for x in terms if x in s} for family, terms in FAMILIES.items()}


def mismatch(claim, unit):
    a = concepts(claim)
    b = concepts(unit.title + " " + unit.text)
    return [name for name in a if a[name] and b[name] and a[name].isdisjoint(b[name])]


def replacement(text, families, candidates, engine):
    """After rejecting an assigned issue, absence of another mismatch is insufficient."""
    query = concepts(text)

    def aligned(u):
        topics = concepts(u.title + " " + u.text)
        return all(query[f] & topics[f] for f in families)

    matched = [(score, k) for score, k in candidates if aligned(engine.sources[k])]
    if matched:
        return matched, []
    # Only a single unambiguous, dated heading can supplement the top-k set.
    if len(families) != 1 or len(query[families[0]]) != 1:
        return [], []
    issue = next(iter(query[families[0]]))
    matches = []
    for u in engine.sources.values():
        if u.case or u.day > engine.day or not u.title or not usable(engine.bank, u):
            continue
        heading = normal(u.title)
        for pattern, target in VARIANTS:
            heading = re.sub(pattern, target, heading)
        if heading == issue and not mismatch(text, u):
            matches.append(u.key)
    if len(matches) != 1:
        return [], []
    key = matches[0]
    return [(0.5, key)], [dict(id=key, score=0.5, accepted=True, method="exact_heading")]


def screen(row, record, engine, count):
    """Filter one proposition at a time; keep a source for other matching claims."""
    options = []
    rankings = []
    layout = layout_for(row)
    for label, text, o in zip(layout.labels, layout.claims, record["options"], strict=True):
        if label != o["label"]:
            raise ValueError("misaligned ranking")
        rejected = {}
        eligible = []
        for c in o["ranked"]:
            if not c["accepted"]:
                continue
            u = engine.sources[c["id"]]
            if u.day > engine.day or u.key != c["id"]:
                raise ValueError("invalid source")
            if why := mismatch(text, u):
                rejected[u.key] = why
            else:
                eligible.append((c["score"], u.key))
        extra = []
        if reasons := rejected.get(o["candidate"]):
            eligible, extra = replacement(text, reasons, eligible, engine)
        rankings.append(eligible)
        options.append(
            dict(o, ranked=o["ranked"] + extra, blocked=rejected, original=o["candidate"])
        )
    packed = pack(row, engine.day, engine.sources, rankings, count)
    assigned = packed.pop("assigned")
    for i, o in enumerate(options):
        key = assigned.get(i)
        if key:
            reason = []
        elif rankings[i]:
            reason = ["token_budget"]
        else:
            reason = ["scope" if o["blocked"] else "no_eligible_candidate"]
        o.update(candidate=key, status="hit" if key else "miss", rejected=reason)
    return dict(packed, options=options, kind=layout.kind)
