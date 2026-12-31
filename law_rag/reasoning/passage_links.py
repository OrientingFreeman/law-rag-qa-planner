"""Reviewed, directional bridges between a proposition and an extracted ratio.

The grammar consumes the entire assertion. The issue, the reasons, and where
required a summary or preceding provision must independently supply their
respective premises. No exam IDs, neighbor propositions or scores enter here.
"""

from dataclasses import dataclass
import re
from .passage_sections import readings
from .passage_query import articles
from .passage_rules import LIMIT


@dataclass(frozen=True)
class Bridge:
    name: str
    statutes: str
    premise: str
    positive: str
    negative: str
    title: str
    reason: str
    effect: bool
    summary: str = ""
    previous: str = ""

    def assertion(self, s):
        for sign, tail in ((True, self.positive), (False, self.negative)):
            m = re.fullmatch(self.premise + "(?:" + tail + ")", s)
            if m:
                return sign, m.groupdict()

    def accepts(self, doc, r, bindings):
        p = r.reasons[-1]
        if p.number != r.effect or (p.role != "doctrine" and not self.summary):
            return False
        cites = readings(r.citations.raw(doc))
        if "형사소송법" not in cites or not {
            x.split(".")[0] for x in self.statutes.split()
        } <= articles(cites):
            return False
        title = readings(r.issue.raw(doc))
        body = readings(p.raw(doc))
        if not re.search(self.title, title):
            return False
        if self.summary and (
            not r.summary or not re.search(self.summary, readings(r.summary.raw(doc)))
        ):
            return False
        if self.previous and not any(
            re.search(self.previous, readings(prev.raw(doc))) for prev in r.reasons[:-1]
        ):
            return False
        # A proviso in the operative passage requires separate review, except
        # the explicit statutory proviso checked by the proof-standard bridge.
        if LIMIT.search(body) and self.name != "proof_standard":
            return False
        pattern = self.reason.format(**{k: re.escape(v) for k, v in bindings.items()})
        return bool(re.search(pattern, body))


