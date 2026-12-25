"""Parse only supported whole claims into (knowledge key, asserted value) pairs."""

import re
from .exam_knowledge import NORMS, compare

# Intermediate words (including negatives) never determine the final polarity.
MODES = {
    "power": {
        "허용": "할수있다|허용된다|가능하다",
        "불허": "할수없다|할수는없다|하지못한다|하여서는아니된다|허용되지않는다|허용되지아니한다|불가능하다",
    },
    "duty": {
        "의무": "해야한다|하여야한다",
        "의무없음": "하지않아도된다|할필요가없다|하지아니하여도된다",
    },
    "scope": {
        "적용": "적용된다|적용한다",
        "배제": "적용되지않는다|적용되지아니한다|적용하지아니한다|적용하지않는다",
    },
    "recognition": {"인정": "인정된다|있다", "부정": "인정되지않는다|인정되지아니한다|없다"},
    "notice": {"즉시": "즉시", "7일": "7일이내에", "10일": "10일이내에"},
    "court": {"합의부": "(?:법원)?합의부", "단독판사": "단독판사"},
    "form": {"서면": "서면", "구술": "구술", "구술 또는 서면": "구술또는서면|서면또는구술"},
    "end": {"종료": "종료한다|종료된다", "계속": "종료하지않는다|종료되지않는다|계속된다"},
    "valid": {"적법": "적법하다", "부적법": "부적법하다"},
    "time": {"결정일": "결정이있는날|결정일", "확정일": "결정이확정된날|결정확정일"},
    "basis": {
        "당초 기소": "당초의?공소제기가있었던시점|공소제기(?:시점|시|일)",
        "공소장 변경": "공소장변경(?:시점|시|일)",
    },
    "penalty": {
        "변경 후 법정형": "변경된공소사실",
        "변경 전 법정형": "당초의?공소사실|변경전의?공소사실",
    },
    "maximum": {"중한 형": "중한형|무거운형", "경한 형": "경한형|가벼운형"},
    "transfer": {
        "적용": "미친다|있다|준용된다",
        "배제": "미치지않는다|없다|준용되지않는다|준용되지아니한다",
    },
    "proof": {
        "합리적 의심 배제": "합리적(?:인)?의심(?:의여지)?(?:이없을|을배제할)정도",
        "개연성": "단순한개연성의정도",
    },
    "presume": {"무죄": "무죄", "유죄": "유죄"},
}


def template(key, pattern, mode="power"):
    lexicon = MODES[mode]
    if key not in NORMS or NORMS[key].expected not in lexicon:
        raise ValueError(key)
    values = "|".join(lexicon.values())
    return key, re.compile(pattern.replace("@", f"(?P<value>{values})")), lexicon


