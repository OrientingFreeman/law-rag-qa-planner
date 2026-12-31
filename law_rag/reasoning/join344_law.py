"""342. Reconstruct cross-paragraph premises from the dated Act and Rules."""

import re
from .scope338_links import paragraph
from .scope338_logic import conjunction
from .link334_statute import text
from .bridge328_index import current
from .exam_live import digest
from .syntax322_korean import ACTOR, particle

# The rule refers to a general remedy and expressly restricts a subset of decisions.
REMEDY = re.compile(
    r"법제(\d+)조제(\d+)항의규정에의한([가-힣]+)은([가-힣]+)이있거나([가-힣]+)하지아니함을이유로하여이를할수있다"
    r"[.]다만,법제(\d+)조의규정에의한결정에대한\3은\4이있음을이유로하여서만이를할수있다"
)
PARTIES = re.compile(
    rf"({ACTOR}(?:(?:,|또는){ACTOR})*)[은는]증거조사에관하여([가-힣]+)을할수있다"
)
RULING = re.compile(
    r"(법원)은제\d+조및제\d+조의\d+의(증거신청)에대하여결정을하여야하며직권으로증거조사를할수있다"
)


def remedy(q, index, hits):
    version = current(index.laws, "rules", q.day)
    if not version:
        return
    for key in hits:
        if not key.startswith("rules."):
            continue
        row = version.rows.get(key[6:])
        if not row or any(row.get(k) for k in ("transition", "items", "caution")):
            continue
        m = REMEDY.fullmatch(text(row["text"]))
        if not m:
            continue
        actor = f"cpa.{m[1]}.{m[2]}"
        decision = f"cpa.{m[6]}.0"
        if not {actor, decision} <= set(hits):
            continue
        a = paragraph(index.book, actor)
        d = paragraph(index.book, decision)
        if not a or not d:
            continue
        parties = PARTIES.fullmatch(a[0])
        obj = RULING.fullmatch(d[0])
        if not parties or not obj or parties[2] != m[3]:
            continue
        unit = dict(
            id=key, day=version.day, source=version.source, hash=digest(row["text"])
        )
        prefix = parties[1] + "은" + obj[2] + "에대한" + obj[1] + "의결정에대하여는"
        good = m[4] + "이있"
        other = m[5] + "하지아니한"
        suffix = "경우에" + m[3] + "을할수있다"
        forms = {
            good + "는": [("permitted_ground", True)],
            other: [("other_ground", False)],
            good
            + "거나"
            + other: [("permitted_ground", True), ("other_ground", False)],
        }
        for grounds, outcomes in forms.items():
            if text(q.text) == prefix + grounds + suffix:
                # Each offered alternative is asserted to suffice on its own.
                yield conjunction(
                    q,
                    "exclusive_grounds",
                    [("standing", True, [a[1]]), ("decision", True, [d[1]])]
                    + [(name, truth, [unit, a[1], d[1]]) for name, truth in outcomes],
                )


def complete(book, hits, article, size):
    names = [article + "." + str(i) for i in range(1, size + 1)]
    if not set(names) <= set(hits) or set(names) != {
        k for k in book.current["rows"] if k.startswith(article + ".")
    }:
        return
    rows = [paragraph(book, k) for k in names]
    if all(rows):
        return list(zip(*rows))


PETITION = re.compile(
    r"다음경우에는제\d+조제\d+항,제\d+조제\d+항제\d+호의규정은전항의심판에적용하지아니한다[.]1[.](사망자)또는(회복할수없는심신장애인)을위하여재심의청구가있는때2[.]유죄의선고를받은자가재심의판결전에사망하거나회복할수없는심신장애인으로된때"
)
APPOINT = re.compile(
    r"전2항의경우에(재심을청구한자)가(변호인)을선임하지아니한때에는(재판장)은직권으로\2을선임하여야한다"
)


