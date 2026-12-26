"""Exam-only limitation reasoning. No inference of intent from a border crossing."""

from datetime import date
import re

from .exam_subsumption import DATE, PERSON
from .judgment import _clock, custody_years

# Every alternative binds its own subject, event and conclusion.
TERM = re.compile(
    r"(?:(?:형법제331조제2항)?특수절도죄의법정형은(\d{1,2})년이상(\d{1,2})년이하의징역이므로(?:그에대한)?)?"
    r"(?:이사건의|특수절도죄의)?공소시효(?:기간)?은(\d{1,2})년이다"
)
DEADLINE = re.compile(
    rf"(?P<condition>.*?)(?P<who>{PERSON}|이들)에대한공소제기는(?P<date>{DATE})(?:24:00|24시)까지"
    r"(?:할수있다|가능하다)"
)
TRANSFER = re.compile(
    rf"({PERSON})의국외도피로인한공소시효정지는({PERSON})에게도?효력을(미치므로|미치지않으므로|미친다|미치지않는다),?"
)
CUSTODY = re.compile(
    rf"({PERSON})[이가]([가-힣]{{2,8}})에서수감되어있던(\d{{1,2}})년이"
    r"형사처분을면할목적과양립할수없는(?:범인의주관적의사가명백히드러나는)?객관적사정에해당한다면,?"
)
DOMESTIC = re.compile(
    rf"(?:만약)?(?:위사례와달리)?({PERSON})[과와]({PERSON})[이가]국내에서"
    r"도피(?:생활을)?하다가\d{1,3}개월후함께체포되었다면,?"
)


def iso(s):
    return date(*map(int, re.findall(r"\d+", s))).isoformat()


def limitation(p, s, prior):
    if re.search(
        r"형집행|다시출국|재출국|추가로|적용하지|적용하지는|적용배제|적용할수없|징역이아니|징역은아니|체류기간불명|목적이없|목적이아니|실제로는|특례|특별법|포괄일죄|상습|미수|재정신청|기소되|공소(?:를|가)제기|공소제기되|무기징역|사형|경합범|가중처벌",
        p.text,
    ):
        p.hold("special_or_other_clock")
    maximum = p.fact(
        "장기", r"법정형(?:은|:|이)?(?:\d{1,2}년이상)?(\d{1,2})년이하의?징역", lambda m: int(m[1])
    )
    if not maximum:
        return
    if maximum > 50:
        p.hold("maximum_review")
    special = "특수절도" in p.text
    bases = ["장기"]
    if special:
        p.fact("죄명", "특수절도", "특수절도")
        p.fact("단기", r"법정형(?:은|:|이)?(\d{1,2})년이상", lambda m: int(m[1]))
        if maximum != 10 or p.facts.get("단기", {}).get("value") != 1:
            p.hold("conflicting_penalty")
        p.step("형법상장기", ["죄명", "장기", "단기"], "형법331", 10)
        bases = ["형법상장기"]
    else:
        p.fact("일반시효", r"일반공소시효(?:규정)?(?:를|을)적용(?:한다|하였다|한다는전제)")
        bases.append("일반시효")
    years = custody_years(maximum * 12)
    m = TERM.fullmatch(s)
    if m and (m[1] or "특수절도" in s):
        if not special:
            p.hold("offense_mismatch")
        if m[1]:
            p.step("법정형범위", bases, "형법331", [1, 10], claim=[int(m[1]), int(m[2])])
    p.step("시효기간", bases, "249 251", years, claim=int(m[3]) if m else None)
    if m:
        return
    try:
        timeline(p, s, years)
    except (ValueError, OverflowError):
        p.hold("calendar_review")