# Bind the asserted slot independently of which value the knowledge base expects.
TEMPLATES = (
    template(
        "presumed",
        r"피고인은유죄(?:의)?판결(?:이)?확정(?:되기전|될때|시)까지@로추정된다",
        "presume",
    ),
    template(
        "record",
        r"누구든지법정안에서는재판장의허가없이(?:녹화|촬영|중계방송|녹화,촬영,중계방송등의행위)를?@",
    ),
    template("support", r"범죄사실의?인정은@에?이르러야한다", "proof"),
    template(
        "defense.open",
        r"(?:국선변호인이선정된사건|필요적변호사건)(?:에관하여는|에서는)(?:원칙적으로)?변호인(?:의출석)?없이(?:는)?개정@",
    ),
    template(
        "defense.sentence",
        r"(?:국선변호인이선정된사건|필요적변호사건)에서(?:도)?변호인(?:의출석)?없이(?:는)?판결만을선고@",
    ),
    template("renew.judge", r"공판개정후(?:에)?판사가(?:변경|교체)된때에는공판절차를갱신@", "duty"),
    template(
        "renew.prosecutor",
        r"공판개정후(?:에)?(?:공소유지를담당하는)?검사가(?:교체|변경)된때에는공판절차를갱신@",
        "duty",
    ),
    template(
        "prosecutor.absent",
        r"검사가공판기일의통지를2회이상받고출석하지아니하거나판결만을선고하는때에는검사의출석없이개정@",
    ),
    template(
        "late.proof",
        r"공판준비기일에신청하지못한증거라도공판기일에법원이직권으로증거(?:를)?조사를?@",
    ),
    template(
        "list",
        r"검사는공소제기된사건에관한서류또는물건의목록에대하여는피고인이나변호인의열람또는등사를거부@",
    ),
    template(
        "consent",
        r"검사와피고인이증거로할수있음을동의한서류또는물건은진정한것으로인정한때에는증거로사용@",
    ),
    template(
        "notice",
        r"검사가(?:불기소|타관송치|불기소또는타관송치)의처분을한때에는피의자에게@그취지를통지하여야한다",
        "notice",
    ),
    template(
        "petition.final",
        r"재정신청을기각하는결정이확정된사건에대해서(?:는)?다른중요한증거를발견한경우를제외하고(?:는)?소추@",
    ),
    template(
        "petition.date",
        r"재정신청에관하여법원의공소제기결정이있는때에는공소시효에관하여그@에공소가제기된것으로본다",
        "time",
    ),
    template(
        "charge.type",
        r"검사는공소장에수개의범죄사실과적용법조를(?:심판의순서를정하거나또는정하지않고|예비적·택일적으로)기재@",
    ),
    template(
        "complaint",
        r"(?:피해자의명시한의사에반하여죄를논할수없는사건에있어서|반의사불벌죄에서)처벌을희망하는의사표시의철회에관하여도고소의취소에관한규정이@",
        "transfer",
    ),
    template(
        "time.start",
        r"(?:공소제기후)?공소장(?:이변경된|변경이있는)경우(?:에)?(?:변경된공소사실에대한)?공소시효의완성여부는@(?:을|를)기준으로판단(?:하여야|해야)한다",
        "basis",
    ),
    template(
        "time.penalty",
        r"(?:공소장변경절차에의하여공소사실이변경됨에따라그법정형에차이가있는경우에는|공소장변경시)@에대한법정형이공소시효기간의기준이된다",
        "penalty",
    ),
    template(
        "time.max",
        r"(?:2개이상의형을병과하거나2개이상의형에서그1개를과할범죄에는|선택형의경우)@에의하여공소시효의기간을결정한다",
        "maximum",
    ),
    template(
        "time.co",
        r"공범중1인에대한공소제기로인한공소시효정지는다른공범자에게(?:대하여)?효력이@",
        "transfer",
    ),
    template(
        "venue.current",
        r"공소제기당시피고인의현재지(?:인이상범죄지또는주소지가아니더라도|에도)토지관할이@",
        "recognition",
    ),
    template(
        "venue.ship",
        r"국외에있는대한민국선박내에서범한죄에관하여는선적지또는범죄후의선착지도토지관할이@",
        "recognition",
    ),
    template(
        "joinder", r"사물관할을달리하는수개의사건이관련된때에는@(?:가|는)병합관할한다", "court"
    ),
    template(
        "recusal.hold",
        r"변론종결후재판부에대한기피신청을하였다하더라도소송진행을정지하지아니하고판결을선고@",
    ),
    template(
        "appeal.reason",
        r"검사는(?:법령의정당한적용을청구할임무를가지므로)?재판의이유만을다투기위하여상소@",
    ),
    template(
        "appeal.benefit",
        r"검사는(?:유죄판결에도중한죄나중한형을구하는상소뿐만아니라)?피고인의이익을위하여상소@",
    ),
    template(
        "appeal.worse",
        r"(?:피고인만(?:이)?항소한경우|검사가(?:공익적지위내지피고인에대한후견적지위에서)?피고인의이익을위하여(?:항소|상소)한경우)(?:에도|에는)불이익변경금지(?:의원칙)?(?:가|이)?@",
        "scope",
    ),
    template(
        "preservation.form",
        r"(?:검사|피고인|피의자|변호인)(?:가|이)증거보전을청구할때에는@으로그사유를소명하여야한다",
        "form",
    ),
    template(
        "preservation.methods",
        r"(?:검사|피고인|피의자|변호인)(?:는|은)제1회공판기일전에한하여판사에게증인신문뿐만아니라압수·수색·검증을내용으로하는증거보전을청구@",
    ),
    template(
        "summary.reject", r"약식명령에대한정식재판청구를기각하는결정에대(?:해서|하여)는즉시항고를?@"
    ),
    template(
        "retrial.menso",
        r"(?:면소판결은유죄확정판결이라할수없으므로)?면소판결을대상으로한재심청구는@",
        "valid",
    ),
    template(
        "retrial.death",
        r"재심청구인이재심의청구를한후청구에관한결정이확정되기전에사망한경우(?:에)?재심청구절차는(?:재심청구인의사망으로)?@",
        "end",
    ),
)


