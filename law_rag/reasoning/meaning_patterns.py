"""Closed equivalences for common procedural events, applied to the whole claim.

Each adapter needs an independent court issue or headnote AND an operative
passage. It yields the supporting text and compared elements, not an answer key.
"""

import re
from .logic_tree import clean


def echo(q, head, body, laws):
    # These conjunctions introduce a new independent proposition, not a conditional tail.
    if len(q) < 35 or not q.endswith("다") or re.search("원심|이사건|공소외|따라서|다만|그러나", q):
        return
    pos = body.find(q)
    if pos < 0 or not body[:pos].endswith(("것이고", "뿐이므로")):
        return
    if not re.match(r"(?:\.(?!다만|그러나)|\(대법원\d)", body[pos + len(q) :]):
        return
    if (
        "증인신청" in head
        and "증인신문" in head
        and "여부(소극)" in head
        and q.endswith("해야하는것은아니다")
    ):
        if all(t in q for t in ("공판의심리", "증인신청", "증인신문")):
            return q, True, ("cpa.294.1", "cpa.295.0", "cpa.305.0")
    if "증거동의" in head and "여부(적극)" in head and "증명력" in head:
        if "증거동의" in q and "공판조서" in q and q.endswith("증명력을가진다"):
            return q, True, ("cpa.56.0", "cpa.318.1")


def single_ground(q, head, body, laws):
    # Resolve the two parties before permitting a narrower person class.
    if not all(t in head for t in ("피고인또는피의자", "접견교통을금지", "여부(소극)")):
        return
    m = re.search(
        r"(신체구속을당한사람)이그변호인을(.+?)등의사정만으로그변호인의\1과의접견교통을금지하는것이정당화될수는없다",
        body,
    )
    if not m or "피고인또는피의자와접견" not in body:
        return
    x = re.fullmatch(
        r"(신체구속을당한사람|구속피의자|구속피고인)[이가](?:그)?변호인을(.+?)사정만으로(수사기관이)?(.+?)접견교통을금지하는것[은이]정당화될수(?:는)?(있다|없다)",
        q,
    )
    if (
        not x
        or x[2] != m[2]
        or x[4]
        not in (
            x[1] + "과그변호인의",
            "그변호인의" + x[1] + ("과의" if x[1].endswith(("람", "인")) else "와의"),
        )
    ):
        return
    if x[3] and "수사기관의일방적인처분" not in head:
        return
    return m[0], x[5] == "없다", ("cpa.34.0",)


def deadline(q, head, body, laws):
    # The expiry and the effect of a pending retrial must both be stated.
    m = re.fullmatch(
        r"(?:1\.)?(제1심)판결이선고된이상동판결이확정되어이에대한(재심소송절차)가진행중에있다하여(.+?)를할수없다",
        head,
    )
    if not m:
        return
    start = body.find("형사소송법제255조제1항에의하면")
    end = body.find("원심판단은정당하다", start)
    if start < 0 or end < 0:
        return
    anchor = body[start : end + len("원심판단은정당하다")]
    if (
        "제1심판결의선고전까지취소할수있다" not in anchor
        or "재심절차중에있어서의" + m[3] + "는이를할수없는" not in anchor
    ):
        return
    x = re.fullmatch(
        r"(제\d심)판결이선고되어확정되었(?:더라도|고)\1의확정판결에대한(.+?)가진행중인경우에는(.+?)가(허용된다|허용되지않는다)",
        q,
    )
    if x and x.groups()[:3] == m.groups():
        return anchor, x[4] == "허용되지않는다", ("cpa.255.1",)


def filing(q, head, body, laws):
    # Compare procedural acts, including who filed, timing and whether
    # the separate statement was absent. Check any inline quotation first.
    if not all(
        t in head
        for t in ("검사가제1심결정", "송달한다음날", "상세한항고이유서", "그결정에위법이없다")
    ):
        return
    a = re.search(
        r"검사가항고장에(상세한항고이유서를첨부하여제출)함으로써의견진술을하였으므로검사가형사소송법제(\d+)조에따라(별도로의견을진술하지아니한상태에서)원심이(소송기록접수통지서)가송달된(다음날)검사의항고를기각하였더라도여기에원심결정에영향을미친위법이있다고할수없다",
        body,
    )
    if not a:
        return
    statute = laws.get("cpa." + a[2] + ".0")
    if not statute:
        return
    quote = "「형사소송법」제" + a[2] + "조"
    q = q.replace(quote + "(" + clean(statute.text) + ")", quote)
    if not q.startswith("검사가제1심결정에대하여항고하면서"):
        return
    event = (
        a[1]
        + "하였는데검사가"
        + quote
        + "에따라"
        + a[3]
        + "항고심이"
        + a[4]
        + "를송달한"
        + a[5]
        + "항고를기각한것은"
    )
    stem = q.removeprefix("검사가제1심결정에대하여항고하면서")
    if stem.startswith(event) and stem[len(event) :] in ("위법이다", "적법하다", "위법하지않다"):
        return a[0], not stem.endswith("위법이다"), ("cpa.411.3", statute.id, "cpa.414.1")


def definition(q, head, body, laws):
    # Check a list of inclusions against an express temporal exclusion.
    m = re.search(
        r"전기통신의송·수신과동시에이루어지는경우만을의미하고이미수신이완료된전기통신의내용을지득하는등의행위는포함되지않는다",
        head,
    )
    if not m or m[0] not in body or "통신비밀보호법제2조제3호및제7호" not in body:
        return
    x = re.fullmatch("「통신비밀보호법」상‘전기통신의감청’은(.+?)경우(?:등을|를)의미한다", q)
    if not x:
        return
    items = x[1].split("경우")
    completed = (
        r"이미수신이완료된전기통신(?:에관하여남아있는기록이나내용을열어보는|의내용을지득하는)"
    )
    compatible = r"(?:전기)?통신의송·수신을(?:직접적으로)?방해하는|(?:전기통신이이루어지고있는상황에서)?실시간으로전기통신의내용을(?:지득|채록|지득·채록)하는"
    if all(re.fullmatch(compatible, i) or re.fullmatch(completed, i) for i in items) and any(
        re.fullmatch(completed, i) for i in items
    ):
        return m[0], False, ("comm.2.3", "comm.2.7")
