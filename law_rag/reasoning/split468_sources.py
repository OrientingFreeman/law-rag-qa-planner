"""466. Support each procedural consequence with its own dated source."""

from .match366_frame import surface, digest
from .align304_sections import restore
from .ratio396_read import contested
from .link402_cite import verify, select
from .guard456_history import item
from .link402_quote import constitution
from .route372_scope import statute
from .review444_roles import notice
from .split468_parse import REACH

NO = ("other", None, ())
BLOCK = ("restriction", None, ())
# Full-document pins bound to issue, reasons and deciding language.
# The en banc records require a unanimous disposition. For art. 342
# use only the general first holding, not the special forfeiture law.
REVIEW = {
    "retention": (
        "2007도3906",
        1,
        "3f6b4d7cab8bab30eecb3c7eb99d950a8398c1d33eae6e8641f4413907944f37",
        (10, 11),
        (
            "정식재판청구",
            "반환하지않고보관",
            "이미적법하게제기된",
            "위법하게된다고할수도없다",
            "원심판단은정당",
        ),
        "preserved",
    ),
    "void_from_start": (
        "2011도2631",
        1,
        "1489280976d4a3a008c1fbf5c57ccc7fc5f2483fcd27dbaba8f69976423439f1",
        (13, 14, 24, 33),
        (
            "당초부터위헌",
            "제325조에따라무죄를선고하여야한다",
            "면소사유에해당한다고할수없다",
            "관여법관의일치된의견",
        ),
        "무죄",
    ),
    "inseparable": (
        "2008도5596",
        1,
        "ef4de0f972c25569d39e3482768023b8057ec7f5f17e2afb6c109c0c8494bd47",
        (10, 14, 16),
        (
            "불가분의관계에있는재판의일부",
            "피고사건전부에미쳐그전부가상소심에이심",
            "변경",
            "관여법관의일치된의견",
        ),
        "yes",
    ),
    "ideal": (
        "2005도10233",
        2,
        "97f10e79f25615caf9caaf9e9b923080235821002089ab420ad8237a596d852c",
        (12,),
        ("상상적경합관계", "기판력은다른죄에대하여도미치는것"),
        "yes",
    ),
    "exhibition": (
        "2005도10233",
        3,
        "97f10e79f25615caf9caaf9e9b923080235821002089ab420ad8237a596d852c",
        (12, 13, 14),
        (
            "기념전시회",
            "공사대금",
            "상상적경합관계",
            "기판력이이사건공소사실2에대해서도미친다",
            "원심의위와같은판단은옳고",
        ),
        "yes",
    ),
}


def law(idx, x):
    if x.subject == "notice":
        result = []
        for key, row in idx.book.current["rows"].items():
            if not key.startswith("cpa."):
                continue
            f = notice(row["text"])
            if not f or x.query not in {v.query for v in f.effects}:
                continue
            if x.basis != (f.effects[0].guard,):
                result.append(("different_guard", None, ()))
                continue
            if pair := statute(idx, key):
                result.append(("notice", True, (dict(pair[1], action=x.action),)))
        return result or [("missing_notice", None, ())]
    if x.subject == "inseparable" and x.action == "reach":
        pair = statute(idx, "cpa.342.2")
        if pair and surface(pair[0]["text"]) == REACH:
            return [("statutory_reach", x.value == "yes", (pair[1],))]
        return [("continuity", None, ())]
    if x.action == "grounds":
        if x.subject == "상고":
            # A violation by itself does not establish impact on the judgment.
            return [("impact_unresolved", None, ())]
        data = item(idx, "361-5.0", "9", idx.book.day)
        if data:
            raw = idx.book.current["rows"]["cpa.361-5.0"]["text"]
            head, body, _, _ = select(raw, "9")
            if (
                surface(head)
                == "다음사유가있을경우에는원심판결에대한항소이유로할수있다"
                and surface(body) == x.query
            ):
                return [("enumerated", True, (data,))]
        return [("item_or_history", None, ())]
    return []


def check(idx, h, x):
    if h.lane not in ("issue", "summary"):
        return NO
    d = idx.book.tl.docs.get(h.key)
    if not d:
        return NO
    if contested(d, idx, h.key):
        if x.subject == "filing" and d["ref"] == "2006도1427":
            return "held_opinion", None, ()
        return "review", None, ()
    if x.subject == "appeal_dismissal" and d["ref"] == "93도836":
        return "different_route", None, ()
    if x.subject == "private_inducement" and d["ref"] == "2006도2339":
        return "narrower_facts", None, ()
    if x.subject in ("intercept", "lending") and d["ref"] in (
        "2010도9016",
        "2010도13801",
    ):
        return "special_statute_pending", None, ()
    spec = REVIEW.get(x.subject)
    if not spec or (d["ref"], h.number) != spec[:2]:
        return NO
    if digest(d) != spec[2]:
        return BLOCK
    if x.subject == "exhibition" and x.action != "reach":
        return "separate_property", None, ()
    fields = {}
    for k in ("issue", "summary", "articles"):
        if k == "summary" and not d[k]:
            continue
        unit = next((p for p in restore(d[k]).items if p.number == h.number), None)
        if not unit:
            return BLOCK
        fields[k] = unit
    if h.lane not in fields or digest(fields[h.lane].raw) != h.stamp:
        raise ValueError("changed section")
    if x.subject in ("void_from_start", "inseparable"):
        phrase = (
            "제325조에따라무죄를선고하여야한다"
            if x.subject == "void_from_start"
            else "피고사건전부에미쳐그전부가상소심에이심"
        )
        if phrase not in surface(fields["summary"].raw):
            return BLOCK
    lines = d["body"].splitlines(keepends=True)
    texts = []
    spans = []
    for i in spec[3]:
        start = sum(map(len, lines[:i]))
        t = lines[i].rstrip()
        spans.append(dict(span=[start, start + len(t)], hash=digest(t)))
        texts.append(surface(t))
    if any(word not in "".join(texts) for word in spec[4]):
        return BLOCK
    status, refs = verify(idx, fields["articles"].raw, d["day"], constitution)
    if not refs:
        return status, None, ()
    u = dict(
        id=h.key,
        ref=d["ref"],
        day=d["day"],
        document=spec[2],
        sections={k: p.stamp for k, p in fields.items()},
        reasons=spans,
        action=x.action,
        basis=digest(x.basis),
        **spans[0],
    )
    return x.subject, x.value == spec[5], (u, *refs)
