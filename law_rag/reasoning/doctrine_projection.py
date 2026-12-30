"""Closed projections. Bind the actors, objects, ordering and full effect before comparison."""

import re
from .doctrine_frames import readings, locate, excluded, SPLIT
from .exam_live import digest

# A statement to one examiner does not absorb the response to another.
EXAMINER = r"(검사가|변호인이|재판장이)"
QUESTION = r"신문(?:을)?할때에(?:는)?"
REPORT = r"(?:공소사실을)?(?:모두|전부)사실과다름없다(?:라)?고진술"
DENIAL = r"(범의나공소사실|공소사실|범의)(?:을|를)?부인(?:하였다면|하더라도|한경우)"
TARGET = r"그공소사실은(간이공판절차에의하여심판할대상)"
RESPONSE = re.compile(
    r"(?:피고인이공소사실에대하여"
    + EXAMINER
    + QUESTION
    + r"|"
    + EXAMINER
    + r"공소사실에대하여"
    + QUESTION
    + r"피고인이)"
    + REPORT
    + r"(?:하였으나|하였다면|하였더라도)"
    + EXAMINER
    + QUESTION
    + DENIAL
    + TARGET
    + r"(이아니다|에해당하지않는다|에해당한다|이다)"
)


def response(text):
    s = text.replace("'모두사실과다름없다'", "모두사실과다름없다")
    m = RESPONSE.fullmatch(s)
    if m and (m[1] or m[2]) != m[3]:
        return (m[1] or m[2], m[3], m[4], m[5]), m[6] in ("에해당한다", "이다")


def examination(item, text):
    # The next sentence fragment concerns the separate admissibility effect only.
    first, sep, last = item.text.partition("고따라서")
    if sep:
        if (
            not first.endswith("대상이아니")
            or not last.startswith("피고인의법정에서의진술을제외한나머지증거들은")
            or not last.endswith("유죄의증거로삼을수없다")
        ):
            return
        first += "다"
    a, b = response(first), response(text)
    if a and b and a[0] == b[0]:
        return a[1] == b[1], dict(
            examiners=a[0][:2],
            denial=a[0][2],
            target=a[0][3],
            span=(0, len(first) - int(bool(sep))),
        )


# Identity split by a final judgment. Bind arbitrary, distinct symbols and require
# the proposed addition to be the later offence. Never infer from the default alone.
NAME = r"([A-Z甲乙丙丁])"
SAME = r"동일성이인정되는"
ACTION = r"(검사)는공소장변경절차에의하여"
ADD = r"범죄사실을공소사실로추가할수(?:는)?"
SPLIT_CLAIM = re.compile(
    r"포괄일죄인(영업범|상습범)(?:으로|에서)공소제기된"
    + NAME
    + r"범죄사실과"
    + SAME
    + NAME
    + r"범죄사실이추가로발견되었고\2\3범죄사이에이들과"
    + SAME
    + NAME
    + r"범죄사실에대한유죄의확정판결이있는(?:경우|때)(?:에는)?"
    + ACTION
    + r"\3"
    + ADD
    + r"(있다|없다)"
)


def identity_split(items, text):
    claim = SPLIT_CLAIM.fullmatch(text)
    if not claim or len(set(claim.group(2, 3, 4))) != 3 or len(items) != 3:
        return
    a, b, c = items
    if len({(x.source, x.unit) for x in items}) != 1 or a.unit != ".".join(x.text for x in items):
        return
    default = re.fullmatch(
        r"포괄일죄인(영업범|상습범)에서공소제기의효력은공소가제기된범죄사실과"
        + SAME
        + r"범죄사실의전체에미치므로공판심리중에그범죄사실과"
        + SAME
        + r"범죄사실이추가로발견된경우에"
        + ACTION
        + r"그"
        + ADD
        + r"있다",
        a.text,
    )
    boundary = re.fullmatch(
        r"그러나공소제기된범죄사실과추가로발견된범죄사실사이에그범죄사실들과"
        + SAME
        + r"또다른범죄사실에대한유죄의확정판결이있는때에는추가로발견된확정판결후의범죄사실은공소제기된범죄사실과분단되어동일성이없는별개의범죄가된다",
        b.text,
    )
    result = re.fullmatch(
        r"따라서이때"
        + ACTION
        + r"확정판결후의"
        + ADD
        + r"없고별개의독립된범죄로공소를제기해야한다",
        c.text,
    )
    if (
        default
        and boundary
        and result
        and default[1] == claim[1]
        and default[2] == claim[5] == result[1]
    ):
        return claim[6] == "없다", dict(
            charged=claim[2],
            additional=claim[3],
            intervening=claim[4],
            actor=claim[5],
            kind=claim[1],
        )


NOTE = re.compile(r"\((?:같은법|형사소송법)제(\d+)조제(\d+)항\)")


def restatements(k, d, laws):
    """A verbatim statutory premise immediately explains the same coordinated
    conclusion in both locations. Keep the entire tail and the shared subject."""
    if "형사소송법" not in d["articles"] or excluded(d):
        return
    head = readings(d["summary"])
    body = readings(SPLIT.split(d["body"])[1])
    for m in NOTE.finditer(body):
        key = f"cpa.{m[1]}.{m[2]}"
        if key not in laws or f"제{m[1]}조제{m[2]}항" not in "".join(d["articles"].split()):
            continue
        base = readings(laws[key].text)
        if not base.endswith("할수있다"):
            continue
        premise = base[:-1] + "는것이므로"
        tail = body[m.end() :].split(".", 1)[0]
        pair = re.fullmatch(
            r"([^().]{3,50}(?:은|는))([^().]{4,60}수있고)(다시[가-힣]+할필요가없다)", tail
        )
        if not pair or re.search("다만|제외|불구|한하여|이사건|원심|피고인", tail):
            continue
        a = locate(head, premise + tail)
        b = locate(body, premise + m[0] + tail)
        if not a or not b or b[0] + len(premise) != m.start():
            continue
        if head[a[1] : a[1] + 1] not in ("", ".") or body[b[1] : b[1] + 1] not in ("", "."):
            continue
        offsets = (0, pair.start(3), len(tail))
        atoms = [
            dict(
                subject=digest(pair[1]),
                hash=digest(tail[i:j]),
                summary=(a[0] + len(premise) + i, a[0] + len(premise) + j),
                reasons=(m.end() + i, m.end() + j),
            )
            for i, j in zip(offsets, offsets[1:])
        ]
        yield tail, key, dict(
            id=f"{k}@{m.start()}",
            hash=digest(tail),
            source=k,
            ref=d["ref"],
            day=d["day"],
            summary=a,
            reasons=b,
            atoms=atoms,
            document=digest(d),
        )
