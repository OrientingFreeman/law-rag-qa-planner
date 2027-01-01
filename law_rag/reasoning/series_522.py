"""517–522. Separate arrest necessity, warrant rule, attribution, recording, private inducement and evaluation."""

from .series import Rule, Effect, Law, Court

ARREST = Court(
    "p150933",
    "2011도3682",
    "c4dabbfe0c360e5bf0acf25f4d99605a2d5eb6a9bd66ad47f15c72fda362ea7f",
    "체포의필요성",
    ("도망또는증거인멸의염려가있어야", "위법한체포에해당한다"),
)
POWER = Law("cpa.212.0", ("현행범인은누구든지영장없이체포할수있다",))
AGENT = Court(
    "p148759",
    "2010도9016",
    "828aab729c7c908dc0feb7dca311860d7442b5cf94875fb92ced565db3948df8",
    "구속수감",
    ("구속수감되어있던", "압수된휴대전화를제공하여", "수사기관스스로가주체"),
)
INTERCEPT = Court(
    "p148759",
    "2010도9016",
    "828aab729c7c908dc0feb7dca311860d7442b5cf94875fb92ced565db3948df8",
    "불법감청",
    ("피고인의동의가없는상태", "허가등을받지아니한불법감청"),
)
PRIVATE = Court(
    "p69125",
    "2007도7680",
    "6682da147304443bd746bc6ab857b0b20c30b7c81f55781757527952682848c2",
    "함정수사의위법성",
    ("사적인동기", "직접적인관련이없이독자적으로", "수사기관이사술이나계략"),
)
TEST = Court(
    "p69125",
    "2007도7680",
    "6682da147304443bd746bc6ab857b0b20c30b7c81f55781757527952682848c2",
    "함정수사의위법성",
    (
        "유인자가수사기관과직접적인관련을맺지아니한",
        "단순히수차례반복적으로",
        "사술이나계략",
    ),
)


def illegal(name, description, positive, sources, scope=""):
    return Rule(
        name,
        description + "경우(?:는|에는)",
        "위법한수사에해당한다",
        "위법한수사에해당하지않는다",
        (Effect(name, positive, sources, scope),),
    )


NEED = "경찰관이행위의가벌성,범죄의현행성·시간적접착성,범인·범죄의명백성은인정되지만도망또는증거인멸의염려가없는자를현행범인으로체포한"
PHONE = "수사기관이甲으로부터乙의범행에대한진술을(?:듣고|들은(?:다음|후))추가적인증거확보를목적으로구속수감되어있던甲에게그로부터압수한휴대전화를제공하여乙과통화하고범행에관한통화내용을녹음하게한다음,?그휴대전화를제출받은"
INDUCE = "수사기관과직접관련이없는甲이乙의범의를유발하여범행하게하고그정보를제공하자,?수사기관이이를근거로乙을체포한"
RULES = (
    illegal("arrest_need", NEED, True, (POWER, ARREST)),
    illegal(
        "police_interception",
        PHONE,
        True,
        (AGENT, INTERCEPT),
        "analogy_no_authorisation_or_other_consent",
    ),
    illegal(
        "independent_inducement", INDUCE, False, (PRIVATE, TEST), "entrapment_only"
    ),
    Rule(
        "arrest_power",
        "현행범인은누구든지영장없이",
        "체포할수있다",
        "체포할수없다",
        (Effect("power", True, (POWER,)),),
    ),
)
PROBES = (
    (
        "현행범인은 누구든지 영장 없이",
        "체포할 수 있다",
        "체포할 수 없다",
        "현행범인",
        "피의자",
    ),
    *(
        (
            s + " 경우에는",
            "위법한 수사에 해당한다",
            "위법한 수사에 해당하지 않는다",
            a,
            b,
        )
        for s, a, b in (
            (NEED, "염려가없는", "염려가있는"),
            (INDUCE.replace(",?", ","), "관련이없는", "관련이있는"),
            (
                "수사기관이 甲으로부터 乙의 범행에 대한 진술을 들은 후 추가적인 증거확보를 목적으로 구속수감되어 있던 甲에게 그로부터 압수한 휴대전화를 제공하여 乙과 통화하고 범행에 관한 통화내용을 녹음하게 한 다음 그 휴대전화를 제출받은",
                "구속수감",
                "석방",
            ),
        )
    ),
)