def timeline(p, s, years):
    parties = p.fact(
        "공범",
        rf"({PERSON})[과와]({PERSON})[은는이가]합동하여",
        lambda m: [m[1], m[2]],
        required=False,
    )
    if not parties:
        actor = p.fact("행위자", rf"({PERSON})[은는이가](?={DATE})", lambda m: m[1])
        if not actor:
            return
        parties = [actor]
    elif parties[0] == parties[1]:
        p.hold("same_person")
    anchor = (
        parties[0] + "[과와]" + parties[1] + "[은는이가]합동하여"
        if len(parties) == 2
        else parties[0] + "[은는이가]"
    )
    start = p.fact(
        "최종행위",
        rf"{anchor}({DATE})(?:\d{{1,2}}:\d{{2}}경?)?[^.。]{{0,36}}?(?:훔친후함께도주하였|범행을마쳤|범행을종료하였|절취하였)",
        lambda m: iso(m[1]),
    )
    if not start:
        return
    if re.search("훔치지|절취하지|종료하지|다른공범|계속범|범행을계속|재차|함께하지", p.text):
        p.hold("last_act_review")
    day = date.fromisoformat(start)
    if day.year < 2008 or day.year > p.year or len(re.findall(DATE, p.text)) != 1:
        p.hold("timeline_scope")
    people = "공범" if len(parties) == 2 else "행위자"
    p.step("기산일", ["최종행위", people], "252", start)
    end = DEADLINE.fullmatch(s)
    condition = end["condition"] if end else s
    target = end["who"] if end else None
    extra = None
    if domestic := DOMESTIC.fullmatch(condition):
        if set(domestic.groups()) != set(parties) or target not in parties + ["이들"]:
            p.hold("party_mismatch")
        extra = p.step("정지연수", [people], "253", 0, assumption="두 공범 모두 국내에만 체류")
    elif not condition and "정지사유가없" in p.text:
        p.fact("정지없음", r"정지사유가없(?:다|었다)")
        if re.search("국외|외국|출국|도피", p.text) or target not in parties:
            p.hold("conflicting_stay")
        extra = p.step("정지연수", [people, "정지없음"], "253", 0)
    else:
        event = p.fact(
            "국외도피",
            rf"({PERSON})[은는이가]형사처분을면(?:하기위해|하기위하여|하려고|하려는목적으로|할목적으로)(?:바로)?([가-힣]{{2,7}}?)(?:으로|로)(?:건너가서|출국하여)(\d{{1,2}})년(?:동안|간)도피(?:생활을)?하였",
            lambda m: [m[1], m[2], int(m[3])],
        )
        if not event:
            return
        if p.facts["국외도피"]["span"][0] < p.facts["최종행위"]["span"][0]:
            p.hold("out_of_order")
        who, country, duration = event
        if (
            who not in parties
            or country
            not in {
                "일본",
                "중국",
                "미국",
                "필리핀",
                "프랑스",
                "독일",
                "태국",
                "국외",
                "외국",
                "해외",
            }
            or not duration
        ):
            p.hold("foreign_scope")
        p.step("본인정지", ["국외도피", people], "253 253.3", duration)
        if transfer := TRANSFER.fullmatch(condition):
            if (
                len(parties) != 2
                or transfer[1] != who
                or transfer[2] not in parties
                or transfer[2] == who
                or target not in (None, transfer[2])
            ):
                p.hold("party_mismatch")
            if bool(end) != transfer[3].endswith("므로"):
                p.hold("incomplete_claim")
            p.step(
                "도피효력확장",
                ["본인정지", people],
                "253 253.2 253.3",
                False,
                claim=transfer[3] in {"미친다", "미치므로"},
            )
            extra = p.step(
                "정지연수",
                ["도피효력확장"],
                "253",
                0,
                assumption="다른 공범에게 별도 정지 사유 없음",
            )
        elif custody := CUSTODY.fullmatch(condition):
            prison = p.fact(
                "국외복역",
                rf"{who}[은는이가]현지에서[^.]{{0,20}}?체포되어징역(\d{{1,2}})년의형을선고받고복역한후출소하여(?:대한민국으로)?귀국하였",
                lambda m: int(m[1]),
            )
            if prison and p.facts["국외복역"]["span"][0] < p.facts["국외도피"]["span"][0]:
                p.hold("out_of_order")
            if (
                not prison
                or custody[1] != who
                or custody[2] != country
                or int(custody[3]) != prison
                or target != who
            ):
                p.hold("custody_mismatch")
            p.step(
                "복역중회피목적",
                ["국외복역", "국외도피"],
                "253 2008도4101",
                False,
                assumption="선지에서 회피 목적과 양립할 수 없는 객관적 사정 명시",
            )
            extra = p.step("정지연수", ["본인정지", "복역중회피목적"], "253", duration)
        elif not condition and target == who and not re.search("복역|수감|체포", p.text):
            p.fact("귀국", "귀국하였")
            extra = p.step("정지연수", ["본인정지", "귀국"], "253", duration)
    if end and extra is not None and not p.holds:
        # Whole calendar years supplied by the exam. Never convert a stay
        # into a fixed number of 365-day blocks.
        last = _clock(day, years + extra, day, [])["nominal_last_day"]
        p.step(
            "마지막날",
            ["기산일", "시효기간", "정지연수"],
            "66 249 252 253",
            last,
            claim=iso(end["date"]),
            assumption="제시된 연 단위 기간 외 추가 정지 없음, 말일 24시 기준",
        )
