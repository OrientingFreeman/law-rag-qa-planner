"""Directional comparisons between an intact assertion and a dated legal source."""

from dataclasses import dataclass
import re
from .logic_tree import clean
from .meaning_frame import parse, compare
from .exam_live import digest


@dataclass(frozen=True)
class Unit:
    id: str
    text: str
    source: str
    day: str

    def trace(self):
        return dict(id=self.id, hash=digest(self.text), source=self.source, day=self.day)


def proof(text, method, value, units, **details):
    trace = [u.trace() if isinstance(u, Unit) else u for u in units]
    if type(value) != bool or not trace:
        raise ValueError("unbound proof")
    return dict(
        method=method,
        truth=value,
        query=digest([text, ""]),
        trace=trace,
        ids=[t["id"] for t in trace],
        hashes=[t["hash"] for t in trace],
        **details,
    )


def statutes(versions, day):
    result = {}
    for law, prefix in (("001671", ""), ("005988", "r.")):
        available = [v for v in versions if v["law"] == law and v["day"] <= day]
        if not available:
            continue
        last = max(v["day"] for v in available)
        (v,) = [x for x in available if x["day"] == last]
        for k, row in v["rows"].items():
            if prefix:
                t = row
            else:
                if row.get("caution") or row.get("items"):
                    continue
                t = row["text"]
            if t and not t.startswith("삭제"):
                result[prefix + k] = Unit(prefix + k, t, v["id"], last)
    return result


def exact(text, unit):
    # Do not quote an isolated paragraph with an unresolved cross-reference.
    s = clean(unit.text)
    if re.search(r"전항|전조|제\d+항|본문|단서|각호|다만|이경우|그러하지|준용", s):
        return
    if clean(text) == s and terminal_ok(text):
        return proof(text, "whole_paragraph", True, [unit])


def terminal_ok(text):
    return parse(text).atom is not None


def projected(text, unit):
    """Project one enumerated decision. No projection across a proviso, disjunction or shared negation."""
    m = re.fullmatch(
        r"(.+사건에관한피고인의)([가-힣,]+)의결정은(소송기록이[가-힣]+까지는)([가-힣]+법원이)이를(하여야한다|해야한다)",
        clean(unit.text),
    )
    if not m or "또는" in m[2] or "제외" in m[2]:
        return
    items = re.split(",|와그", m[2])
    if len(items) < 2 or not all(items):
        return
    # Only complete, self-contained legal nouns. Never expand an anaphoric tail.
    for item in items:
        if item not in {"구속", "구속기간갱신", "구속취소", "보석", "보석의취소", "구속집행정지"}:
            continue
        sentence = m[1] + item + "의결정은" + m[3] + m[4] + m[5]
        q = clean(text)
        if q.startswith(m[1][:-1] + item + "의결정은"):
            q = m[1] + q[len(m[1]) - 1 :]
        if compare(parse(q), parse(sentence)) is True:
            return proof(
                text, "enumerated_decision", True, [unit], item=digest(item), condition=digest(m[3])
            )


def exclusion(text, units):
    """Translate a named rule only after checking its statutory definition and explicit exclusion."""
    q = re.fullmatch(
        r"(자백보강법칙|자백의보강법칙|형사소송법제310조)(?:은|는|의규정은)(?:「즉결심판에관한절차법」에따른)?(즉결심판절차)에(?:는|서도|서는)?(적용된다|적용되지않는다|적용되지아니한다)",
        clean(text),
    )
    if not q:
        return
    law = units.get("cpa.310.0")
    special = units.get("summary.10")
    if (
        not law
        or not special
        or clean(law.text)
        != "피고인의자백이그피고인에게불이익한유일의증거인때에는이를유죄의증거로하지못한다"
    ):
        return
    m = re.fullmatch(
        r"제10조\(증거능력\)(.+?)에있어서는형사소송법(제[0-9제조항,및]+)의규정은적용하지아니한다",
        clean(special.text),
    )
    if m and m[1] == q[2] and "제310조" in re.split(",|및", m[2]):
        return proof(
            text, "express_nonapplication", q[3] != "적용된다", [law, special], scope=digest(q[2])
        )


def objection(text, units):
    rule = units.get("r.135-2.0")
    if not rule:
        return
    # Resolve both references; the proviso narrows the available reasons for a ruling.
    m = re.fullmatch(
        r"법제(\d+)조제(\d+)항의규정에의한이의신청은(.+?)있거나(.+?)함을이유로하여이를할수있다\.다만,법제(\d+)조의규정에의한결정에대한이의신청은(.+?)있음을이유로하여서만이를할수있다",
        clean(rule.text),
    )
    if not m or m[3] != m[6]:
        return
    main = units.get(f"cpa.{m[1]}.{m[2]}")
    ruling = units.get(f"cpa.{m[5]}.0")
    if not main or not ruling:
        return
    parties = re.fullmatch(r"([가-힣,]+)은증거조사에관하여이의신청을할수있다", clean(main.text))
    action = re.fullmatch(
        r"(법원)은제\d+조및제\d+조의\d+의(증거신청)에대하여결정을하여야하며직권으로증거조사를할수있다",
        clean(ruling.text),
    )
    if not parties or not action:
        return
    q = re.fullmatch(
        r"([가-힣,]+)은(증거신청에대한법원의결정|법원의증거신청에대한결정)에대하여는?(.+)경우에이의신청을할수있다",
        clean(text),
    )
    if not q or q[1] != parties[1]:
        return
    allowed = m[3] + "있는"
    extra = m[4] + "한"
    if q[3] not in (allowed, extra, m[3] + "있거나" + extra):
        return
    return proof(
        text,
        "exclusive_objection_ground",
        q[3] == allowed,
        [main, ruling, rule],
        allowed=digest(allowed),
        offered=digest(q[3]),
    )


class Norms:
    def __init__(self, units):
        self.units = units
        self.entries = {}
        self.projections = []
        for u in units.values():
            if u.id.startswith(("cpa.", "r.")):
                self.entries.setdefault(clean(u.text), []).append(u)
                if "피고인의" in u.text and "결정은" in u.text:
                    self.projections.append(u)

    def match(self, text):
        for unit in self.entries.get(clean(text), ()):
            if p := exact(text, unit):
                yield p, 222
        for unit in self.projections:
            if p := projected(text, unit):
                yield p, 225
        for f in (objection, exclusion):
            if p := f(text, self.units):
                yield p, 225
