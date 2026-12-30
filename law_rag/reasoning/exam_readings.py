"""Canonical Korean readings for complete clauses, with explicit abstention."""

import re
from dataclasses import dataclass
from .exam_claims import ROLES
from .exam_modality import standard, predicate, PARTICLE
from .exam_live import digest

OBJECT = (
    r"(?:증거|기록|문서|서류|자료|증거물|감정서|신청서|의견서|사건기록|영장|공소장|항소장|판결문)"
)
TRANSITIVE = r"(?:제출|교부|송부|압수|발부|보관|작성|기각|채택|취소|선정|선임|접수|열람|고지|통지)"
PASSIVE = re.compile(
    rf"({OBJECT})[이가은는]({ROLES})에(?:의하여|의해)({TRANSITIVE})(되었다|됐다|된다|되지않았다|되지않는다)"
)
ACTIVE = re.compile(
    rf"({ROLES})[이가은는]({OBJECT})[을를]({TRANSITIVE})(하였다|했다|한다|하지않았다|하지않는다)"
)
FRONT = re.compile(
    rf"({OBJECT})[을를]({ROLES})[이가은는]({TRANSITIVE})(하였다|했다|한다|하지않았다|하지않는다)"
)
TENSE = {
    "되었다": "past",
    "됐다": "past",
    "했다": "past",
    "하였다": "past",
    "한다": "now",
    "된다": "now",
    "되지않았다": "not_past",
    "하지않았다": "not_past",
    "하지않는다": "not_now",
    "되지않는다": "not_now",
}
AMBIG = re.compile("이경우|그때|그사람|위와같|그경우|주장|가정|[“”‘’]|경우에만|여부")


def canonical(text):
    s = standard(text).replace("「형사소송법」", "형사소송법")
    if m := PASSIVE.fullmatch(s) or FRONT.fullmatch(s):
        return "|".join([m[2], m[1], m[3], TENSE[m[4]]])
    if m := ACTIVE.fullmatch(s):
        return "|".join([m[1], m[2], m[3], TENSE[m[4]]])
    # Only double negatives governing an obligation. Not "cannot be ruled out".
    s = re.sub(r"하지않으면안된다$", "해야한다", s)
    s = re.sub(r"할의무가없는것은아니다$", "해야한다", s)
    s = re.sub(r"하지않아도되는것은아니다$", "해야한다", s)
    s = s.replace("아니한때에는", "않은경우에는")
    if not AMBIG.search(s) and "경우" not in s and "때에" not in s and PARTICLE.match(text):
        if not re.match(rf"({ROLES})[은는이가](?:아닌|아니라|아니고|아니면|아닐)", s):
            s = re.sub(rf"^({ROLES})[은는이가]", r"\1:", s)
    return predicate(s).key


def coordinate(text):
    """Factor only complete independently asserted clauses, never a disjunction."""
    if re.search("경우|때에|[“”‘’]|거나|또는|다만|지만|한하여|이라고|따라서|주장|예외", text):
        return (text,)
    parts = re.split(r"(?<=다)\.\s*그리고\s+", text.strip())
    if 1 < len(parts) <= 4 and all(
        re.match(rf"({ROLES})[은는이가]\s+", p) and p.rstrip(".").endswith("다") for p in parts
    ):
        return tuple(parts)
    return (text,)


def restore(text):
    """Same sentence, one explicit subject and two parallel finite actions."""
    s = standard(text)
    m = re.fullmatch(
        rf"({ROLES})[은는]({OBJECT})[을를]({TRANSITIVE})하였고(이를|그문서를|그기록을)({TRANSITIVE})하였다",
        s,
    )
    if not m or (m[4] != "이를" and m[4][1:-1] != m[2]):
        return ()
    return tuple("|".join([m[1], m[2], action, "past"]) for action in (m[3], m[5]))


@dataclass(frozen=True)
class Reading:
    keys: tuple
    mode: str

    def signature(self):
        return digest([self.mode, self.keys])


def reading(text):
    parts = coordinate(text)
    if len(parts) > 1:
        keys = tuple(sorted(canonical(p) for p in parts))
        if len(keys) == 2 and all(k.endswith("|past") for k in keys):
            return Reading(keys, "parallel")
        return Reading(keys, "conjunction")
    restored = restore(text)
    if restored:
        return Reading(tuple(sorted(restored)), "parallel")
    return Reading((canonical(text),), "single")
