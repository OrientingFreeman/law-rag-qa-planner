"""Combine the jury act and criminal procedure rules with the statutory bank."""

from .exam_provisions import load

TEXTS = load()
CAN = ("할수있다", "할수없다")
YES = ("한다", "하지않는다")


def provisions(name, refs, condition, effect, other=()):
    keys = ["law." + k for k in refs.split()]
    return (name, tuple((k, TEXTS[k]["text"]) for k in keys) + other, condition, *effect)


PROCEDURE = (
    provisions(
        "evidence_objection",
        "objection",
        "피고인은증거조사에관하여법령의위반이있거나상당하지아니함을이유로하여이의신청을할수있고증거조사의결과에대하여의견을개진",
        CAN,
        (
            ("cpa.296.1", "피고인 또는 변호인은 증거조사에 관하여 이의신청"),
            ("cpa.293.0", "각 증거조사의결과에 대한 의견을 묻고"),
        ),
    ),
    provisions(
        "preparation",
        "jury_prepare",
        "국민참여재판에서(?:는)?공판준비기일이필수적절차이지만일반형사재판에서는공판준비기일이필수적절차",
        ("가아니다", "이다"),
        (
            ("cpa.266-5.1", "공판준비절차에 부칠 수 있다"),
            ("cpa.266-5.2", "서면으로 준비하게 하거나"),
        ),
    ),
    provisions(
        "inspection_request",
        "inspect",
        "(?:피의자|피고인|변호인|검사)[은는]증거보전절차의처분에관한서류와증거물의열람또는등사를판사에게신청",
        CAN,
        (("cpa.184.1", "미리 증거를 보전하지 아니하면"),),
    ),
    provisions(
        "custody_clock",
        "first_day exclude_days",
        "(?:사법경찰관이나검사의)?피의자구속기간제한일수는피의자를체포또는구인한날부터기산하고구속영장청구접수일부터구속영장발부일까지의기간은구속기간에산입",
        ("하지않는다", "한다"),
    ),
    provisions(
        "detention_reapplication",
        "restart important",
        "검사가(?:관할지방법원판사에게청구하여)?발부받은영장으로피의자를구속한때로부터10일이내에공소를제기하지(?:아니하고|않고)석방한경우동일한범죄사실로다시구속영장을",
        ("청구하는것이항상금지되지는않는다", "청구할수없다"),
    ),
    provisions(
        "jury_eligible",
        "jury_scope",
        "합의부관할사건과그미수죄·교사죄·방조죄·예비죄(?:·음모죄)?사건및이들관련사건으로병합심리하는사건은국민참여재판의대상사건이",
        ("될수있다", "될수없다"),
    ),
    provisions(
        "jury_evidence_role",
        "jury_voice jury_request jury_evidence",
        "배심원은(?:사실의인정뿐만아니라법령의적용이나형의양정에관하여도의견을제시할권한이있고피고인·증인에대하여필요한사항을신문하여줄것을재판장에게요청하거나)?법원의증거능력에관한심리에관여",
        CAN[::-1],
    ),
    provisions(
        "jury_transfer",
        "jury_regular",
        "(?:국민참여재판을진행하는중이라하더라도)?피고인의질병등으로공판절차가장기간정지되거나그밖에심리의제반사정으로국민참여재판을계속진행하는것이부적절한경우통상절차에회부",
        CAN,
    ),
    provisions(
        "jury_verdict",
        "jury_majority jury_effect",
        "배심원전원의의견이일치하지않아판사의의견을듣고다수결의방법으로내려진(?:유죄|무죄)의평결이라도법원을기속",
        YES[::-1],
    ),
    provisions(
        "unfair_examination",
        "unfair",
        "피의자신문에참여한변호인은신문중에신문방법의위법함을이유로이의제기를할수있고부당함을이유로는이의제기를",
        CAN,
    ),
    provisions(
        "impeachment_honor",
        "credit honor",
        "(?:주신문에든반대신문에서든|주신문에서|반대신문에서)증인의명예를해치는내용의신문은탄핵신문으로허용",
        ("되지않는다", "된다"),
    ),
    (
        "independent_counsel",
        (
            ("cpa.36.0", "변호인은 독립하여 소송행위"),
            ("cpa.93.0", "피고인, 변호인과"),
            ("cpa.94.0", "피고인의 변호인"),
        ),
        "변호인은독립하여구속취소청구를할수도있고피고인의명시한의사에반하여보석을청구",
        "할수도?있다",
        "할수없다",
    ),
)
