"""399. Rejoin a quoted proviso before comparing the court's own conclusion."""

from hashlib import sha256
import re
from .match366_frame import surface, digest
from .auto298_text import paragraphs, NEXT_LIMIT

# Korean Constitution, Act 10, effective 1988-02-25, National Law Information Center.
# https://www.law.go.kr/LSW/lsInfoP.do?lsiSeq=61603
# SHA-256 of each numbered paragraph (no numeral, layout, comma or final period).
PINS = {
    "1": "439f2f07581a4e3e356895576d6966563ab08bc23d6ab93975ffd0ee6be9bebd",
    "3": "cfef9c64dc6fd40bebbf322e22a5e440a43fdf1be20cf762628ea056c15034c1",
}


def fingerprint(raw):
    canonical = re.sub(r"[\s,]", "", raw.replace("ㆍ", "·")).removesuffix(".")
    return sha256(canonical.encode()).hexdigest()


def constitution(ref, since, day):
    family, art, para, item = ref
    if (
        family != "constitution"
        or art != "12"
        or para not in PINS
        or item
        or not "1988-02-25" <= since <= day <= "2020-12-31"
    ):
        return
    return [
        dict(
            id="constitution.12." + para,
            day="1988-02-25",
            source="l61603",
            hash=PINS[para],
            since=since,
        )
    ]


def joined(doc):
    ps = paragraphs(doc)
    for i, (p, t) in enumerate(zip(ps, ps[1:])):
        if p.kind != "principle" or t.kind != "dependent":
            continue
        if i + 2 < len(ps) and NEXT_LIMIT.search(surface(ps[i + 2].text)):
            continue
        raw = doc["body"][p.start : t.end]
        parts = raw.split('"')
        if (
            len(parts) != 3
            or surface(parts[0]) != "헌법제12조제3항은"
            or fingerprint(parts[1]) != PINS["3"]
            or not surface(t.text).startswith("다만")
        ):
            continue
        tail = surface(parts[2])
        if tail.startswith("고규정하고있는바,"):
            yield p.start, t.end, tail.removeprefix("고규정하고있는바,")


# Do not project the rule on an investigating officer onto the trial court.
ENDING = re.compile(
    r"형사재판을주재하는(법원)이(피고인)에대하여(구속영장)을발부하는경우에도"
    r"(검사)의신청이있어야한다는것이(?:그|위)규정의취지라고볼수는(없|있)다(?:할것이다)?"
)
ISSUE = re.compile(
    r"(법원)이재판중인(피고인)에대하여(구속영장)을발부하는경우에도"
    r"반드시(검사)의신청이있어야하는지여부\((적극|소극)\)"
)
GUARD = re.compile(
    r"(?:헌법상영장제도와적법절차원칙의규정취지에비추어볼때,)?"
    r"형사재판중인(피고인)에대하여(법원)이(구속영장)을발부하는"
)


def meaning(s):
    prefix, _, tail = s.rpartition(",")
    m = ENDING.fullmatch(tail)
    if not m or re.search(
        "다만|제외|예외|아니|불구|과는달리|한하여|하지않|이사건|원심", prefix
    ):
        return
    intro = prefix.replace("위규정은", "헌법제12조제3항은").replace(
        "있다할것이고", "있고"
    )
    if not (
        intro.startswith(
            "헌법상영장제도의취지에비추어볼때,헌법제12조제3항은헌법제12조제1항과함께"
        )
        and "적법절차의원칙" in intro
        and "범죄수사를위하여" in intro
        and "수사기관중검사만" in intro
    ):
        return
    return m.groups()[:4], m[5] == "있", digest(intro)


def warrant(doc, items, ids):
    if not items["summary"] or ids != {"constitution.12.1", "constitution.12.3"}:
        return
    question = ISSUE.fullmatch(surface(items["issue"].raw))
    note = meaning(surface(items["summary"].raw))
    if (
        not question
        or not note
        or note[:2] != (question.groups()[:4], question[5] == "적극")
    ):
        return
    spans = [(a, b) for a, b, s in joined(doc) if meaning(s) == note]
    if len(spans) == 1:
        return "warrant_scope", note[0], note[1], spans[0]


def applies(leaf, key):
    if leaf.family != "need" or len(leaf.guards) != 1 or leaf.guards[0][1] != "if":
        return False
    g = GUARD.fullmatch(leaf.guards[0][0])
    return bool(
        g and (g[2], g[1], g[3]) == key[:3] and leaf.body == key[3] + "의신청이"
    )
