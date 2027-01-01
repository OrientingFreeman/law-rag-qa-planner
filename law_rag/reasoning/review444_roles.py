"""442. Restore shared recipients while retaining the condition and both objects."""

import re
from .effect438_forms import Effect, formula, surface, pair
from .route372_scope import statute
from .route372_rank import provisions
from .syntax322_index import usable

ITEM = r"(상소할기간|상소기간|상소할법원|상소법원|공판기일|공판장소|구속사실|구속사유)"
PERSON = r"(피고인|피의자|변호인|검사)에게"
NOTICE = re.compile(
    r"(?:(형을선고하는경우|유죄판결을선고하는경우|구속하는경우)(?:에는|에)?,?)?"
    r"(재판장|법원|검사|법원사무관등)(은|는)(?:"
    + PERSON
    + r")?"
    + ITEM
    + r"(과|와|뿐만아니라)"
    + ITEM
    + r"(을|를)(?:"
    + PERSON
    + r")?"
    r"(고지|통지)(하여야한다|해야한다)"
)
ALIASES = {"상소기간": "상소할기간", "상소법원": "상소할법원"}


def notice(raw):
    m = NOTICE.fullmatch(surface(raw))
    if not m:
        return
    condition, actor, topic, before, a, link, b, acc, after, verb, _ = m.groups()
    if (
        bool(before) == bool(after)
        or topic != pair(actor)[0]
        or acc != pair(b)[1]
        or link not in ("뿐만아니라", "과" if pair(a)[0] == "은" else "와")
    ):
        return
    names = [ALIASES.get(t, t) for t in (a, b)]
    if len(set(names)) != 2:
        return
    return formula(
        "notice",
        *(
            Effect(
                condition or "",
                verb + ":" + item,
                True,
                actor + "|" + (before or after) + "|" + verb + "|" + item,
            )
            for item in names
        ),
    )


def notices(idx, x):
    for k, row in sorted(provisions(idx)):
        if not k.startswith("cpa.") or not usable(row):
            continue
        f = notice(row["text"])
        if f and x.query in {e.query for e in f.effects}:
            if x.guard != f.effects[0].guard:
                yield "different_condition", None, ()
            elif data := statute(idx, k):
                yield "shared_recipient", True, (
                    dict(data[1], action=x.action, guard=x.guard),
                )


DEFENSE = re.compile(
    r"피고인이(범행현장부재(?:\(alibi\))?|정당방위|긴급피난|심신상실)(을|를)주장한경우(?:에는|에)?,?이에대한(거증책임|입증책임|증명책임)은(검사|피고인)에게있다"
)


def defense(raw):
    m = DEFENSE.fullmatch(surface(raw))
    if not m:
        return
    subject = m[1].removesuffix("(alibi)")
    if m[2] != pair(subject)[1]:
        return
    premise = "피고인이" + subject + m[2] + "주장한경우"
    return formula(
        "defense",
        Effect(
            premise,
            m[3],
            True,
            premise + "," + subject + "에대한" + m[3] + "은" + m[4] + "에게있다",
        ),
    )
