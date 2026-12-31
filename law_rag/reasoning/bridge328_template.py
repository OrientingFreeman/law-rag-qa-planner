"""326. Unify variables only after binding their legal roles and entire qualifications."""

from dataclasses import dataclass
import re
from .exam_live import digest
from .syntax322_korean import ACTOR, compact, particle
from .syntax322_scope import structure, outside
from .syntax322_context import complete

PERSON = r"[甲乙丙丁戊己庚辛壬癸A-Z]"
NAME = re.compile(rf"({ACTOR})({PERSON})([은는이가을를의]|에게)")
ROLE = re.compile(rf"({ACTOR})(?=에게|[이가은는을를의])")
VETO = re.compile(
    "주장하|주장에|기록에|이사건|위사건|원심판단|사례|판시와|앞서본|반대의견|소수의견|다수의견|상고이유로|종전의|경과조치|준용|다음각|전항|전조|같은법|같은조|위와같|(?:^|[.])다만|[;?!]|다[.]"
)
BINARY = {"permission", "possibility", "duty", "need", "required", "lawfulness"}


def bind_roles(text):
    names = {}
    for m in NAME.finditer(text):
        role, name, _ = m.groups()
        if names.setdefault(name, role) != role:
            return
    if len(set(names.values())) != len(names):
        return
    # Do not replace a bare name or an agent inside embedded speech.
    if names and outside(text) != text:
        return

    def restore_particle(m):
        role, _, suffix = m.groups()
        for endings in ("은는", "이가", "을를"):
            if suffix in endings:
                return role + particle(role, *endings)
        return role + suffix

    bare = NAME.sub(restore_particle, text)
    if re.search(PERSON, bare):
        return
    slots = {}

    def substitute(m):
        name = m[1]
        return "{" + str(slots.setdefault(name, len(slots))) + "}"

    skeleton = ROLE.sub(substitute, bare)
    return bare, skeleton, tuple(slots), tuple(sorted(names.items()))


@dataclass(frozen=True)
class Template:
    key: tuple
    sign: bool
    syntax: object
    names: tuple
    raw: str

    def trace(self):
        return dict(
            key=digest(self.key),
            sign=self.sign,
            syntax=self.syntax.trace(),
            binding=digest(self.names),
            raw=digest(self.raw),
        )


def template(q):
    b = complete(q)
    if not b or b.kind not in ("direct", "category"):
        return None, "context"
    s = compact(b.text)
    if not s or VETO.search(s) or outside(s) is None:
        return None, "scope"
    bound = bind_roles(s)
    if not bound:
        return None, "identity"
    bare, _, _, names = bound
    v = structure(bare)
    if not v:
        return None, "parse"
    x = v.surface
    if not outside(x.stem) or x.stem.endswith(("않아", "아니", "못", "않는", "아닌")):
        return None, "negation"
    _, skeleton, roles, _ = bind_roles(x.stem)
    # A qualification is never a removable prefix. In a composite sentence
    # matching the entire expression can prove it, flipping its tail cannot.
    scoped = any(
        kind
        in {
            "exception",
            "coordinate",
            "alternative",
            "negative",
            "only_if",
            "limit",
            "concession",
        }
        for kind, *_ in v.marks
    )
    reversible = (
        not scoped
        and outside(x.stem) == x.stem
        and len(v.segments) <= 2
        and x.mode in BINARY
        and not re.search(
            "있고|없고|하여야|하며|하고|지만|아니|않|없|다른|그밖|[,.]", x.stem
        )
    )
    key = (skeleton, roles, x.mode, v.marks, "paired" if reversible else x.ending)
    return Template(key, x.sign, v, names, b.text), "paired" if reversible else "whole"


# Distributive lists with a shared subject, head noun, deadline and actor.
# Neither an unlisted item nor a negated list implies a contrary rule.
LIST = re.compile(
    rf"(?P<scope>[가-힣]{{2,65}}에관한)(?P<holder>{ACTOR})의"
    r"(?P<items>[가-힣]{2,22}(?:,[가-힣]{2,22}){2,12})의(?P<head>결정|신청|통지|허가|명령)은"
    rf"(?P<deadline>[가-힣]{{2,50}}까지는)(?P<agent>{ACTOR})[이가](?:이를)?(?:하여야한다|해야한다)"
)
BAD = re.compile(
    "다만|특별|경우|한하여|제외|아니|않|없|일부|다음|예외|한정|오직|함께|모두|동시에|각호|등의|불구|하거나|이외|그밖"
)


def members(raw):
    s = compact(raw)
    m = LIST.fullmatch(s)
    if not m or BAD.search(s) or VETO.search(s):
        return
    items = m["items"].split(",")
    if len(items) != len(set(items)) or re.search(
        "또는|및|혹은|거나|중에서|중하나|어느|한정|한해|전부|한하여", m["items"]
    ):
        return
    for i, item in enumerate(items):
        if re.search(r"또는|및|[과와]|[이가]아닌|그|각각|[은는을를]$|만$|거나", item):
            continue
        for link in ("의", ""):
            head = m["scope"] + m["holder"] + link + item + "의" + m["head"] + "은"
            tail = m["deadline"] + m["agent"]
            yield head, tail, dict(
                ordinal=i,
                member=digest(item),
                list=digest(items),
                agent=digest(m["agent"]),
                deadline=digest(m["deadline"]),
                holder=digest(m["holder"]),
            )