def decode(lexicon, raw):
    return next(value for value, pattern in lexicon.items() if re.fullmatch(pattern, raw))


REASONS = {
    "prior_final": r"(?:동일사건에대하여)?확정판결이있(?:은|는)",
    "expiry": r"공소시효가완성된",
    "general_amnesty": r"일반사면이있(?:은|는)",
    "charge_withdrawn": r"(?:검사가공소를취소한|공소가취소된)",
    "complaint_withdrawn": r"친고죄에서고소가적법하게취소된",
    "death_or_dissolution": r"피고인이사망한|피고인인법인이존속하지않게된",
    "no_jurisdiction": r"피고인에대하여재판권이없(?:는|은)",
    "invalid_prosecution": r"공소제기(?:의절차)?가법률의규정에(?:위반|반)하여무효인",
    "duplicate": r"공소(?:가)?제기된사건에대하여다시공소(?:가)?제기된",
    "competing_courts": r"관할의경합으로심판을할수없게된",
}
RULING = re.compile(
    r"(?P<ground>.+?)(?:때|경우)(?:에는|에|는|라면|이면|인때에는)?(?:,)?(?:법원은)?(?P<form>공소기각의?(?:판결|결정)|면소의?판결|무죄판결|관할위반판결)을(?:선고)?(?:하여야|해야)한다"
)
DEFENSE = {
    "피고인이구속된": "detained",
    "피고인이미성년자인": "minor",
    "피고인이70세이상인": "senior",
    "사형또는무기또는단기3년이상의징역에해당하는사건인": "serious",
}
JURY = r"국민참여재판에서(?:는)?(?:피고인이(?:법정|공판정)에서(?:공소사실에대하여)?자백(?:한경우에도|하는경우에도))?간이공판절차(?:규정)?(?:을|를|가|이)"
SERVE = r"(?:수소)?법원은(?:공소의?제기가있는때에는지체없이,?)?늦어도제1회공판기일전([0-9]{1,4})일까지(?:는)?(?:피고인또는변호인에게공소장부본을|공소장부본을피고인또는변호인에게)송달(?:하여야|해야)한다"


def atomic(s):
    # Syntactic variants with unchanged subject, scope and legal effect.
    s = s.replace("유죄의판결이확정되기전까지", "유죄판결확정시까지")
    s = s.replace("유죄판결이확정되기까지", "유죄판결확정시까지")
    s = s.replace("국민참여재판에서는간이공판절차의규정", "국민참여재판에서는간이공판절차규정")
    for key, pattern, lexicon in TEMPLATES:
        if m := pattern.fullmatch(s):
            return key, decode(lexicon, m["value"])
    if m := RULING.fullmatch(s):
        for key, pattern in REASONS.items():
            if re.fullmatch(pattern, m["ground"]):
                return "ruling." + key, m["form"].replace("의", "")
    if m := re.fullmatch(
        r"(.+?)(?:때|경우)(?:에는|에)?(?:변호인이없으면|변호인이없는때에는)법원은직권으로(?:국선)?변호인을선정(.+)",
        s,
    ):
        if m[1] in DEFENSE and (key := "counsel." + DEFENSE[m[1]]) in NORMS:
            for value, pattern in MODES["duty"].items():
                if re.fullmatch(pattern, m[2]):
                    return key, value
    if m := re.fullmatch(
        JURY + "(적용하지아니한다|적용되지않는다|적용할수는?없다|적용할수있다|적용한다|적용된다)", s
    ):
        return "jury.simplified", (
            "적용" if m[1] in ("적용한다", "적용된다", "적용할수있다") else "배제"
        )
    if m := re.fullmatch(SERVE, s):
        return "serve", str(int(m[1])) + "일 전"
    if m := re.fullmatch(
        r"즉결심판의대상은([0-9]{1,7})(만?)원(이하|미만)의벌금,구류또는과료에처할사건이다", s
    ):
        return "immediate.limit", str(int(m[1]) * (10000 if m[2] else 1)) + "원 " + m[3]
    if m := re.fullmatch(
        r"검사와피고인이증거로할수있음을동의한서류또는물건은진정한것으로인정한때에는증거로(할수있다|할수없다)",
        s,
    ):
        return "consent", decode(MODES["power"], m[1])
    if m := re.fullmatch(
        r"공소취소에의한공소기각의결정이확정된때에는공소취소후그범죄사실에대한다른중요한증거를발견한(경우에한하여|경우가아니라도)다시공소를제기할수있다",
        s,
    ):
        return "refile", (
            "취소 후 다른 중요 증거 발견 필요" if m[1] == "경우에한하여" else "추가 증거 불필요"
        )
    if m := re.fullmatch(
        r"긴급체포후구속영장을받지못하여석방된자를동일한범죄사실로(영장없이)?다시체포할수(있다|없다)",
        s,
    ):
        if m[1]:
            return "re_arrest", "필요" if m[2] == "없다" else "불필요"
        if m[2] == "없다":
            return "re_arrest", "영장 유무 관계없이 금지"
    if m := re.fullmatch(
        r"재심사유중‘무죄등을인정할명백한증거’에해당하는지여부는새로발견된증거만을독립적·고립적으로고찰하여그증거가치만으로판단(하여야한다|해서는안된다)",
        s,
    ):
        return "retrial.novelty", "허용" if m[1] == "하여야한다" else "불허"


