"""374. Carry a subject or direct object only across a licensed adjacent predicate."""

from dataclasses import dataclass
import re
from .syntax322_korean import ACTOR
from .match366_frame import surface

ROLE = re.compile(rf"(?P<role>{ACTOR})[은는이가]")
# A positive list prevents a silent carry across a new subject or a modifier.
OBJECT = r"(?:피고인|증인|관할|공판기일|피의자|기록|서류|증거|증거물|조서|신청서|통지서|결정서|공소장|서면|영장|의견서|문서|판결서|자료)"
VERB = r"(?:지정|소환|신문|제출|반환|송달|보관|교부|통지|작성|기재|열람|등사|보존|조사|확인|검토|압수|폐기|공개|고지)"
PREDICATE = re.compile(
    rf"(?:(?P<actor>{ACTOR})[은는이가])?(?P<modifier>직권으로)?(?:(?P<object>{OBJECT})[을를]|(?P<ref>이를))?"
    rf"(?P<verb>{VERB})(?P<mode>할수있다|할수없다|하여야한다|해야한다|할필요가없다|할의무가없다)"
)


@dataclass(frozen=True)
class Predicate:
    actor: str
    target: str
    modifier: str
    verb: str
    mode: str
    sign: bool
    inherited: tuple


def resolve(raw, prior=None):
    m = PREDICATE.fullmatch(surface(raw))
    if not m:
        return
    actor = m["actor"]
    obj = m["object"]
    recovered = []
    if not actor:
        if prior is None:
            return
        actor = prior.actor
        recovered.append("actor")
    if not obj:
        # A change of actor requires an explicit object. No inference from
        # potential antecedents in conditions, surrounding claims or a stem.
        if (
            not prior
            or actor != prior.actor
            or (m["ref"] and prior.target in {"피고인", "피의자", "증인"})
        ):
            return
        obj = prior.target
        recovered.append("pronoun" if m["ref"] else "object")
    mode = m["mode"]
    return Predicate(
        actor,
        obj,
        m["modifier"] or "",
        m["verb"],
        "permission" if mode.startswith("할수") else "duty",
        mode in ("할수있다", "해야한다", "하여야한다"),
        tuple(recovered),
    )


def unique_recipient(noun, participants):
    """Bind an overt pronoun to one human recipient in the current clause."""
    if noun not in ("그를", "그에게") or len(participants) != 1:
        return
    return participants[0]
