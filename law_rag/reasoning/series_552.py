"""547–552. Resolve utterance, speaker, listener, robbery purpose, copy objection and hearsay scope."""

import re
from dataclasses import replace
from .series import Law, Court, surface
from .integrated274_core import Query
from .series_546 import context

PROBES = RULES = ()
USE = Court(
    "p165293",
    "2012도2937",
    "9a96ca10dd70e07173aed32a87a6e0d86b1921bfb28ba5de7ea1c612769bf071",
    "본래증거",
    ("원진술의내용인사실", "원진술의존재자체", "본래증거이지전문증거가아니다"),
)
HEARSAY = Law("cpa.310-2.0", ("공판기일외에서의타인의진술", "증거로할수없다"))
RECORD = Law("cpa.313.1", ("성립의진정함", "특히신빙할수있는상태"))


# Do not decide the chain of custody, the authenticity of the copy, or
# admissibility in general. Only evaluate necessity of the hearsay conditions.
def spoken(q):
    # A threat in the narrative is not itself a statement of the
    # prosecutor's purpose. Without that explicit link we cannot decide
    # which hearsay foundation is at issue.
    purpose = "협박의말을했다는사실자체를증명하기위하여"
    raw = surface(q.context)
    if raw.count(purpose) != 1 or not re.search("강도죄로기소하고,?" + purpose, raw):
        return
    raw = raw.replace(purpose, "")
    m = re.match(
        r"(?:[0-9]{4}\.[0-9]{1,2}\.[0-9]{1,2}\.[0-9]{1,2}:[0-9]{2}경)?(?P<listener>[甲乙])은(?:자신의집에서)?(?P<speaker>[甲乙])에게금품을강취당하면서(?P=speaker)이“(?:돈|현금)을안주면죽이겠다\.?”라고말하는것을(?:자신의)?휴대폰으로녹음하였다\.",
        raw,
    )
    if not m:
        return
    a, b = m["speaker"], m["listener"]
    if a == b:
        return
    extra, sep, proffer = raw[m.end() :].partition("검사는")
    if not sep or re.search(
        "녹음|파일|취소|조작|편집|전문|요증사실|허위|위조|기소", extra
    ):
        return
    if not re.fullmatch(
        a
        + "을강도죄로기소하고,?"
        + b
        + "의휴대폰에저장된"
        + a
        + r"의협박이담긴녹음파일의사본을증거로제출하였다\.(?:또한,?A는수사기관의참고인조사에서"
        + b
        + r"과의통화도중들은것에대하여진술하였다\.)?(?:한편,?)?"
        + a
        + "은녹음파일의사본(?:과A의진술)?을증거로하는것에동의하지않았다",
        proffer,
    ):
        return
    outcome = re.fullmatch(
        "녹음파일에있는"
        + a
        + "의진술을증거로함에있어서는공판준비또는공판기일에서"
        + b
        + "의진술에의하여녹음파일에있는진술내용이"
        + a
        + "이진술한대로녹음된것임이증명되고,?그진술이특히신빙할수있는상태하에서행하여진것임이(인정되어야한다|인정될필요는없다)",
        surface(q.text),
    )
    if outcome:
        return (
            "threat_as_conduct",
            outcome[1] == "인정되어야한다",
            (USE, HEARSAY, RECORD),
            "utterance_as_robbery_act",
        )


CASES = (spoken,)


def verify_cases(db):
    raw = "乙은 甲에게 금품을 강취당하면서 甲이 “현금을 안 주면 죽이겠다”라고 말하는 것을 휴대폰으로 녹음하였다. 검사는 甲을 강도죄로 기소하고 협박의 말을 했다는 사실 자체를 증명하기 위하여 乙의 휴대폰에 저장된 甲의 협박이 담긴 녹음파일의 사본을 증거로 제출하였다. 甲은 녹음파일의 사본을 증거로 하는 것에 동의하지 않았다."
    t = "녹음파일에 있는 甲의 진술을 증거로 함에 있어서는 공판준비 또는 공판기일에서 乙의 진술에 의하여 녹음파일에 있는 진술내용이 甲이 진술한 대로 녹음된 것임이 증명되고 그 진술이 특히 신빙할 수 있는 상태하에서 행하여진 것임이 인정되어야 한다."
    q = Query(t, db.day, raw)
    for candidate, expected in (
        (
            replace(
                q,
                context=raw.replace(
                    "협박의 말을 했다는 사실 자체를 증명하기 위하여 ", ""
                ),
            ),
            None,
        ),
        (q, False),
        (replace(q, text=t.replace("인정되어야 한다", "인정될 필요는 없다")), True),
        (replace(q, context=raw.replace("강도죄", "사기죄")), None),
        (replace(q, context=raw.replace("乙은", "甲은")), None),
        (replace(q, goal="진술의 진실성"), None),
        (replace(q, text=t.replace("乙의", "甲의")), None),
    ):
        p = context(candidate, db, 552)[1]
        if (p and p["truth"]) is not expected:
            raise ValueError("mismatched use")
    return 7
