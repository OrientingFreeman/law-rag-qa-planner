"""243. Resolve only a documented distinction, enactment or narrow transition."""

from hashlib import sha256
import re
from .compound_sources import Join
from .compound_tree import atom as A, both, negate
from .compound_relations import signed
from .exam_live import digest
from .meaning_scope import prior_collection
from .passage_links import BRIDGES
from .passage_query import query
from .passage_rules import extract
from .passage_sections import partition
from .ratio_sections import reasons, readings
from .passage_continuity import continuous

# Each print view is from the registered 2008-01-01 legislative archive.
EDITIONS = {
    "l67506": (
        "7427",
        "2005.3.31.",
        "타법개정",
        "d7ad9b5adf6bbdee68d422d04983de3635eda906ec9ecc0285b01e2da46f75ea",
    ),
    "l79087": (
        "8435",
        "2007.5.17.",
        "타법개정",
        "48a7e804ea974680f217b6b599d0ed16b2c7a16a1fe26844c7c774c4645193df",
    ),
    "l79245": (
        "8496",
        "2007.6.1.",
        "일부개정",
        "d8732442ec22b53457790e86222a3d4d32a38da6e16c64edc3ba1471bcc4abfc",
    ),
}
EXCLUSION = "적법한절차에따르지아니하고수집한증거는증거로할수없다"
EFFECTIVE = "2008-01-01"


def enactment(folder):
    records = {}
    for key, (number, date, mode, pin) in EDITIONS.items():
        raw = (folder / f"{key}-20080101.html").read_bytes()
        if sha256(raw).hexdigest() != pin:
            raise ValueError("unregistered legislative source")
        text = "".join(re.sub("<[^>]*>", "", raw.decode()).split())
        if f"[시행2008.1.1.][법률제{number}호,{date},{mode}]" not in text:
            raise ValueError("wrong edition")
        heading = "제308조의2(위법수집증거의배제)"
        if mode == "일부개정":
            if heading + EXCLUSION + ".[본조신설" + date + "]" not in text:
                raise ValueError("missing enactment")
        elif heading in text:
            raise ValueError("unexpected overlapping provision")
        records[key] = pin
    return records


def exclusion(history, judgment, day, archive):
    if archive != {k: v[-1] for k, v in EDITIONS.items()} or not EFFECTIVE <= judgment <= day:
        return
    tied = [v for v in history if v["day"] == EFFECTIVE]
    if sorted(v["id"] for v in tied) != sorted(EDITIONS):
        return
    for v in tied:
        row = v["rows"].get("cpa.308-2.0")
        if EDITIONS[v["id"]][2] == "타법개정":
            if row is not None:
                return
        elif not row or readings(row["text"]) != EXCLUSION:
            return
    # Only this newly inserted article is covered. Keep every later snapshot,
    # including any same-day collision or reversion.
    chain = [
        v for v in history if v["day"] > EFFECTIVE or v["id"] == "l79245" and v["day"] == EFFECTIVE
    ]
    unit = continuous(chain, "308-2.0", EFFECTIVE, day)
    if unit:
        return dict(unit, archive=digest(archive), enacted="8496", effective=EFFECTIVE)


def fingerprint(book, text, archive):
    s = readings(text)
    if "지문채취" not in s:
        return []
    j = Join(text, book.day, "earlier_collection")
    for k, h in book.titles.items():
        if "지문채취대상물" not in h:
            continue
        doc = book.tl.docs[k]
        body = reasons(doc)
        m = body and prior_collection(s, h, body, {})
        if not m:
            continue
        if (
            k in book.alerts
            or doc["ref"] in book.tl.held
            or "제308조의2" not in readings(doc["articles"])
        ):
            return []
        unit = exclusion(book.history, doc["day"], book.day, archive)
        if not unit:
            return []
        source = dict(
            id=k, day=doc["day"], document=digest(doc), hash=digest(m[0]), offset=body.index(m[0])
        )
        j.add("prior_collection", True, [source])
        j.add("derivative", False, [source])
        j.add("excluded", False, [unit, source])
    return j.conclude(both(negate(A("derivative")), negate(A("excluded"))), A("prior_collection"))


def distinction(book, k):
    """Separate a witness's own transaction from repetition of the confession."""
    original = book.tl.docs[k]
    links = []
    for edge in book.alerts.get(k, []):
        newer, _, field, _, kind, *_ = edge
        d = book.tl.docs[newer]
        if (
            kind != "distinguished"
            or field != "body"
            or newer in book.alerts
            or d["ref"] in book.tl.held
            or not original["day"] < d["day"] <= book.day
        ):
            return
        b = reasons(d)
        if not b or not re.search(
            "매도하였다는.{0,40}자백에대한보강증거로서충분", readings(d["issue"])
        ):
            return
        m = re.search(
            r"피고인으로부터돈.{1,16}받고.{1,36}건네주었다는.{0,110}피고인의자백에대한보강증거가되기에충분.{0,125}"
            + re.escape(original["ref"])
            + "판결은사안을달리하는것으로서이사건에서원용하기에는적절하지아니하다",
            b,
        )
        if not m:
            return
        links.append(
            dict(
                id=newer,
                ref=d["ref"],
                day=d["day"],
                document=digest(d),
                hash=digest(m[0]),
                edge=digest(edge),
                span=m.span(),
            )
        )
    return links or None


