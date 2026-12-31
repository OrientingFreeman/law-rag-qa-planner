"""277. Extract reviewed legal predicates from dated majority passages and statutes."""

from dataclasses import dataclass
import re

from .exam_live import digest
from .ratio_sections import readings


# Source review pins are independent of the query. Markers are deliberately
# local to a majority paragraph. A changed opinion requires fresh review.
@dataclass(frozen=True)
class Passage:
    key: str
    pin: str
    issue: str
    markers: tuple
    holding: str
    divided: bool = False


CASES = {
    "defense": Passage(
        "p187515",
        "65ccc2a7071a8449c88165331cb683238b97b3f01c3270f87869548a801b7fb8",
        "의사능력",
        (
            "소송당사자가유효하게소송행위를할수있는능력",
            "피고인또는피의자",
            "방어행위를할수있는의사능력",
        ),
        "defense_capacity",
    ),
    "actual_party": Passage(
        "p118008",
        "6055e9ca53fc07f46ec2fcadd1750309122d3f032d487f62f946d45f5039ee76",
        "심신상실",
        ("피고인이이사건범행당시심신상실상태", "원심의이와같은판단을충분히수긍"),
        "defendant_found_incapable",
    ),
    "acquittal": Passage(
        "p116594",
        "93c39869d22bbbb8e882bf6013edb9d6ffda9a06ec96e25cc407e4395da83423",
        "심신장애",
        ("그당시심신상실의상태", "무죄를선고해야"),
        "merits",
    ),
    "party_example": Passage(
        "p118008",
        "6055e9ca53fc07f46ec2fcadd1750309122d3f032d487f62f946d45f5039ee76",
        "심신상실",
        ("피고사건에관하여항소심에서", "심신상실을이유로한무죄판결이선고되어확정"),
        "defendant_on_merits",
    ),
    "representation": Passage(
        "p134309",
        "b0b5f8205642d53f4a6a7015cef907e8394ff75e06e91313e416f914c32afd68",
        "수임제한",
        (
            "수임제한규정을위반한위법",
            "피고인들스스로위변호사를변호인으로선임",
            "다른특별한사정이없는한",
            "소송절차가무효로된다고볼수는없다",
        ),
        "no_automatic_nullity",
    ),
    "personal": Passage(
        "p148313",
        "e01e852397c8494873d4f0a7745e1c4b42646fbe2fa355bf3400862d3b499bd5",
        "반의사불벌죄",
        ("의사능력이있으면소송능력이있다는위원칙", "피해자등제3자가소송행위"),
        "personal_capacity",
        True,
    ),
    "withdrawal": Passage(
        "p148313",
        "e01e852397c8494873d4f0a7745e1c4b42646fbe2fa355bf3400862d3b499bd5",
        "법정대리인",
        (
            "처벌을희망하지않는다는의사표시또는처벌을희망하는의사표시의철회는",
            "의사능력이있는피해자가단독으로",
            "법정대리인의동의",
            "볼것은아니다",
        ),
        "independent_withdrawal",
        True,
    ),
    "advice": Passage(
        "p163896",
        "5cdfc70d62b02d0a6829125a807d0283ddfbbbbd4ed968727dbfd6c0ebbd1ccb",
        "법률의견서",
        (
            "법률의견서는압수된디지털저장매체로부터출력한문건",
            "피고인아닌자가작성한진술서나그진술을기재한서류",
            "해당한다고",
        ),
        "individual_statement",
        True,
    ),
    "routine": Passage(
        "p178872",
        "7756ee3445a83adc067c33c080044629152902ea9bf3bd039b96772a038f4411",
        "업무상통상문서",
        (
            "정규적·규칙적으로",
            "일상적인업무관행",
            "취득된즉시",
            "기계적으로",
            "주관적개입의여지가거의없",
            "종합적으로고려해야한다",
        ),
        "routine_factors",
    ),
    "waiver": Passage(
        "p164176",
        "2067c704b2bb6f89ef62f911b263f092630539e3a232fe95d6a363e420de9e2c",
        "하자가치유",
        (
            "피고인이항소심에서국민참여재판을원하지않는다고",
            "절차적위법을문제삼지아니할의사를명백히표시",
            "하자가치유되어",
        ),
        "express_waiver",
    ),
    "notice": Passage(
        "p164176",
        "2067c704b2bb6f89ef62f911b263f092630539e3a232fe95d6a363e420de9e2c",
        "국민참여재판",
        ("충분한안내가이루어지고", "숙고할수있는상당한시간이사전에부여"),
        "prior_notice",
    ),
}
STATUTES = {
    "306.1": "사물의변별.{0,36}능력이없는.{0,65}공판절차를정지",
    "306.4": "무죄.{0,35}명백한경우.{0,50}출정없이재판",
    "328.1": "결정으로공소를기각.{0,40}피고인이사망",
    "315.0": "2[.]상업장부.{0,30}업무상필요로작성한통상문서",
}
SOURCES = {
    "standing": ("acquittal", "party_example", "actual_party"),
    "dismissal": ("defense", "306.1", "306.4", "328.1"),
    "retainer": ("representation",),
    "choice": ("personal", "withdrawal"),
    "jury": ("waiver", "notice"),
    "record": ("routine", "advice", "315.0"),
}


def witness(spec, doc, day):
    if doc["day"] > day or digest(doc) != spec.pin or spec.issue not in readings(doc["issue"]):
        return
    parts = doc["body"].split("【이 유】")
    if len(parts) != 2:
        return
    majority, sep, _ = parts[1].partition("이 판결에는")
    if bool(sep) != spec.divided or re.search("반대의견|별개의견|보충의견", majority):
        return
    # Never join phrases across separate paragraphs or sentence boundaries.
    matches = []
    for i, line in enumerate(majority.splitlines()):
        text = readings(line)
        pattern = r"[^.]{0,110}?".join(map(re.escape, spec.markers))
        for m in re.finditer(pattern, text):
            matches.append(
                dict(
                    id=spec.key,
                    document=spec.pin,
                    day=doc["day"],
                    ref=doc["ref"],
                    paragraph=i,
                    span=m.span(),
                    hash=digest(m[0]),
                    predicate=spec.holding,
                )
            )
    return matches[0] if len(matches) == 1 else None


def extract(book, name, audit):
    keys = SOURCES[name]
    missing = [
        k
        for k in keys
        if (k in CASES and CASES[k].key not in book.tl.docs)
        or (k in STATUTES and "cpa." + k not in book.current["rows"])
    ]
    if not audit.test("materials", not missing, missing=missing):
        return
    result = {}
    for k in keys:
        if k in CASES:
            spec = CASES[k]
            d = book.tl.docs[spec.key]
            if not audit.test(
                "authority_review", d["ref"] not in book.tl.held and d["day"] <= book.day, source=k
            ):
                return
            t = witness(spec, d, book.day)
        else:
            t = book.law(k, STATUTES[k])
        if not audit.test("passage", t, source=k):
            return
        result[k] = t
    return result
