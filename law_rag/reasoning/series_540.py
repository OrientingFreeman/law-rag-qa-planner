"""535–540. Public trial scope, notice, capacity, removal, appeal grounds and recording consent."""

from .series import Rule, Effect, Court, Law
from .series_510 import Review

TRIAL = Court(
    "p170900",
    "2013도2511",
    "940c2a7d7c69dd5ef0ab2bdd30d0691a7a370dde89b4764cbd768a9a769ae003",
    "공개금지결정",
    ("헌법제109조", "재판의심리와판결은공개하되"),
)
FILING = Law("cpa.254.1", ("공소장을관할법원에제출",))
SERVICE = Law("cpa.266.0", ("공소의제기가있는때에는", "공소장의부본", "송달하여야한다"))
CAPACITY = Court(
    "p139744",
    "90도646",
    "970816d3c71d9ed097d22c9726a05064308f3773c31aeab2945fb30675359a34",
    "방청인의수를제한",
    ("법정의규모", "방청인의수를제한", "반하는것은아니므로"),
)
# The review day is a diagnostic cutoff, not a claim of a new enactment.
ORDER = Review(
    "https://www.law.go.kr/법령/법원조직법/제58조",
    "법원조직법58",
    "2014-07-26",
    "threat to order or dignity",
    "individual removal",
)
CAMERA = Review(
    "https://www.law.go.kr/LSW/lsLawLinkInfo.do?chrClsCd=010202&lsJoLnkSeq=900171308",
    "법정방청및촬영규칙4.2",
    "1982-03-04",
    "public interest warrants permission",
    "consent not necessary",
)
APPEAL = Effect(
    "appeal",
    True,
    (Law("cpa.361-5.0", ("항소이유", "9.공판의공개에관한규정에위반한때")),),
)
# Cassation alone requires impact. The unconditional alternative fails.
FINAL = Effect(
    "unconditional_cassation",
    False,
    (Law("cpa.383.0", ("상고이유", "판결에영향을미친")), TRIAL),
    "no_automatic_cassation",
)
NUMBER = Effect("capacity", True, (CAPACITY,))
REMOVE = Effect("individual", True, (ORDER,), "order_risk_only")
PREFIX = "(?:공개주의란모든국민이참관하는것을의미하는것이아니므로)?재판장은법정질서를유지하기위해필요하다고판단될때"
NOTICE = "공개주의는검사의공소제기절차에는적용되지않으므로공소제기전까지피고인이공소제기의여부나그내용을알수없었다고하더라도공개주의에"
PHOTO = "재판장은공공의이익을위하여상당한이유가있는경우라도피고인의동의가있는경우에한하여법정안에서녹화,촬영,중계방송등의행위를"
REASON = "공판의공개에관한규정에위반한때에는"
RULES = (
    Rule(
        "pre_filing",
        NOTICE,
        "위반된다",
        "위반되지않는다",
        (Effect("publicity", False, (TRIAL, FILING, SERVICE), "public_hearings_only"),),
    ),
    Rule(
        "attendance", PREFIX + "방청인의수를", "제한할수있다", "제한할수없다", (NUMBER,)
    ),
    Rule(
        "expel", PREFIX + "특정인에대하여퇴정을", "명할수있다", "명할수없다", (REMOVE,)
    ),
    Rule(
        "order",
        PREFIX + "방청인의수를제한할수도있고,?특정인에대하여퇴정을",
        "명할수도있다",
        "명할수없다",
        (NUMBER, REMOVE),
    ),
    Rule("appeal", REASON + "항소이유가", "된다", "되지않는다", (APPEAL,)),
    Rule(
        "review_routes",
        REASON + "항소이유또는상고이유가",
        "된다",
        "되지않는다",
        (APPEAL, FINAL),
        connective="or",
    ),
    Rule(
        "camera",
        PHOTO,
        "허가할수있다",
        "허가할수있는것은아니다",
        (Effect("consent_required", False, (CAMERA,), "public_interest_exception"),),
        end="2017-08-03",
    ),
)
PROBES = (
    (REASON + "항소이유가", "된다", "되지 않는다", "공개", "기일"),
    (
        PHOTO,
        "허가할 수 있다",
        "허가할 수 있는 것은 아니다",
        "상당한이유가있는",
        "상당한이유가없는",
    ),
    (NOTICE, "위반된다", "위반되지 않는다", "공소제기전까지", "공판후에도"),
    (
        "재판장은 법정질서를 유지하기 위해 필요하다고 판단될 때 방청인의 수를",
        "제한할 수 있다",
        "제한할 수 없다",
        "재판장",
        "피고인",
    ),
)
