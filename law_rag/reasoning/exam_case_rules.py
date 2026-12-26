"""Criminal procedure evidence routes. A failed route is not universal exclusion."""

import re

from .exam_knowledge import compare
from .exam_subsumption import PERSON, Proof, context_kind
from .exam_case_time import limitation

# The document class as well as the provision invoked must be correct.
DOCUMENTS = {
    "외부작성": ("313", 1),
    "진술조서": ("312", 4),
    "진술서": ("312", 5),
    "검증조서": ("312", 6),
}
DOCUMENT = (
    r"(?:(?:수사기관이작성한)?피고인(?:이)?아닌자의진술을기재한(?:서류|조서)|"
    r"(?:수사과정에서작성된)?(?:피고인(?:이)?아닌자의)?진술서|"
    r"(?:수사기관이검증을실시하고그결과를기재한)?검증조서|진술조서)"
)
VIDEO = re.compile(
    r"(?:위|이사건|해당)?(?:영상녹화물|영상녹화CD|녹화영상)(?:은|는)"
    r"(?:(?P<outside>수사과정외에서작성한것이라고볼수없으므로)|"
    rf"(?P<document>{DOCUMENT})에해당(?P<link>하지않으므로|하므로))?,?"
    r"(?:형사소송법)?제(?P<article>31[23])조제(?P<para>[1456])항"
    r"(?:에따라|에의한|에의하여|의요건을충족하면|의요건을갖추면)"
    r"증거능력이(?P<end>인정된다|인정될수있다|인정되지않는다|인정될수없다)"
)


def recording(p, s, prior):
    if p.year < 2025:
        p.hold("precedent_date")
    if re.search(
        "녹취록|별도(?:의)?조서|하지않|하지아니|거절|아니었|아니라|위조|편집|수사와무관|수사과정외|사적으로|별개|독립적으로|조서로|진술서로|제출되지|대신",
        p.text,
    ):
        p.hold("recording_scope")
    p.fact(
        "수사의뢰",
        r"검사[가의는][^.!?]{0,125}?(?:대검찰청|대검)[^.!?]{0,18}?진술분석관에게(?:진술)?분석을의뢰(?:하였다|하였고|했다|했고|하자|하고|하여)",
    )
    p.fact(
        "피해자면담", r"진술분석관[이가은는](?:아동인)?피해자(?:를|와)면담(?:하고|하여|한|했|하였)"
    )
    p.fact(
        "영상기록",
        r"면담(?:하고|하여|한뒤|한후)(?:그내용을|면담내용을)?(?:영상)?녹화(?:한|하였|했다|하였다|하고)",
    )
    p.fact("증거제출", r"(?:영상녹화(?:물|CD)|녹화영상)[^.]{0,45}?증거로제출(?:되었|됐|하였|했)")
    events = ["수사의뢰", "피해자면담", "영상기록", "증거제출"]
    starts = [p.facts[k]["span"][0] for k in events if k in p.facts]
    if starts != sorted(starts):
        p.hold("out_of_order")
    p.step("수사과정", ["수사의뢰", "피해자면담", "영상기록"], "2023도15133", True)
    p.step("면담영상", ["수사과정", "증거제출"], "2023도15133", True)
    m = VIDEO.fullmatch(s)
    if not m:
        return
    route = (m["article"], int(m["para"]))
    if route not in DOCUMENTS.values():
        return
    if m["outside"]:
        doc = "외부작성"
    elif d := m["document"]:
        doc = next((k for k in ("진술서", "검증조서") if d.endswith(k)), "진술조서")
    else:
        doc = None
    if doc and DOCUMENTS[doc] != route:
        p.hold("mismatched_provision")
        return
    ref = f"{route[0]} {route[0]}.{route[1]} 2023도15133"
    p.step("해당유형", ["면담영상"], ref, False, claim=(m["link"] == "하므로") if doc else None)
    p.step(
        "해당조항으로인정", ["해당유형"], ref, False, claim=m["end"] in {"인정된다", "인정될수있다"}
    )