PROCEDURE = re.compile(
    r"(일반공판|간이공판|약식|즉결심판)(?:절차)?(?:에서(?:는)?|에있어서는|에는)(.+)"
)
LAW = re.compile(r"(자백의?보강|자백의?배제|전문)법칙")
SCOPE = re.compile(
    r"(.+?)(?:은|는|이|가)(적용된다|적용한다|적용되지않는다|적용되지아니한다|적용하지아니한다|적용하지않는다)"
)
CONNECTOR = re.compile(
    r"(적용되|적용되지않|적용되지아니하|적용하|적용하지않|적용하지아니하)(?:지만|고|며),?"
)
# Always require every conjunct, including ones after a negative.
ENDING = {
    "적용되": "적용된다",
    "적용하": "적용한다",
    "적용되지않": "적용되지않는다",
    "적용되지아니하": "적용되지아니한다",
    "적용하지않": "적용하지않는다",
    "적용하지아니하": "적용하지아니한다",
}


def scopes(s):
    scope = None
    claims = []
    parts = CONNECTOR.sub(lambda m: ENDING[m[1]] + "\n", s).splitlines()
    for part in parts:
        if m := PROCEDURE.fullmatch(part):
            scope, part = m.groups()
        m = SCOPE.fullmatch(part)
        if not scope or not m:
            return
        for item in re.split("과|와|및|,|·", m[1]):
            law = LAW.fullmatch(item)
            if not law:
                return
            key = scope + "." + law[1].replace("의", "")
            if key not in NORMS:
                return
            claims.append((key, decode(MODES["scope"], m[2])))
    return claims


def sequence(s):
    items = re.split("[－→-]", s)
    if len(items) == 5 and sorted(items) == sorted(NORMS["trial.order"].expected.split("→")):
        return [("trial.order", "→".join(items))]


def parse(s):
    if not s or s.endswith(("지만", "며", "하고", ",")):
        return
    if claims := scopes(s):
        return claims
    if pair := atomic(s):
        return [pair]
    # Independent complete sentences only. No disjunctions or implied actors.
    parts = re.split(r"(?<=다)[.。](?:그리고|또한)?", s)
    if 1 < len(parts) <= 4:
        pairs = []
        for part in parts:
            if clause := scopes(part):
                pairs.extend(clause)
            elif pair := atomic(part):
                pairs.append(pair)
            else:
                return
        return pairs
    if re.fullmatch(
        r"공소장변경이있는경우공소시효의완성여부는당초의공소제기가있었던시점을기준으로판단할것이고,?공소장변경시를기준으로삼을것은아니다",
        s,
    ):
        return [("time.start", "당초 기소")]
    if s.startswith("공소시효는공소의제기로진행이정지되며,"):
        pair = atomic(s.split(",", 1)[1])
        if pair and pair[0] == "time.co":
            return [("time.filing", "정지"), pair]


def match(s, year, *, ordered=False):
    pairs = sequence(s) if ordered else parse(s)
    if not pairs:
        return
    return [compare(key, claim, year) for key, claim in pairs]
