"""429. Conservative conjunctions. Hypothetical concessives do not assert both sides."""

from dataclasses import dataclass
import re
from .dep384_logic import Formula
from .match366_frame import surface
from .track432_scope import split_scope
from .track432_modal import status, render, Status

JOIN = re.compile(r"(이지만|이면서도|이며|이고|이나|아니지만|아니며|아니고),?")
BURDEN = re.compile(
    r"(?P<subject>[가-힣·,]{2,150}(?:입증|증명))[은는]"
    r"(?P<standard>자유로운|엄격한)증명의대상(?:이면서도|이며|이고|이지만),?"
    r"(?P<allocation>거증책임|증명책임|입증책임)[은는이가](?P<party>검사|피고인)에게있다"
)
UNSAFE = re.compile(
    "다만|라고|이라고|만약|아니면|하더라도|때에만|경우에만|제외|에한하여|불구하고|언제나|반드시|무조건|가정|것이라면|더라도"
)


@dataclass(frozen=True)
class Burden:
    subject: str
    role: str
    value: str


def sentence(x):
    if isinstance(x, Status):
        return render(x)
    if x.role == "standard":
        return x.subject + "은" + x.value + "증명의대상이다"
    return x.subject + "의" + x.role + "이" + x.value + "에게있다"


def read(raw):
    s = surface(raw)
    if UNSAFE.search(s):
        return
    b = BURDEN.fullmatch(s)
    if b:
        subject = b["subject"]
        return Formula(
            "and",
            (
                Burden(subject, "standard", b["standard"]),
                Burden(subject, b["allocation"], b["party"]),
            ),
            "proof_burden",
        )
    joins = list(JOIN.finditer(s))
    if len(joins) > 1:
        return
    chunks = [s]
    if joins:
        (m,) = joins
        ending = "아니다" if m[1].startswith("아니") else "이다"
        chunks = [s[: m.start()] + ending, s[m.end() :]]
    items = []
    for chunk in chunks:
        split = split_scope(chunk, items[0].scope.event if items else None)
        if not split:
            return
        x = status(*split)
        if not x or any(a.scope == x.scope for a in items):
            return
        items.append(x)
    return Formula("and", tuple(items), "procedure_status")
