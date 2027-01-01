"""523–528. Separate formal legality, substance, personal liberty, necessity and reliability."""

from .series import Rule, Effect, Court, Law
from .series_510 import Review

URL = "https://www.law.go.kr/detcInfoP.do?detcSeq=135266"


def review(topic, conclusion):
    return Review(URL, "93헌바26", "1994-04-28", topic, conclusion)


FORM = Effect(
    "legality", True, (review("procedure", "legality"),), "constitutional_review"
)
FAIR = Effect(
    "substance",
    True,
    (review("substantive adequacy", "rational and just law"),),
    "constitutional_review",
)
RIGHT = Court(
    "p605627",
    "2003모402",
    "b7f425a16167f4160d19855bf6406d93588004791e084ed59872f80ec083461b",
    "변호인의참여",
    ("신체의자유", "국가형벌권보다개인의인권옹호에우위를두고", "인신구속에신중"),
)
NECESSITY = Law("cpa.314.0", ("제312조또는제313조", "사망·질병", "진술할수없는때"))
TRUST = Law("cpa.314.0", ("특히신빙할수있는상태", "증명된때에한한다"))
HEAD = "적법절차의원칙은형사절차의"


def process(key, tail, *parts):
    return Rule(
        key,
        HEAD + tail,
        "보장해야함을의미한다|보장하여야한다",
        "보장할필요가없다",
        parts,
    )


RULES = (
    process("form", "적법성을", FORM),
    process("substance", "적정성을", FAIR),
    process("both", "적법성뿐만아니라적정성도", FORM, FAIR),
    Rule(
        "liberty",
        "헌법제12조제1항제2문과동조제3항에서적법절차의원칙을규정한것은법관이(?:인신구속에관한)?헌법과법률을적용함에있어",
        "국가형벌권보다개인의인권옹호에우위를두라는취지이다",
        "개인의인권옹호보다국가형벌권에우위를두라는취지이다",
        (Effect("priority", True, (RIGHT,), "article12_liberty_context"),),
    ),
    Rule(
        "hearsay_exception",
        "직접주의와전문법칙의예외를규정한(?:「형사소송법」|형사소송법)제314조는(?:그내용에있어서합리성과정당성을갖춘적정한것이어서)?적법절차에",
        "합치하는법률규정이다|합치한다",
        "합치하지않는다",
        (
            Effect(
                "constitutional_design",
                True,
                (
                    NECESSITY,
                    TRUST,
                    review("limited hearsay exception", "consistent with due process"),
                ),
                "shared_guarantees_only",
            ),
        ),
    ),
)
PROBES = (
    *(
        (
            "적법절차의 원칙은 형사절차의 " + item,
            "보장하여야 한다",
            "보장할 필요가 없다",
            "적법절차",
            "공개",
        )
        for item in ("적정성을", "적법성을")
    ),
    (
        "직접주의와 전문법칙의 예외를 규정한 형사소송법 제314조는 적법절차에",
        "합치한다",
        "합치하지 않는다",
        "314",
        "315",
    ),
    (
        "헌법 제12조 제1항 제2문과 동조 제3항에서 적법절차의 원칙을 규정한 것은 법관이 인신구속에 관한 헌법과 법률을 적용함에 있어",
        "국가형벌권보다 개인의 인권옹호에 우위를 두라는 취지이다",
        "개인의 인권옹호보다 국가형벌권에 우위를 두라는 취지이다",
        "인신구속",
        "민사계약",
    ),
)
