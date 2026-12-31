"""Shared surface record for a proposition, statutory paragraph or court passage."""

from dataclasses import asdict, dataclass
import re
from .meaning_atom import Atom, terminal
from .meaning_clauses import Clause, clauses
from .extract_schema import FEATURES, span
from .exam_live import digest

AXES = {
    **FEATURES,
    "actor": r"(?:원심법원|항고심|상소법원|법원|재판장|검사|피고인|피의자|변호인|고소인|재정신청인|참고인|증인|사법경찰관|피해자)(?=[이가은는의,]|\s|$)",
    "procedure": r"재심(?:소송)?절차|즉결심판|간이공판절차|정식재판|약식명령|국민참여재판|항고심|제1심|항소심|상고심|상소|공판기일|공판준비",
    "exception": r"한하여|특별한 사정|한정|경우에만|다만|제외|한도에서|없[는을] 한|이유로 하여서만",
    "authority": r"「[^」]+」|제\d+조(?:의\d+)?(?:제\d+항)?(?:제\d+호)?",
    "time": r"제1심|항소심|상고심|전까지|까지는|다음\s*날|이후|이전|선고\s*전|동시|상소기간\s*중|\d+(?:개월|일|년)",
}


@dataclass(frozen=True)
class Frame:
    source: str
    units: tuple[Clause, ...]
    atom: Atom | None
    axes: dict

    def trace(self):
        return asdict(self)

    def verify(self, text):
        if self != parse(text):
            raise ValueError("unbound frame")
        return digest(self.trace())

    @property
    def shape(self):
        return tuple(u.link for u in self.units)


def parse(text):
    units = clauses(text)
    axes = {
        key: tuple(span(text, *m.span()) for m in re.finditer(pattern, text))
        for key, pattern in AXES.items()
    }
    axes["conditions"] = tuple(
        u.location for u in units if u.link in ("if", "necessary", "concession", "time")
    )
    return Frame(digest(text), units, terminal(text), axes)


def compare(left, right):
    """Complete stem equality is required, including words outside the feature vocabulary."""
    a, b = left.atom, right.atom
    if not a or not b or left.shape != right.shape or a.family != b.family or a.stem != b.stem:
        return
    if a.positive == b.positive:
        return True
    if left.shape != ("end",) or left.axes["limit"] or left.axes["negation"] and a.positive:
        return
    if re.search("거나|그리고|,|또는|않|없이|아니|제외|만|불구|각호|조건|까지|때에|경우", a.stem):
        return
    if a.family in (
        "duty",
        "permission",
        "membership",
        "application",
        "recognition",
        "admissible",
        "force",
    ):
        return False
