"""348. Narrow, source-first readings. Require the entire condition, actor and result."""

from dataclasses import dataclass
import re
from .link334_statute import text
from .align304_sections import restore
from .auto298_text import CITE, DOCKET


@dataclass(frozen=True)
class Reading:
    method: str
    # Each alternative states the same premise, followed by one signed effect.
    premises: tuple
    affirmed: tuple
    denied: tuple
    references: tuple

    def sign(self, claim):
        if claim in self.affirmed:
            return True
        if claim in self.denied:
            return False


def remedy(raw, issue, articles):
    m = re.fullmatch(
        r"(기피신청을받은법관)이형사소송법제(\d+)조에위반하여본안의소송절차를정지하지않은채그대로소송을진행하여서한(소송행위)는그효력이없고,이는그후그(기피신청에대한기각결정)이확정되었다고하더라도마찬가지이다",
        raw,
    )
    if (
        not m
        or articles != "형사소송법제" + m[2] + "조"
        or not issue.endswith(
            "효력(=무효)및그후"
            + m[4]
            + "이확정된경우에도동일한법리가적용되는지여부(적극)"
        )
    ):
        return
    stem = (
        m[1]
        + "이소송진행을정지해야함에도정지하지않고한"
        + m[3]
        + "의경우그후"
        + m[4]
        + "이확정"
    )
    prefixes = (stem + "되면그하자가", stem + "되더라도그하자가")
    return Reading(
        "continuing_defect",
        ("stay_required", "invalid_act"),
        tuple(p + "치유되지않는다" for p in prefixes),
        tuple(p + "치유된다" for p in prefixes),
        ((m[2], ""),),
    )


def notice(raw, issue, articles):
    m = re.fullmatch(
        r"형사소송법제(\d+)조에서(약식명령)의고지는검사와(피고인)에대한재판서의송달에의하도록규정하고있으므로,\2은그재판서를\3에게송달함으로써효력이발생하고,(변호인)이있는경우라도반드시\4에게\2등본을송달해야하는것은아니다",
        raw,
    )
    if (
        not m
        or not articles.startswith("[1]형사소송법제" + m[1] + "조,")
        or not issue.startswith(
            "[1]"
            + m[3]
            + "에게"
            + m[4]
            + "이있는경우,반드시"
            + m[4]
            + "에게"
            + m[2]
            + "등본을송달해야하는지여부(소극)및"
        )
    ):
        return
    result = m[3] + "에대한고지의효력이발생"
    stem = m[2] + "은그재판서를" + m[3] + "에게송달함으로써" + result
    tail = m[4] + "이있는경우에는" + m[4] + "에게도" + m[2] + "등본을"
    prefixes = (stem + "하나," + tail, stem + "하고," + tail)
    return Reading(
        "service_condition",
        ("personal_service",),
        tuple(p + "송달해야하는것은아니다" for p in prefixes),
        tuple(p + "송달해야" + result + "한다" for p in prefixes),
        ((m[1], ""),),
    )


def record(raw, issue, articles):
    m = re.fullmatch(
        r"형사소송법제(\d+)조에규정된증거동의는소송주체인검사와피고인이하는것이고,변호인은피고인을대리하여증거동의에관한의견을낼수있을뿐이므로,(피고인이변호인과함께출석한공판기일의공판조서에검사가제출한증거에대하여동의한다는기재가되어)있다면(이는피고인이증거동의를한것으로보아야하고),(그기재는절대적인증명력을)가진다",
        raw,
    )
    if (
        not m
        or issue
        != m[2]
        + "있는경우,피고인이증거동의를한것으로보아야하는지여부(적극)및그기재의증명력"
    ):
        return
    a = re.fullmatch(r"형사소송법제(\d+)조,제" + m[1] + r"조", articles)
    if not a:
        return
    stems = tuple(m[2] + k + m[3] + "," + m[4] for k in ("있다면", "있는경우"))
    return Reading(
        "consent_record",
        ("attendance", "consent_attribution"),
        tuple(s + "가진다" for s in stems),
        tuple(s + "가지지않는다" for s in stems),
        ((a[1], ""), (m[1], "1")),
    )


def purpose(raw, doc):
    if (c := CITE.search(raw)) and DOCKET.search(c[0]):
        raw = raw[: c.start()].removesuffix(".")
    m = re.fullmatch(
        r"(타인의진술을내용으로하는진술이전문증거인지)여부는요증사실과의관계에서정하여지는바,(원진술의내용인사실)이요증사실인경우에는전문증거이나,(원진술의존재자체)가요증사실인경우에는본래증거이지전문증거가아니다",
        raw,
    )
    if not m:
        return
    other = m[1] + "는요증사실과관계에서정하여지는데," + raw.split(",", 1)[1]
    if sum(text(i.raw) == other for i in restore(doc["summary"]).items) != 1:
        return
    stems = tuple(
        m[1]
        + "여부는요증사실과의관계에서"
        + verb
        + ",요증사실이"
        + m[2]
        + "이아니라"
        + m[3]
        + "인경우에도전문증거에"
        for verb in ("정해지므로", "정하여지므로")
    )
    return Reading(
        "proof_purpose",
        ("purpose_controls", "existence_only"),
        tuple(s + "해당하지않는다" for s in stems),
        tuple(s + "해당한다" for s in stems),
        (),
    )


def definition(raw, doc, book):
    # The same verbatim definition must precede the case-specific application in both fields.
    m = re.match(
        r'형사소송법제(\d+)조는([^".]+다)고규정하고있는데여기서말하는"([가-힣]+)"이란([가-힣,]+)을말하는것이므로(?=사건이각각)',
        raw,
    )
    if (
        not m
        or not text(doc["summary"]).startswith(m[0] + "사건이각각")
        or text(doc["articles"]) != "형사소송법제" + m[1] + "조"
    ):
        return
    row = book.current["rows"].get("cpa." + m[1] + ".0")
    if (
        not row
        or text(row["text"]) != m[2]
        or m[2].count(m[3]) != 1
        or any(v in m[4] for v in ("다만", "예외", "제외"))
    ):
        return
    stems = tuple(
        "형사소송법제" + m[1] + "조" + body + "의‘" + m[3] + "’은" + m[4] + "을"
        for body in ("(" + m[2] + ")", "")
    )
    return Reading(
        "express_definition",
        ("quoted_law", "defined_term"),
        tuple(s + "말한다" for s in stems),
        tuple(s + "말하지않는다" for s in stems),
        ((m[1], ""),),
    )
