"""377. Compile dated atomic facts without seeing any questions or answer sheets."""

from collections import defaultdict
import re
from .atom378_plan import Atom, predicate_atom, surface, SINGLE, remedy
from .bridge328_index import current as edition
from .route372_scope import statute
from .atom378_guards import clauses
from .scope338_links import paragraph
from .syntax322_index import usable
from .match366_frame import digest

MODES = re.compile(
    r"(고소|고발)또는(고소|고발)은서면또는구술로써검사또는사법경찰관에게하여야한다"
)
WRITING = re.compile(
    r"(변호인의선임)은심급마다변호인과연명날인한서면으로제출하여야한다"
)
WAIVER = re.compile(
    r"(상소|항소)의(포기|취하)또는(취하|포기)는서면으로하여야한다\.단,공판정에서는구술로써할수있다"
)
LIST = re.compile(
    r"다음사유가있을경우에는원심판결에대한(항소이유|상고이유)로할수있다\."
)
EXCEPTION = re.compile(r"제(\d+)항에도불구하고(법원)은직권으로(증거)를조사할수있다")
BASE = re.compile(
    r"(공판준비기일)에서신청하지못한(증거)는다음각호의어느하나에해당하는경우에한하여(공판기일)에신청할수있다\."
)
APPLICANT = re.compile(
    r"(법원)은범죄로인한피해자또는그법정대리인\(피해자가사망한경우에는"
    r"([가-힣·]+)를포함한다\.이하이조에서“(피해자등)”이라한다\)의신청이있는때에는"
    r"그\3을증인으로신문하여야한다\.다만,다음각호의어느하나에해당하는경우에는그러하지아니하다\."
)
OPPORTUNITY = re.compile(
    r"(법원)은제(\d+)항에따라(피해자등)을신문하는경우피해의정도및결과,피고인의처벌에관한의견,"
    r"그밖에당해사건에관한의견을진술할기회를주어야한다"
)


def items(raw):
    parts = re.split(r"\s+(\d+)\.\s+", raw.strip())
    if len(parts) < 3 or parts[1::2] != [str(i + 1) for i in range(len(parts) // 2)]:
        return "", ()
    if any(not x.strip() for x in parts[2::2]):
        return "", ()
    return surface(parts[0]) + ".", tuple(map(surface, parts[2::2]))


def current(book, key, index=None):
    if key.startswith("rules."):
        if index is None or index.book is not book:
            return
        return statute(index, key)
    pair = paragraph(book, key)
    if not pair:
        return
    u = pair[1]
    if u["day"] > book.day or u["id"] != key:
        raise ValueError("detached provision")
    return book.current["rows"][key], u


def link(book, key, n):
    prefix, part = key.rsplit(".", 1)
    if int(n) >= int(part):
        return
    parent = current(book, prefix + "." + n)
    if parent and parent[0].get("items"):
        return parent


def compile_row(book, key, row, u):
    raw = row["text"]
    s = surface(raw)
    if usable(row) and (m := SINGLE.fullmatch(s)):
        yield remedy(m), (u,)
    if key.startswith("rules."):
        return
    if row.get("items"):
        head, values = items(raw)
        if m := LIST.fullmatch(head):
            for n, reason in enumerate(values, 1):
                if reason != "삭제":
                    yield Atom("listed_ground", (reason, m[1])), (
                        dict(u, item=n, item_hash=digest(reason)),
                    )
        return
    if usable(row) and (parts := clauses(raw)):
        guard, predicates = parts
        for p in predicates:
            yield predicate_atom(guard, p), (u,)
    if (m := MODES.fullmatch(s)) and m[1] != m[2]:
        for act in m.groups():
            for mode in ("구두", "서면"):
                yield Atom("available", (act, mode)), (u,)
    elif m := WRITING.fullmatch(s):
        yield Atom("available", (m[1], "서면")), (u,)
        # An affirmative requirement for a signed writing excludes speech alone.
        yield Atom("available", (m[1], "구두"), False), (u,)
    elif (m := WAIVER.fullmatch(s)) and m[2] != m[3]:
        for action in (m[2], m[3]):
            act = m[1] + "의" + action
            yield Atom("available", (act, "서면")), (u,)
            yield Atom("available", (act, "구두")), (dict(u, venue="공판정"),)
    elif (m := EXCEPTION.fullmatch(s)) and (parent := link(book, key, m[1])):
        head, values = items(parent[0]["text"])
        base = BASE.fullmatch(head)
        if not base or base[2] != m[3] or len(values) < 2:
            return
        scope = (base[1], base[2], m[2], base[3], m[3] + "조사")
        yield Atom("covered_material", scope), (parent[1], u)
        yield Atom("own_motion", scope), (parent[1], u)
        restriction = "그신청으로인하여소송을현저히지연시키지아니하는때"
        if values.count(restriction) == 1:
            # Only the express override defeats this condition. The remaining
            # items alone say nothing about the court's own-motion power.
            yield Atom("delay_required", scope, False), (
                dict(parent[1], item=values.index(restriction) + 1),
                u,
            )
    elif (m := OPPORTUNITY.fullmatch(s)) and (parent := link(book, key, m[2])):
        head, exceptions = items(parent[0]["text"])
        base = APPLICANT.fullmatch(head)
        if (
            not base
            or (base[1], base[3]) != (m[1], m[3])
            or not any(x != "삭제" for x in exceptions)
        ):
            return
        people = base[2].split("·")
        if len(set(people)) != len(people) or not all(people):
            return
        for person in people:
            scope = (m[1], person, "death", "requested", "statutory_exceptions")
            yield Atom("eligible", scope), (parent[1], u)
            yield Atom("examine", scope), (parent[1], u)
            for subject in ("피해의정도및결과", "처벌에관한의견"):
                yield Atom("opportunity", scope + (subject,)), (parent[1], u)


def catalog(book, index=None):
    facts = defaultdict(list)
    for k in sorted(book.current["rows"]):
        if k.startswith("cpa.") and (data := current(book, k)):
            for atom, units in compile_row(book, k, *data):
                facts[atom.key].append((atom.sign, units))
    if index is not None and (v := edition(index.laws, "rules", book.day)):
        for name in sorted(v.rows):
            key = "rules." + name
            if data := current(book, key, index):
                for atom, units in compile_row(book, key, *data):
                    facts[atom.key].append((atom.sign, units))
    return dict(facts)
