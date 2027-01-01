"""388. Derive permissions from independent clauses and reviewed applicability links."""

import re
from .bridge328_index import current
from .match366_frame import surface, digest
from .route372_scope import statute

# Manual review of the complete special-act snapshots is action specific.
# Articles 41, 43 and 44 regulate jurors and a separate excluded procedure.
# A new snapshot or a different act needs its own exception review.
REVIEWED = {
    (
        "2013-03-23",
        "l136674",
    ): "3fe5fc87b217bd4d73238abdf78d35b27552a2b723f2ba9027cde8e17a448dd9",
    (
        "2017-07-26",
        "l195047",
    ): "6035a13eb71b90058a37b5f11e25b600721d8fa976354db1f94cd1a51c9226a6",
}
ACTOR = r"(법원|재판장|판사|검사)"
ACTION = r"(증거조사|증인신문|증거보전|검증|감정|압수|수색)"
SPECIAL = r"(?:(국민참여재판)에서(?:는)?)?"
NOUN = re.compile(SPECIAL + ACTOR + r"의직권(?:에의한)?" + ACTION + "[이가은는]")
VERB = re.compile(SPECIAL + ACTOR + r"[은는이가]직권으로" + ACTION + "[을를]?")
# The reference phrase modifies the object of the first duty only.
DUTY = r"(?:제\d+조(?:의\d+)?(?:및제\d+조(?:의\d+)?)?의[가-힣]{2,8}신청에대하여결정을하여야하며)?"
AUTHORITY = re.compile(
    ACTOR + r"[은는]" + DUTY + r"직권으로" + ACTION + r"[을를]?할수(있|없)다"
)


def request(leaf):
    if leaf.guards or not leaf.invertible:
        return
    shape = {"allowed": NOUN, "permission": VERB}.get(leaf.family)
    if shape and (m := shape.fullmatch(leaf.body)):
        return m.groups()


def powers(index):
    for key, row in sorted(index.book.current["rows"].items()):
        if not key.startswith("cpa."):
            continue
        m = AUTHORITY.fullmatch(surface(row["text"]))
        if m and (data := statute(index, key)):
            yield m[1], m[2], m[3] == "있", data[1]


def fallback(index, scope, actor, act, key):
    if (scope, actor, act, key) != ("국민참여재판", "법원", "증거조사", "cpa.295.0"):
        return
    v = current(index.laws, "jury", index.book.day)
    if not v or REVIEWED.get((v.day, v.source)) != digest(v.rows):
        return
    rule = statute(index, "jury.4.0")
    exclusion = statute(index, "jury.43.0")
    if not rule or not exclusion:
        return
    if (
        surface(rule[0]["text"])
        != scope
        + "에관하여이법에특별한규정이없는때에는「법원조직법」·「형사소송법」등다른법령을적용한다"
    ):
        return
    if (
        surface(exclusion[0]["text"])
        != scope + "에는「형사소송법」제286조의2를적용하지아니한다"
    ):
        return
    return (
        dict(rule[1], reviewed_edition=digest(v.rows), applies_to=key, action=act),
        exclusion[1],
    )


def authority(index, leaf):
    target = request(leaf)
    if not target:
        return
    scope, actor, act = target
    for who, action, sign, unit in powers(index):
        if (who, action) != (actor, act):
            continue
        extra = () if not scope else fallback(index, scope, actor, act, unit["id"])
        if extra is not None:
            yield sign == leaf.sign, (unit, *extra), (
                "special_scope" if scope else "official_power"
            )
