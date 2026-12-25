"""Narrow proposition tests for offline exam experiments, never a legal decision."""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Rule:
    name: str
    refs: str
    reason: str
    pattern: str
    expected: bool

    # A terminal negative, if captured, reverses the proposition.
    def apply(self, body):
        match = re.search(self.pattern + r"[.。]?$", body)
        if match:
            return dict(
                rule=self.name,
                references=self.refs.split(),
                reason=self.reason,
                truth=self.expected != bool(match.groupdict().get("neg")),
            )


APPLIES = r"(?:적용|준용)(?:된다|(?P<neg>되지(?:않는|아니한))다)"
POSSIBLE = r"(?:할|될|쓸|삼을|인정할)수(?:있|(?P<neg>없))다"
RECOGNIZED = r"인정(?:된다|(?P<neg>되지(?:않는|아니한))다)"
GROUND = r"제척사유(?:에해당|가)(?:한다|된다|(?P<neg>하지않는|되지않는|하지아니한|되지아니한)다)"
RULES = (
    Rule(
        "venue_current",
        "4 2011도12927",
        "기소 당시 적법한 강제에 의한 현재지도 고려한다.",
        r"공소제기당시.{0,35}적법한강제에의한현재지도토지관할이" + RECOGNIZED,
        True,
    ),
    Rule(
        "venue_motion",
        "320",
        "토지관할 위반은 피고인의 신청과 진술 전 시점이 필요하다.",
        r"피고인의신청이없으면토지관할에관하여관할위반의선고를할수없고,?피고인은피고사건에대한진술후에는토지관할위반의신청을"
        + POSSIBLE,
        False,
    ),
    Rule(
        "preservation",
        "17 71도974",
        "기소 전 증거보전 증인신문 자체는 전심재판이 아니다.",
        r"공소제기전.{0,15}증거보전.{0,12}증인신문을한법관.{0,60}" + GROUND,
        False,
    ),
    Rule(
        "summary_appeal",
        "17 2011도17",
        "약식명령을 한 판사의 정식재판 항소심 관여를 구별한다.",
        r"약식명령을(?:발부)?한법관.{0,15}정식재판.{0,6}항소심판결에관여한경우.{0,55}" + GROUND,
        True,
    ),
    Rule(
        "investigative_warrant",
        "17",
        "수사 중 영장 발부만으로 전심에 관여한 것은 아니다.",
        r"법관이수사단계.{0,30}구속영장을발부한경우.{0,30}전심재판.{0,28}관여한경우에해당(?:한다|(?P<neg>하지않는)다)",
        False,
    ),
    Rule(
        "counsel_request",
        "33",
        "권리보호 필요에 따른 선정은 명시적 의사에 반하지 않는 범위에서 직권으로 한다.",
        r"피고인의나이.{0,18}교육정도.{0,32}권리보호.{0,20}피고인의청구에의해변호인을선정하여야한다",
        False,
    ),
    Rule(
        "warrant_rejection",
        "201-2",
        "영장 청구가 기각되면 심문을 위한 선정의 효력은 소멸한다.",
        r"구속전피의자심문.{0,58}영장.{0,6}기각되더라도변호인선정의효력은제1심까지지속된다",
        False,
    ),
    Rule(
        "search_clock",
        "217",
        "계속 압수의 영장 청구 시한은 체포 시점에서 계산한다.",
        r"긴급체포.{0,75}계속압수.{0,24}(?:압수후|압수.수색이종료한때로부터)48시간이내에.{0,6}영장을청구하여야한다",
        False,
    ),
    Rule(
        "custody_minutes",
        "315 2003도5693",
        "구속적부심문조서는 제315조 제3호에 따라 동의 필요 여부를 판단한다.",
        r"구속적부심문조서.{0,42}(?:부동의한경우|동의여부와상관없이당연히)증거능력이" + RECOGNIZED,
        True,
    ),
    Rule(
        "arrest_release",
        "214-2",
        "보증금 조건부 석방의 대상은 구속된 피의자이다.",
        r"^체포된피의자에대하여는보증금납입을조건으로한석방이허용(?:된다|(?P<neg>되지않는)다)",
        False,
    ),
    Rule(
        "complaint",
        "233 93도1689",
        "친고죄의 주관적 불가분은 반의사불벌죄에 준용되지 않는다.",
        r"(?=.*반의사불벌죄)(?=.*공범)(?=.*불가분).{0,100}" + APPLIES,
        False,
    ),
    Rule(
        "opposing",
        "253 2012도4842",
        "뇌물 공여와 수수의 대향관계를 시효정지의 공범에서 제외한다.",
        r"공소시효.{0,35}뇌물공여죄.{0,12}뇌물수수죄.{0,14}대향범관계는포함(?:된다|(?P<neg>되지않는)다)",
        False,
    ),
    Rule(
        "petition",
        "262-4",
        "재정결정 확정까지 시효 진행을 정지한다.",
        r"재정신청이있으면재정결정이확정될때까지공소시효의진행이정지된다",
        True,
    ),
    Rule(
        "jury_ruling",
        "403 2009모1032",
        "국민참여재판 진행 결정과 배제결정의 불복을 구분한다.",
        r"국민참여재판으로진행하기로하는.{0,9}결정.{0,68}항고" + POSSIBLE,
        False,
    ),
    Rule(
        "jury_change",
        "jury-6",
        "일부 철회로 대상에서 벗어나도 계속 진행이 원칙이다.",
        r"공소사실의일부철회.{0,24}대상사건에해당하지아니하게된경우.{0,12}국민참여재판으로진행"
        + POSSIBLE,
        True,
    ),
    Rule(
        "jury_simple",
        "jury-43",
        "참여재판에서 간이공판절차 규정을 배제한다.",
        r"국민참여재판.{0,40}간이공판절차.{0,22}결정" + POSSIBLE,
        False,
    ),
    Rule(
        "confession_echo",
        "310",
        "본인의 자백을 전해 들은 진술에는 독립성이 부족하다.",
        r"피고인의자백을내용으로하는피고인아닌자의진술.{0,25}보강증거가" + POSSIBLE,
        False,
    ),
    Rule(
        "pardon",
        "326 438 2011도1932",
        "특별사면 이후 재심에서 실체 심판과 면소를 구분한다.",
        r"재심대상판결확정후.{0,24}특별사면.{0,48}면소판결을하여야한다",
        False,
    ),
    Rule(
        "partial_appeal",
        "342",
        "일부 상소의 효력은 불가분인 부분에도 미친다.",
        r"일부에대한상소는그일부와불가분의관계에있는부분에대하여도효력이미친다",
        True,
    ),
    Rule(
        "call",
        "communications-3 communications-4 2002도123",
        "통화 당사자 녹음과 제3자가 일방의 동의만 받아 한 감청을 구별한다.",
        r"제3자가전화통화당사자일방의동의를받고.{0,12}녹음.{0,25}상대방의동의가없.{0,20}증거능력은"
        + RECOGNIZED,
        False,
    ),
)


def arguments(text):
    body = re.sub(r"\s+", "", text)
    hits = [h for rule in RULES if (h := rule.apply(body))]
    # Parse the duration only in a single assertion about the initial search.
    match = re.fullmatch(
        r".{0,18}긴급체포.{0,55}긴급히압수할필요가있는경우에는체포한때(?:로)?부터(\d+)시간이내에한하여영장없이압수.수색또는검증을할수있다\.?",
        body,
    )
    if match:
        hits.append(
            dict(
                rule="urgent_hours",
                references=["217"],
                reason="긴급체포 시 무영장 처분의 제한 시간과 계속 압수의 청구 시한을 구분한다.",
                truth=int(match[1]) == 24,
            )
        )
    return hits
