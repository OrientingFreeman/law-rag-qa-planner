"""405. Preserve both the detail requirement and the sufficient description."""

from dataclasses import dataclass
import re
from .dep384_logic import Formula, surface

# No topic, offence, article, object of proof or case identifier is supplied.
PAIR = re.compile(
    r"(?P<domain>[가-힣]{2,20}?)(?:에있어그|의)(?P<topic>[가-힣]{2,12})에(?:관하여는|대해서는|대하여는)"
    r"(?P<detail>[가-힣,·]{4,90})를?상세하게(?P<verb>판시|설시|기재|명시|설명)"
    r"(?P<need>(?:하여야만?)?할필요[가는](?:없|있)|하여야하)고,?"
    r"(?P<minimum>[가-힣]{4,90}것)만을?(?P=verb)하면된다"
)
LIMIT = re.compile(
    r"다만|예외|불구|부족|아니|않|없|오직|다음날|원칙적|항상|경우|한하여|또는|하거나|더라도|할때|제외|이사건|위와같|그러나|한정|반드시"
)


@dataclass(frozen=True)
class Requirement:
    domain: str
    topic: str
    verb: str
    family: str
    body: str
    sign: bool


def pair(raw, *, reason=False):
    s = surface(raw)
    if reason:
        s = s.removeprefix("그리고")
    m = PAIR.fullmatch(s)
    if not m or LIMIT.search(
        "".join(m[k] for k in ("domain", "topic", "detail", "minimum"))
    ):
        return
    head = (m["domain"], m["topic"], m["verb"])
    return Formula(
        "and",
        (
            Requirement(*head, "detail", m["detail"], not m["need"].endswith("없")),
            Requirement(*head, "sufficient", m["minimum"], True),
        ),
        "degree",
    )


def nominal(s):
    # Used only to corroborate two source fields. A new assertion still
    # has to supply an attested wording for each object.
    return re.sub(r"([가-힣]+)의([가-힣]{2})가성립되었다는것$", r"\1가\2되었다는것", s)


def agree(issue, note, reason):
    if not note or not reason or note.kind != "degree" or reason.kind != "degree":
        return False
    a, b = note.effects
    c, d = reason.effects
    return (
        surface(issue) == a.domain + "에서" + a.topic + "의" + a.verb + "정도"
        and (a.domain, a.topic, a.body, a.sign) == (c.domain, c.topic, c.body, c.sign)
        and (a.verb == c.verb or {a.verb, c.verb} == {"설시", "판시"})
        and nominal(b.body) == nominal(d.body)
    )


def compare(leaf, note, reason):
    # Only the action and topic corroborated by the issue may be asked.
    for a, b in zip(note.effects, reason.effects, strict=True):
        if (leaf.domain, leaf.topic, leaf.verb, leaf.family) == (
            a.domain,
            a.topic,
            a.verb,
            a.family,
        ) and leaf.body in (a.body, b.body):
            return leaf.sign == a.sign