def repetition(book, text):
    (bridge,) = [x for x in BRIDGES if x.name == "repeated_confession"]
    match = bridge.assertion(readings(text))
    if not match:
        return []
    sign, bindings = match
    j = Join(text, book.day, "distinct_personal_knowledge")
    for k, h in book.titles.items():
        if not re.search(bridge.title, h):
            continue
        d = book.tl.docs[k]
        for r in extract(d, partition(d), query(text)):
            if not bridge.accepts(d, r, bindings):
                continue
            if d["ref"] in book.tl.held:
                return []
            links = distinction(book, k)
            unit = book.law("310.0", "피고인의자백", since=d["day"])
            if not links or not unit:
                return []
            src = dict(
                id=k,
                day=d["day"],
                ref=d["ref"],
                document=digest(d),
                hash=digest(r.trace(d)),
                spans=r.trace(d),
            )
            j.add("reported_admission", True, [src])
            j.add("independent_transaction", False, [src, *links])
            j.add("corroborates", bridge.effect, [src, unit, *links])
    return j.conclude(
        signed("corroborates", sign),
        both(A("reported_admission"), negate(A("independent_transaction"))),
    )


SWITCH = "2017-12-19"
FORMER = "피고인이정식재판을청구한사건에대하여는약식명령의형보다중한형을선고하지못한다"
KIND = FORMER.replace("중한형", "중한종류의형")
DUTY = "피고인이정식재판을청구한사건에대하여약식명령의형보다중한형을선고하는경우에는판결서에양형의이유를적어야한다"


def penalty_history(book, judgment):
    if not judgment < SWITCH <= book.day:
        return
    old = continuous(book.history, "457-2.0", judgment, "2017-12-18")
    new = book.law("457-2.1", "^" + KIND + "$", since=SWITCH)
    duty = book.law("457-2.2", "^" + DUTY + "$", since=SWITCH)
    if not all((old, new, duty)):
        return
    if not any(v["day"] == SWITCH for v in book.history):
        return
    for v in book.history:
        if v["day"] < judgment:
            continue
        rows = v["rows"]
        if v["day"] < SWITCH:
            if (
                readings(rows.get("cpa.457-2.0", {}).get("text", "")) != FORMER
                or "cpa.457-2.1" in rows
            ):
                return
        elif "cpa.457-2.0" in rows:
            return
    return old, new, duty


def same_kind(book, text):
    s = readings(text)
    m = re.fullmatch(
        "피고인만이약식명령에대하여정식재판을청구한사건과공소가제기된다른사건을병합하여심리한결과「?형법」?제37조전단의경합범관계에있어하나의벌금형으로처단하는경우약식명령에서정한벌금형보다중한벌금형을선고하더라도불이익변경금지(?:의)?원칙에(반한다|반하지않는다)",
        s,
    )
    if not m:
        return []
    j = Join(text, book.day, "joined_fine_transition")
    cases = list(
        book.authorities(
            "병합된경우.{0,65}벌금형.{0,40}불이익변경금지.{0,24}소극",
            "피고인이약식명령에대하여정식재판을청구한사건과공소가제기된다른사건을병합하여심리한결과형법제37조전단의경합범관계에있어하나의벌금형으로처단하는경우에는약식명령에서정한벌금형보다중한벌금형을선고하더라도형사소송법제457조의2에정하여진불이익변경금지의원칙에어긋나는것이아니다",
        )
    )
    if not cases or any(not c or c["id"] in book.alerts for c in cases):
        return []
    for case in reaffirmed(book, cases):
        chain = penalty_history(book, case["day"])
        if not chain:
            return []
        old, new, duty = chain
        # No conclusion on justification, or on a change of sentence type.
        j.add("joined_fine", True, [case])
        j.add("former_violation", False, [case, old])
        j.add("type_changed", False, [case, new])
        j.add("reasons_required", True, [new, duty])
    return j.conclude(
        signed("former_violation", m[1] == "반한다"),
        both(A("joined_fine"), negate(A("type_changed")), A("reasons_required")),
    )


def reaffirmed(book, cases):
    # Begin continuity at the later, separately reasoned adoption of the
    # identical holding. A bare cross-reference or an earlier gap is insufficient.
    latest = max(cases, key=lambda c: c["day"])
    reason = reasons(book.tl.docs[latest["id"]])
    adopted = []
    for c in cases:
        if c == latest:
            continue
        a, b = c["reasons"]
        x, y = latest["reasons"]
        if c["day"] >= latest["day"] or reasons(book.tl.docs[c["id"]])[a:b] != reason[x:y]:
            return []
        if not re.match(
            r"[(]대법원[0-9.]+선고" + re.escape(c["ref"]) + r"판결등?참조[)]", reason[y:]
        ):
            return []
        adopted.append(c)
    return [dict(latest, reaffirmed=adopted)]