ITEM = r"(?:휴대전화기?|스마트폰|노트북|지갑|가방|카메라)"
WARRANT = re.compile(
    rf"(?:검사가증거로제출한|위|해당)?({ITEM})(?:은|는)"
    r"(?:위법수집증거로서증거능력이(인정되지않는다)|"
    r"사후(?:압수)?영장이(필요하다|필요하지않다))"
)
SUBSTITUTE = re.compile(
    rf"(?P<w>{PERSON})[이가]소재불명이라(?:하더라도|도)(?:공판기일에)?(?P<o>{PERSON})[이가]"
    r"(?:출석하여)?(?P=w)의진술서(?:작성사실)?에대한진정성립을인정하면"
    r"(?P=w)의진술서의증거능력이(인정된다|인정되지않는다)"
)
TRUST = re.compile(
    rf"(?P<w>{PERSON})[이가]소재불명이므로(?P=w)의진술서는"
    r"(?:특히신빙할수있는상태에서작성되었음|특신상태)이증명된경우에한해"
    r"증거능력이(인정된다|인정되지않는다)"
)
STANDARD = re.compile(
    r"위([①-⑤])의특신상태의증명은(?:단지)?(?:그러할)?개연성이있다는정도로(?:는)?(충분하다|충분하지않다|부족하다)"
)


def submission(p, s, prior):
    continued = re.fullmatch(
        r"현행범(?:인)?체포(?:과정|현장)에서적법하게압수한것이라도계속압수할필요성이있으면"
        r"(체포|압수)한때(?:로)?부터(\d{1,3})시간(?:이)?내에사후압수영장을(받아야|청구해야)한다",
        s,
    )
    if continued:
        p.fact(
            "체포시압수",
            r"(?:사법)?경찰관[은는이가][^.]{0,25}현행범(?:인)?으로체포하면서[^.]{0,60}압수하였",
        )
        p.step(
            "계속압수",
            ["체포시압수"],
            "216 217",
            True,
            assumption="적법한 현행범 체포와 계속 압수 필요",
        )
        p.step(
            "영장청구기한",
            ["계속압수"],
            "217",
            ["체포", 48, "청구해야"],
            claim=[continued[1], int(continued[2]), continued[3]],
        )
        return
    if m := WARRANT.fullmatch(s):
        if p.year < 2017:
            p.hold("precedent_date")
        officer = p.fact("수사관", rf"(?:사법경찰관|검사)({PERSON})", lambda x: x[1])
        if not officer:
            return
        if re.search(
            "강요|위협|강제|임의성이없|전자정보|무관한|적법하지|거부|별건|위법|철회|임의제출하지",
            p.text,
        ):
            p.hold("voluntariness_or_scope")
        owner = p.fact(
            "소지자제출",
            rf"{officer}[은는이가](?:인계받은)?({PERSON})(?:으)?로부터{m[1]}[을를]임의제출받아(?:영치|압수)하였",
            lambda x: x[1],
        )
        if owner == officer:
            p.hold("same_person")
        p.fact("영장미발부", r"사후에?(?:압수)?영장을발부받지(?:는)?않았다")
        if (
            "소지자제출" in p.facts
            and "영장미발부" in p.facts
            and p.facts["소지자제출"]["span"][0] >= p.facts["영장미발부"]["span"][0]
        ):
            p.hold("out_of_order")
        p.step(
            "사후영장필요",
            ["수사관", "소지자제출"],
            "218 2015도13726",
            False,
            claim=(m[3] == "필요하다") if m[3] else None,
        )
        if m[2]:
            p.step(
                "영장미발부로배제",
                ["사후영장필요", "영장미발부"],
                "218 308-2",
                False,
                claim=m[2] == "인정되지않는다",
            )
        return
    standard = STANDARD.fullmatch(s)
    if standard:
        s = prior.get("①②③④⑤".index(standard[1]) + 1, "")
    sub = SUBSTITUTE.fullmatch(s)
    target = TRUST.fullmatch(s)
    if not target and (not sub or standard):
        return
    w = (target or sub)["w"]
    off = p.fact("수사관", rf"(?:사법경찰관|검사)({PERSON})", lambda x: x[1])
    if not off:
        return
    if off == w or re.search(
        "증거동의|허위|위조|강요|출석이가능|소재가확인|출석하였다|출석이불가능하지|대필|다른사람|소재불명이아니",
        p.text,
    ):
        p.hold("writer_scope")
    p.fact(
        "목격자작성",
        rf"{w}[은는이가]{off}의요청으로[^.。]{{0,55}}?목격한사실을자필진술서로작성하여{off}에게제출하였",
        w,
    )
    p.fact("출석불능", rf"{w}의소재불명으로(?:법정)?출석이불가능", w)
    p.step("수사중참고인진술서", ["목격자작성", "수사관"], "312 312.4 312.5", True)
    p.step("예외요건", ["수사중참고인진술서", "출석불능"], "314", True)
    if sub:
        if sub["o"] != off:
            p.hold("wrong_officer")
        p.step("제3자인정만으로충분", ["예외요건"], "312 314", False, claim=sub[3] == "인정된다")
    elif standard:
        if p.year < 2015:
            p.hold("precedent_date")
        p.step(
            "개연성으로충분", ["예외요건"], "314 2012도725", False, claim=standard[2] == "충분하다"
        )
    else:
        p.step("특신상태증명필요", ["예외요건"], "314", True, claim=target[2] == "인정된다")