def appointed(q, book, hits, article):
    group = complete(book, hits, article, 4)
    if not group:
        return
    (stage, items, hearing, duty), units = group
    allowed = PETITION.fullmatch(items)
    order = APPOINT.fullmatch(duty)
    if (
        not allowed
        or not order
        or not re.fullmatch(
            r"재심개시의결정이확정한사건에대하여는제\d+조의경우외에는법원은그심급에따라다시심판을하여야한다",
            stage,
        )
        or hearing
        != "전항의경우에는피고인이출정하지아니하여도심판을할수있다.단,변호인이출정하지아니하면개정하지못한다"
    ):
        return
    for subject in allowed.groups():
        prefix = (
            subject
            + particle(subject, "을", "를")
            + "위하여"
            + order[1]
            + "가재심심판절차에서"
            + order[2]
            + "을선임하지"
        )
        for negative in ("아니한", "않은"):
            clause = (
                prefix
                + negative
                + "때에는"
                + order[3]
                + "은직권으로"
                + order[2]
                + "을선임"
            )
            for ending, truth in (
                ("하여야한다", True),
                ("해야한다", True),
                ("할의무가없다", False),
            ):
                if text(q.text) == clause + ending:
                    return conjunction(
                        q,
                        "previous_paragraphs",
                        [
                            ("proceeding", True, units[:2]),
                            ("protected_hearing", True, units[1:3]),
                            ("appointment", truth, units[1:]),
                        ],
                    )


def statutory(q, index, hits):
    s = text(q.text)
    if "이의신청" in s:
        yield from remedy(q, index, hits)
    if "재심" in s and "선임" in s:
        for key in hits:
            if key.startswith("cpa.") and key.endswith(".4"):
                if p := appointed(q, index.book, hits, key.rsplit(".", 1)[0]):
                    yield p
    if "정지" in s and "산입" in s:
        for key in hits:
            if key.startswith("cpa.") and key.endswith(".4"):
                yield from duration(q, index.book, hits, key.rsplit(".", 1)[0])


EFFECT = re.compile(
    r"법원은전3항의규정에의한(공소사실또는적용법조의추가,철회또는변경)(이피고인의불이익을증가할염려가있다고인정한때에는직권또는피고인이나변호인의청구에의하여피고인으로하여금필요한방어의준비를하게하기위하여결정으로필요한기간공판절차를정지할수)있다"
)
EXCLUDE = re.compile(
    r"제\d+조,제(\d+)조제4항,제\d+조제1항및제2항의규정에의하여공판절차가정지된기간및공소제기전의체포ㆍ구인ㆍ구금기간은제1항및제2항의기간에산입하지아니한다"
)


def duration(q, book, hits, article):
    group = complete(book, hits, article, 4)
    if not group:
        return
    (request, change, notice, authority), origin = group
    action = EFFECT.fullmatch(authority)
    if not action or not re.fullmatch(
        r"검사는법원의허가를얻어공소장에기재한"
        + action[1]
        + r"을할수있다[.]이경우에법원은공소사실의동일성을해하지아니하는한도에서허가하여야한다",
        request,
    ):
        return
    if (
        change
        != "법원은심리의경과에비추어상당하다고인정할때에는공소사실또는적용법조의추가또는변경을요구하여야한다"
        or notice
        != "법원은"
        + action[1]
        + "이있을때에는그사유를신속히피고인또는변호인에게고지하여야한다"
    ):
        return
    for k in hits:
        if not k.startswith("cpa.") or not k.endswith(".3"):
            continue
        limit = complete(book, hits, k.rsplit(".", 1)[0], 3)
        if not limit:
            continue
        (period, renewal, restriction), units = limit
        link = EXCLUDE.fullmatch(restriction)
        if (
            not link
            or "cpa." + link[1] != article
            or not re.fullmatch(r"구속기간은\d+개월로한다", period)
        ):
            continue
        if not re.fullmatch(
            r"제1항에도불구하고특히구속을계속할필요가있는경우에는심급마다\d+개월단위로\d+차에한하여결정으로갱신할수있다[.]다만,상소심은피고인또는변호인이신청한증거의조사,상소이유를보충하는서면의제출등으로추가심리가필요한부득이한경우에는\d+차에한하여갱신할수있다",
            renewal,
        ):
            continue
        for trigger in ("공소장변경", action[1]):
            prefix = (
                "법원은"
                + trigger
                + action[2]
                + "있고,이정지된기간은피고인의구속기간에산입"
            )
            for ending, truth in (
                ("한다", False),
                ("하지않는다", True),
                ("하지아니한다", True),
            ):
                if text(q.text) == prefix + ending:
                    yield conjunction(
                        q,
                        "referenced_exclusion",
                        [
                            ("stay_permitted", True, origin),
                            ("time_counted_as_claimed", truth, [origin[-1], *units]),
                        ],
                    )