VIOLATION = "판결에영향을미친법률위반이있는경우에해당"
VIEW = "검사가양형에관한의견진술을하지않"
OFFER = "검사에게의견진술의기회를"
ACTS = "(?:증거조사와피고인신문|피고인신문과증거조사)"
CHALLENGE = "기피신청을받은법관이"
DENIED = "기피신청에대한기각결정이확정"
TRIAL = "필요적변호사건"
NOTICE = "(?:피고인에대한고지의)?효력이발생"
COPY = "변호인에게(?:도)?약식명령등본을송달해야"
SAME = "공소사실의동일성이인정되면"
REMAND = "상고심에서원심판결을파기하고사건을항소심에환송한경우(?:에도|에는|에)"
DISCLOSE = "(?:수사)?서류등의열람·등사또는서면의교부를허용할것을명한결정"
RECORD = "다른피고인에대한형사사건의공판조서"
WITNESS = "중일부인증인신문조서"
PROBATIVE = "진술또는작성이특히신빙할수있는상태하에서행하여졌음"
DOUBT = "합리적인의심의여지를배제할정도"
LOW = "단지그러(?:한|할)개연성이있다는정도로는부족하고"
BRIDGES = (
    Bridge(
        "sentencing_opportunity",
        "302.0 383.0",
        ACTS
        + "(?:을종료한후|가종료된후)"
        + OFFER
        + "(?:주었음에도|부여하였으나)"
        + VIEW
        + "은경우(?:이는)?"
        + VIOLATION,
        "한다|한다고할수있다",
        "하지않는다|한다고할수없다",
        VIEW + "은것이" + VIOLATION + r"하는지여부\(소극\)",
        ACTS
        + "가종료되었음을선언한후"
        + OFFER
        + "주었음이명백한바이러한경우"
        + VIEW
        + "았다하더라도이로써"
        + VIOLATION
        + "한다고할수없고",
        False,
    ),
    Bridge(
        "stay_defect",
        "22.0",
        CHALLENGE
        + "소송진행을정지해야함에도정지하지않고한소송행위(?:의경우|는)그후"
        + DENIED
        + "되면(?:그)?하자가",
        "치유된다",
        "치유되지않는다",
        CHALLENGE
        + r"소송진행을정지하지않고한소송행위의효력\(=무효\)및그후"
        + DENIED
        + r"된경우에도동일한법리가적용되는지여부\(적극\)",
        CHALLENGE
        + "형사소송법제22조에위반하여본안의소송절차를정지하지않은채그대로소송을진행하여서한소송행위는그효력이없고이는그후그"
        + DENIED
        + "되었다고하더라도마찬가지이다$",
        False,
    ),
    Bridge(
        "mandatory_counsel",
        "282.0",
        TRIAL
        + "(?:의|에서)제1심공판절차에서(?:변호인이없는피고인에대하여법원이국선변호인을선정하지않은채개정함으로써|변호인없이)이루어진(?P<acts>"
        + ACTS
        + ")등의?소송행위는",
        "무효이다|효력이없다",
        "유효하다|무효가아니다",
        TRIAL + r"에서제1심공판절차가변호인없이이루어진경우제1심이행한소송행위의효력\(=무효\)",
        TRIAL
        + "에해당하는사건에서제1심의공판절차가변호인없이이루어져{acts}등심리가이루어졌다면그와같은위법한공판절차에서이루어진{acts}등일체의소송행위는모두무효이므로",
        True,
    ),
    Bridge(
        "service_necessity",
        "452.0",
        "(?:약식명령은그재판서를피고인에게송달함으로써"
        + NOTICE
        + "하나)?변호인이있는경우(?:에는|에도)"
        + COPY,
        NOTICE + "한다|한다",
        "하는것은아니다",
        "반드시" + COPY + r"하는지여부\(소극\)",
        "약식명령은그재판서를피고인에게송달함으로써"
        + NOTICE
        + "하고변호인이있는경우라도반드시"
        + COPY
        + "하는것은아니다$",
        False,
    ),
    Bridge(
        "repeated_confession",
        "310.0",
        "피고인이범행을(?:인정|자인)하는것을들었다는(?:참고인|피고인아닌자)의(?:검찰진술조서의진술기재|진술)"
        + "(?:은|는)피고인의자백(?:에대한|의)보강증거(?:가|로)될수",
        "있다",
        "없다",
        r"피고인의자백을내용으로하는피고인아닌자의진술이보강증거가될수있는지여부\(소극\)",
        "검찰진술조서의진술기재는피고인이이사건범행을자인하는것을들었다는진술로서.*피고인의자백을피고인의자백으로서보강하는결과가되어아무런보강도하는바없는것이니.*피고인의자백의보강증거로될수없으며",
        False,
        "피고인이범행을자인하는것을들었다는피고인아닌자의진술내용은.*피고인의자백의보강증거로될수없다$",
    ),
    Bridge(
        "amendment_on_remand",
        "298.1 391.0 397.0",
        "(?:피고인의상고에의하여)?" + REMAND + SAME + "(?:항소심에서)?공소장변경이",
        "허용된다|가능하다",
        "허용되지않는다|불가능하다",
        r"환송후항소심에서의공소장변경의적부\(적극\)",
        REMAND + SAME + "공소장변경을허용하여이를심판대상으로삼을수있는바",
        True,
    ),
    Bridge(
        "disclosure_appeal",
        "266-4.2 402.0 403.1",
        "법원이(?:검사에게)?"
        + DISCLOSE
        + "에대하여(?:는)?(?:검사피고인또는변호인이|검사가)?즉시항고를할수",
        "있다",
        "없다",
        "법원이검사에게"
        + DISCLOSE
        + r"이.*판결전의소송절차에관한결정.에해당하는지여부\(적극\).*항고의방법으로불복할수있는지여부\(소극\)",
        "제266조의4에따라법원이검사에게"
        + DISCLOSE
        + "은.*제403조에서말하는‘판결전의소송절차에관한결정’에해당한다할것인데위결정에대하여는형사소송법에서별도로즉시항고에관한규정을두고있지않으므로제402조에의한항고의방법으로불복할수없다고보아야한다$",
        False,
        previous="제403조제1항은.*판결전의소송절차에관한결정에대하여는특히즉시항고를할수있는경우외에는항고하지못한다",
    ),
    Bridge(
        "other_trial_transcript",
        "315.0:3",
        RECORD
        + WITNESS
        + "는(?:‘기타특히신용할만한정황에의하여작성된문서’|형사소송법제315조제3호의서류)에",
        "해당한다",
        "해당하지않는다",
        RECORD + WITNESS + r"의증거능력유무\(적극\)",
        RECORD
        + "는형사소송법제315조제3호에정한서류로서당연히증거능력이있는바.*공판조서"
        + WITNESS
        + "역시형사소송법제315조제3호에정한서류로서당연히증거능력이있다고보아야할것이다$",
        True,
    ),
    Bridge(
        "proof_standard",
        "314.0:proviso",
        "「?형사소송법」?제314조에서의['‘]?(?:참고인의)?"
        + PROBATIVE
        + "에대한증명['’]?은(?:"
        + LOW
        + ")?"
        + DOUBT
        + "에",
        "이르러야한다",
        "이를필요가없다",
        "제314조에서참고인의"
        + PROBATIVE.replace("특히", "‘특히")
        + "’에대한증명의정도\\(="
        + DOUBT
        + r"\)",
        "제314조.*그경우참고인의진술또는작성이‘특히신빙할수있는상태하에서행하여졌음에대한증명’은"
        + LOW
        + DOUBT
        + "에이르러야한다",
        True,
        DOUBT + "에이르러야한다",
    ),
)

# Keep the full stated purpose verbatim on both sides. A different purpose,
# even with the same document type, cannot inherit this conclusion.
BRIDGES += (
    Bridge(
        "custody_register",
        "315.0",
        "체포·구속인접견부는(?P<purpose>[가-힣]{8,96}목적으로작성되는서류)(?:일뿐이므로|이므로)"
        + "(?:「형사소송법」|형사소송법)제315조에따른당연히증거능력이있는서류로볼수",
        "있다",
        "없다",
        "‘체포·구속인접견부’의증거능력",
        "체포·구속인접견부는{purpose}로보일뿐이어서형사소송법제315조제2,3호에규정된당연히증거능력이있는서류로볼수는없다$",
        False,
    ),
)
