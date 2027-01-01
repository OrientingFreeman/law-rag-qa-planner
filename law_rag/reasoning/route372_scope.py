"""371. Bind ordinary and exceptional scope without dropping restrictive language."""

from dataclasses import dataclass
import re

from .match366_frame import surface, compare, digest
from .match366_language import parse as earlier
from .bridge328_index import current
from .scope338_links import paragraph
from .syntax322_index import usable


# A candidate licensed by a scoped projection stays distinct from a whole sentence.
@dataclass(frozen=True)
class Rule:
    kind: str
    value: object
    units: tuple

    def sign(self, raw, frame):
        s = surface(raw)
        if self.kind == "whole":
            return compare(frame, self.value)
        if self.kind == "alternatives":
            return alternative(s, *self.value)
        yes, no = self.value
        if s in yes:
            return (True,)
        if s in no:
            return (False,)


def parse(raw, *, authority=False):
    s = surface(raw)
    if re.search(r"^(?:다만|항상|원칙적으로|다음날부터|예외적으로|무조건|언제나)", s):
        return
    # Keep the guard and modal family. Only normalize the boundary of an
    # explicit condition and spelling variants of the same terminal operator.
    s = re.sub(r"(경우|때)(?:에는|에)?[,，](?=[가-힣])", r"\1에는", s)
    s = s.replace("에대해서는", "에대하여는")
    for old, new in (
        ("할수는없다", "할수없다"),
        ("할의무가있다", "하여야한다"),
        ("할의무가없다", "할필요가없다"),
        ("할필요는없다", "할필요가없다"),
        ("에해당하지아니한다", "에해당하지않는다"),
    ):
        if s.endswith(old):
            s = s[: -len(old)] + new
            break
    frame = earlier(s, authority=authority)
    if (
        frame
        and frame.kind == "single"
        and not re.search(
            r"경우에만|서만|뿐|불구하고|없이는|그러한|하여서는|할수있는|그러나|이하|다음각|위와같|이사안|이사건",
            s,
        )
    ):
        return frame


def clean(row):
    return row and not any(row.get(k) for k in ("caution", "items", "transition"))


def statute(index, key):
    b = index.book
    family, name = key.split(".", 1)
    if family == "cpa":
        row = b.current["rows"].get(key)
        if clean(row) and (data := paragraph(b, key)):
            return row, data[1]
    elif family in ("rules", "jury"):
        version = current(index.laws, family, b.day)
        row = version and version.rows.get(name)
        if clean(row) and version.law == family:
            return row, dict(
                id=key, day=version.day, source=version.source, hash=digest(row["text"])
            )


# Only a list of alternative locations, never an ordered list or joint elements.
PLACE = r"(?:범죄지|주소지?|거소|현재지|소재지|발견지|선적지|선착지)"
LIST = re.compile(
    rf"([가-힣]{{2,6}}관할)[은는]({PLACE},)(피고인|피의자)의((?:{PLACE},)*{PLACE}또는{PLACE})로한다"
)
ASSERT = re.compile(
    rf"(피고인|피의자)의({PLACE})(?:이면|라면),?({PLACE}(?:,{PLACE})*)[이가]아니더라도([가-힣]{{2,6}}관할)[이가](인정된다|인정되지않는다)"
)


def locations(s):
    m = LIST.fullmatch(s)
    if not m:
        return
    names = tuple(
        x.removesuffix("지") if x == "주소지" else x
        for x in re.split(",|또는", m[2] + m[4])
    )
    if len(names) == len(set(names)):
        return m[1], m[3], names


def alternative(s, subject, actor, names):
    m = ASSERT.fullmatch(s)
    if not m or m[1] != actor or m[4] != subject:
        return
    present = m[2].removesuffix("지") if m[2] == "주소지" else m[2]
    absent = [x if x != "주소지" else "주소" for x in m[3].split(",")]
    if (
        present in names[1:]
        and present not in absent
        and len(set(absent)) == len(absent)
        and set(absent) <= set(names)
    ):
        return (m[5] == "인정된다",)


# Bind the proviso to its own referenced decision. Never propagate the
# broader grounds of the main sentence into the exception or vice versa.
REF = r"법제(\d+)조(?:제(\d+)항)?의규정에의한"
LIMIT = re.compile(
    REF
    + r"(이의신청|불복신청)은법령의위반이있거나상당하지아니함을이유로하여이를할수있다\."
    r"다만," + REF + r"결정에대한\3은(법령의위반이있음을)이유로하여서만이를할수있다"
)
DECISION = re.compile(
    r"(법원|재판장)은제\d+조(?:의\d+)?(?:및제\d+조(?:의\d+)?)?의([가-힣]{2,12}신청)에대하여결정을"
    r"(?:하여야한다|하여야하며직권으로증거조사를할수있다)"
)


def limit(index, s, unit):
    m = LIMIT.fullmatch(s)
    if not m:
        return
    main = statute(index, "cpa." + m[1] + "." + (m[2] or "0"))
    ref = statute(index, "cpa." + m[4] + "." + (m[5] or "0"))
    if not main or not ref or main == ref:
        return
    if not re.fullmatch(
        r"검사,피고인또는변호인은증거조사에관하여" + m[3] + r"을할수있다",
        surface(main[0]["text"]),
    ):
        return
    target = DECISION.fullmatch(surface(ref[0]["text"]))
    if not target or surface(ref[0].get("title", "")) != target[2] + "에대한결정":
        return
    base = target[1] + "의" + target[2]
    tails = tuple(
        base + rel + "결정에대한" + m[3] + "은" + m[6] + "이유로하여서만이를할수"
        for rel in ("에관한", "에대한")
    )
    yield Rule(
        "limited_grounds",
        (tuple(t + "있다" for t in tails), ()),
        (unit, main[1], ref[1]),
    )


def readings(index, key):
    data = statute(index, key)
    if not data:
        return
    row, unit = data
    if usable(row):
        frame = parse(row["text"], authority=True)
        if frame:
            yield Rule("whole", frame, (unit,))
        if key.startswith("cpa.") and (choice := locations(surface(row["text"]))):
            yield Rule("alternatives", choice, (unit,))
    if key.startswith("rules."):
        yield from limit(index, surface(row["text"]), unit)
