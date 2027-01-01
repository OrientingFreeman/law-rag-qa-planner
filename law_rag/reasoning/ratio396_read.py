"""394. Align one complete rule with a second source field and all legal dependencies."""

from dataclasses import dataclass
import re
from .match366_frame import surface, digest
from .ratio396_spans import clauses, fragments, numbered
from .ratio396_laws import verify
from .dep384_logic import compile_text
from .exam_precedent_sources import OPINION


@dataclass(frozen=True)
class Rule:
    method: str
    key: tuple
    sign: bool
    units: tuple
    specific: bool


def contested(doc, idx, key):
    b = idx.book
    if doc["day"] > b.day:
        raise ValueError("future judgment")
    return (
        key in b.alerts
        or doc["ref"] in b.tl.held
        or doc["ref"] in idx.supplement.held
        or OPINION.search(doc["issue"] + doc["summary"])
    )


# The same event, expressly tolerated even under the condition, is covered
# when that condition obtains. Do not convert "only if" or an exception.
CONCESSION = re.compile(
    r"([가-힣]{3,120})한다하더라도,?([가-힣]{3,110}다고)볼수(있|없)다"
)
LIMIT = re.compile(
    "경우|원심|한하여|항상|다만|예외|때에는|제외|없이는|불구|일부|별도|하여야|오직|한정|위와|이러한|그러한|그러나|라면|만으로|더라도|각각|준용|이에따라"
)


def agreed(text, summary, kind):
    if text not in {surface(s) for _, s in fragments(summary)}:
        return
    m = CONCESSION.fullmatch(text)
    if (
        m
        and not LIMIT.search(m[1] + m[2])
        and re.match(r"(?:피고인|피의자|검사|변호인|법원|재판장)[은는이가]", m[1])
    ):
        return "concession", (m[1] + "한", m[2]), m[3] == "있"
    if kind == "principle" and "원심" not in text:
        f = compile_text(text, authority=True)
        if f and len(f.effects) == 1:
            leaf = f.effects[0]
            return "whole_reason", next(leaf.keys()), leaf.sign


# A missing summary permits a much narrower check. The complete proposition
# must occur in the reasons, with a matching numbered issue, direction and law.
LATE = re.compile(
    r"(?P<form>변호인선임신고서)를제출하지(?:아니한|않은)(?P<actor>변호인)이(?P=actor)명의로"
    r"(?P<order>약식명령에대하여)?(?P<act>정식재판청구)서(?P<only>만|를)제출하고,?"
    r"(?P<law>형사소송법제453조제1항이정하는)?(?P=act)기간경과후에비로소(?P=form)를제출한"
)
EFFECT = re.compile(
    r"(?:변호인명의로제출한)?위정식재판청구서는적법·유효한정식재판청구로서의"
)


def filing(s, field):
    m = LATE.match(s)
    if not m or (field != "claim" and (m["only"] != "만" or m["order"])):
        return
    if bool(m["law"]) != (field == "reason"):
        return
    tail = s[m.end() :]
    if field == "issue":
        end = re.fullmatch(
            r"경우,위정식재판청구서의정식재판청구로서의효력유무\((적극|소극)\)", tail
        )
    elif field == "reason":
        end = re.fullmatch("경우," + EFFECT.pattern + "효력이(있|없)다", tail)
    else:
        if not EFFECT.fullmatch(tail):
            return
        end = None
    if field != "claim" and not end:
        return
    return (m["form"], m["actor"], m["act"]), bool(end and end[1] in ("적극", "있"))


# A discretionary reduction and a mandatory one are different legal issues.
OPTIONAL = re.compile(
    r"피고인이(?P<ground>자수)하였다하더라도(?P=ground)한자에대하여는법원이임의로형을감경할수있음에불과한것으로서"
    r"(?:원심|법원)이(?P=ground)감경을하지아니하였다거나(?P=ground)감경주장에대하여판단을하지아니하였다하여위법하다고할수(없|있)다"
)
OMISSION = re.compile(
    r"법원이유죄판결을하면서이유에서(자수)감경주장에대하여판단을하지(?:아니하여도|않아도)"
)


def interpret(text, kind, items, laws, independent):
    issue = surface(items["issue"].raw)
    note = items["summary"]
    if not note:
        if (
            kind != "principle"
            or not items["issue"].number
            or not {"cpa.32.1", "cpa.453.1"} <= laws
        ):
            return
        event = filing(text, "reason")
        if event and event == filing(issue, "issue"):
            return "late_filing", *event, True
        return
    if m := OPTIONAL.fullmatch(text):
        if (
            text == surface(note.raw)
            and {"criminal.52.1", "cpa.323.2"} <= laws
            and "자수감경주장" in issue
            and issue.endswith("여부(소극)" if m[2] == "없" else "여부(적극)")
        ):
            return "discretionary_omission", (m[1],), m[2] == "있", True
        return
    if not independent and kind != "principle":
        return
    a = agreed(text, note.raw, kind)
    if a and not re.search(r"\((?:한정)?(?:소극|적극)\)", issue):
        return *a, False


def read(index, hit):
    key = hit.key
    doc = index.book.tl.docs.get(key)
    if not doc or contested(doc, index, key):
        return "review", ()
    items = numbered(doc, hit)
    if not items:
        return "numbering", ()
    parts = tuple(clauses(doc))
    if not parts:
        return "no_clause", ()
    state, units = verify(index, items["articles"].raw, doc["day"])
    if not units:
        return state, ()
    matches = []
    for p in parts:
        independent = re.search(r"[.,]\s*한편\s+$", doc["body"][: p.start])
        value = interpret(p.text, p.kind, items, {u["id"] for u in units}, independent)
        if not value:
            continue
        method, pattern, sign, specific = value
        unit = dict(
            id=key,
            day=doc["day"],
            ref=doc["ref"],
            document=digest(doc),
            hash=p.raw_hash,
            span=[p.start, p.end],
            sections={k: v.stamp if v else None for k, v in items.items()},
            binding=digest([method, pattern, sign]),
        )
        matches.append(Rule(method, pattern, sign, (unit, *units), specific))
    if len(matches) != 1:
        return ("ambiguous" if matches else "no_crosscheck"), ()
    return "eligible", tuple(matches)


def match(rule, leaf):
    if rule.method == "whole_reason":
        if next(leaf.keys()) != rule.key or (
            rule.sign != leaf.sign and not leaf.invertible
        ):
            return
    else:
        if len(leaf.guards) != 1 or leaf.guards[0][1] != "if":
            return
        guard = leaf.guards[0][0]
        if rule.method == "concession":
            if leaf.family != "view" or (guard, leaf.body) != rule.key:
                return
        elif rule.method == "late_filing":
            event = filing(guard + leaf.body, "claim")
            if leaf.family != "valid" or not event or event[0] != rule.key:
                return
        elif rule.method == "discretionary_omission":
            m = OMISSION.fullmatch(leaf.body)
            if (
                leaf.family != "unlawful"
                or not m
                or (m[1],) != rule.key
                or guard != m[1] + "가임의적감경사유인"
            ):
                return
        else:
            return
    return rule.sign == leaf.sign
