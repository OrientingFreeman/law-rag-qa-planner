"""Scope-preserving Korean readings. Match whole propositions, never similarity alone."""

from dataclasses import dataclass
import re

from .exam_claims import ROLES
from .exam_modality import standard, predicate
from .exam_readings import ACTIVE, PASSIVE, FRONT, OBJECT, TRANSITIVE, TENSE
from .rule_registry import canonical

CAUSATIVE = re.compile(
    rf"({ROLES})[은는이가]({ROLES})(?:으?로하여금|에게)({OBJECT})[을를]({TRANSITIVE})(?:하게|하도록)(한다|하였다|해야한다|할수있다|할수없다)"
)
MODAL_FRONT = re.compile(rf"({OBJECT})[을를]({ROLES})[이가은는]({TRANSITIVE})")
MODAL_ACTIVE = re.compile(rf"({ROLES})[이가은는]({OBJECT})[을를]({TRANSITIVE})")
MODAL_PASSIVE = re.compile(
    rf"({OBJECT})[이가은는]({ROLES})에의하여({TRANSITIVE})(될수있다|되어야한다)"
)
AMBIGUOUS = re.compile(
    r"다고하|라는주장|여부|아니할수|않을수|않는다고|라할수|것은아니라고|[.?!“”‘’]"
)
CONDITION = re.compile(
    rf"^({ROLES})[은는]([가-힣]{{2,8}}[이가](?:있는|없는)경우에는)({OBJECT}[을를]{TRANSITIVE})$"
)
# Synonyms are bound to their syntactic location, not unrestricted substring replacements.
EVENT = re.compile(r"(재심|상소|항소|상고|보석)의?(청구|제기|신청)(?=는|은|의|가|를|에)")
EFFECT = re.compile(r"(.{3,})(?:효력[이가은는])(인정되지않는다|인정된다|없다|있다)$")
NOMINAL = re.compile(
    rf"({ROLES})[은는이가]({OBJECT})의({TRANSITIVE})(?:가|이)(허용된다|허용되지않는다|금지된다)$"
)


@dataclass(frozen=True)
class Meaning:
    core: str
    mode: str
    form: str


def normalize(text):
    s = standard(canonical(text))
    if not s or AMBIGUOUS.search(s):
        return None
    s = EVENT.sub(r"\1\2", s)
    s = re.sub(
        r"하지않으면안된다$|할의무가없는것은아니다$|하지않아도되는것은아니다$", "해야한다", s
    )
    s = re.sub(r"할필요는없다$|하는것이필수적인것은아니다$", "할의무가없다", s)
    s = re.sub(r"하는것[이은]금지된다$", "할수없다", s)
    if m := EFFECT.fullmatch(s):
        return Meaning(
            m[1] + "효력", "유효" if m[2] in ("있다", "인정된다") else "무효력", "effect"
        )
    if m := CAUSATIVE.fullmatch(s):
        core = "|".join(m.groups()[:4])
        return Meaning(
            core,
            {"해야한다": "의무", "할수있다": "허용", "할수없다": "금지"}.get(m[5], m[5]),
            "causative",
        )
    if m := PASSIVE.fullmatch(s) or FRONT.fullmatch(s):
        return Meaning("|".join([m[2], m[1], m[3]]), TENSE[m[4]], "event")
    if m := ACTIVE.fullmatch(s):
        return Meaning("|".join(m.groups()[:3]), TENSE[m[4]], "event")
    if m := NOMINAL.fullmatch(s):
        return Meaning("|".join(m.groups()[:3]), "허용" if m[4] == "허용된다" else "금지", "modal")
    if m := MODAL_PASSIVE.fullmatch(s):
        return Meaning(
            "|".join([m[2], m[1], m[3]]), "허용" if m[4] == "될수있다" else "의무", "modal"
        )
    p = predicate(s)
    if not p.mode:
        return Meaning(s, "", "literal")
    if m := MODAL_FRONT.fullmatch(p.body):
        return Meaning("|".join([m[2], m[1], m[3]]), p.mode, "modal")
    if m := MODAL_ACTIVE.fullmatch(p.body):
        return Meaning("|".join(m.groups()), p.mode, "modal")
    body = p.body
    if m := CONDITION.fullmatch(body):
        body = m[2] + m[1] + ("은" if (ord(m[1][-1]) - 0xAC00) % 28 else "는") + m[3]
    return Meaning(body, p.mode, "modal")