def confession(p, s, prior):
    proc = p.fact(
        "절차", r"일반공판|즉결심판|간이공판|약식절차", lambda m: m[0].removesuffix("절차")
    )
    actor = p.fact("자백자", rf"피고인({PERSON})[은는이가]", lambda m: m[1])
    if not proc or not actor:
        return
    if len(re.findall(rf"(?:피고인)?{PERSON}[은는이가]", p.text)) != 1:
        p.hold("multiple_actors")
    if re.search(
        "공범|공동피고인|번복|항소|전환|다른피고인|강요하지|고문하지|아니라|아니었|보강증거가있|추가증거|진술을취소|철회|거짓|자백하지",
        p.text,
    ):
        p.hold("confession_scope")
    p.fact(
        "본인자백",
        rf"피고인{actor}[은는이가](?:범행을|공소사실을)?(?:임의로|강요로|고문으로)?자백(?:하였|했다|하자|하고)",
    )
    m = re.fullmatch(
        rf"(?:피고인)?{actor}의자백(?:에|에는|은|는)(?:자백)?(보강|배제)법칙이(적용된다|적용되지않는다)",
        s,
    )
    if m:
        key = proc + ".자백" + m[1]
        row = compare(key, "적용", p.year)
        p.step(
            "절차별적용",
            ["절차", "자백자", "본인자백"],
            " ".join(row["references"]),
            row["expected"] == "적용",
            claim=m[2] == "적용된다",
        )
        return
    m = re.fullmatch(rf"(?:피고인)?{actor}의자백만으로(?:도)?유죄를인정할수(있다|없다)", s)
    if not m:
        return
    if re.search(rf"피고인{actor}[은는이가](?:범행을|공소사실을)?(?:고문|강요)으로자백", p.text):
        p.fact("비임의", r"(?:강요|고문)으로자백")
        p.step("자백배제", ["본인자백", "비임의"], "309", True)
        p.step("단독유죄인정", ["자백배제"], "309", False, claim=m[1] == "있다")
    else:
        p.fact("유일증거", r"자백(?:이|은|만이)(?:피고인에게)?(?:불리한)?유일한증거(?:이다|였다)(?:[.。]|$)")
        row = compare(proc + ".자백보강", "적용", p.year)
        required = row["expected"] == "적용"
        p.step("보강필요", ["절차", "본인자백"], " ".join(row["references"]), required)
        # An exception merely removes this bar. It cannot establish guilt.
        p.step(
            "단독유죄인정",
            ["보강필요", "유일증거"],
            "310",
            False if required else None,
            claim=m[1] == "있다",
        )


def prove(passage, body, year, prior):
    p = Proof(passage, year)
    topic = context_kind(passage)
    routes = {
        "recording": recording,
        "limitation": limitation,
        "submission": submission,
        "confession": confession,
    }
    if len(p.text) > 3000 or len(body) > 1500:
        p.hold("length_review")
    elif topic not in routes:
        p.hold("unsupported_context")
    elif type(year) is int and 2013 <= year <= 2026:
        routes[topic](p, body, prior)
    return p.finish(topic)
