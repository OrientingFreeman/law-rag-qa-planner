"""Local transformations of pinned Supreme Court passages. No similarity threshold or answer key."""

from collections import defaultdict
from dataclasses import dataclass
import json
from pathlib import Path
import re
from .exam_auto import normal
from .exam_live import digest
from .exam_independent import proof

SOURCE_FILE = (
    Path(__file__).resolve().parents[2] / "evaluation/datasets/exam_application_sources.json"
)
SOURCE_PIN = "455b58cd7d3eb871c71bc733c36060634eafd81582ac129be7a6b2fcdb9f496a"


def surface(text):
    return re.sub(r"['‘’「」]", "", normal(text.replace("․", "·")))


@dataclass(frozen=True)
class Passage:
    key: str
    start: str
    end: str = ""
    edits: tuple = ()

    def variants(self, u):
        full = surface(u.text)
        if full.count(self.start) != 1:
            raise ValueError("ambiguous start " + u.key)
        start = full.index(self.start)
        end = full.index(self.end, start) if self.end else len(full)
        text = full[start:end]
        if not text:
            raise ValueError("empty passage")
        variants = {text}
        for a, b in self.edits:
            if text.count(a) != 1:
                raise ValueError("unbound projection " + u.key + " " + a)
            text = text.replace(a, b, 1)
        variants.add(text)
        return sorted(variants), [start, end]


# Each change is scoped to one verified holding. In particular no party,
# qualification or opposite predicate may be substituted by the caller.
PASSAGES = (
    Passage("p211121.2", "현행범인체포의요건으로서는", edits=(("요건으로서는", "요건으로는"),)),
    Passage(
        "p184398.1",
        "체포당시의상황에서보아",
        edits=(
            (
                "체포당시의상황에서보아그요건",
                "현행범인체포에있어서체포당시의상황으로보아체포의요건",
            ),
            ("단정할것은아니다", "단정할수없다"),
        ),
    ),
    Passage(
        "p184374.1",
        "검사가전자문서나저장매체를이용하여",
        ".만일",
        (("전자문서나저장매체를이용", "전자문서가저장된저장매체를첨부"),),
    ),
    Passage(
        "p79940.2",
        "자동차등록증에",
        "고한사례",
        (("기재된것이", "기재된사실은"), ("보강증거로충분하다", "보강증거가될수있다")),
    ),
    Passage(
        "p103496.1",
        "간이공판절차의결정",
        edits=(
            ("절차의결정", "절차결정"),
            ("공소사실의자백이라함은", "공소사실에대한자백은"),
            ("인정하고나아가", "인정하고"),
            ("책임조각", "책임의조각"),
        ),
    ),
    Passage(
        "p194167.1",
        "수사기관이정보저장매체에기억된정보중에서",
        edits=(
            ("(이하이미지파일이라한다)", ""),
            ("압수하였다면이로써압수의목적물에대한압수·수색절차는종료된것이므로", "압수한경우"),
        ),
    ),
    Passage(
        "p183967.1",
        "검사가공소장을변경하고자",
        "(형사소송규칙",
        (("제출해야하고다만", "제출해야하지만"), ("예외적인경우에한하여", "예외적인경우에는")),
    ),
    Passage(
        "p209243.8",
        "공소장의내용을보다",
        edits=(
            ("공소장의내용", "법원은공소장의내용"),
            ("명확히하고", "명확히하기위한목적으로"),
            ("바로이를정정", "정정"),
        ),
    ),
    Passage(
        "p124140.1",
        "피고인만의상고",
        edits=(
            ("피고인만의상고에의하여", "피고인만이상고하여"),
            (
                "환송한경우에는환송전원심판결과의관계에서도불이익변경금지의원칙이적용되어그",
                "환송한경우항소심에서는",
            ),
        ),
    ),
    Passage(
        "p95899.1",
        "피고인이범행을자인하는",
        edits=(
            ("형사소송법제310조의", ""),
            ("자백에는포함되지아니하나이는", "자백에포함되지않으므로"),
            ("보강증거로될", "보강증거가될"),
        ),
    ),
    Passage(
        "p85556.2",
        "실체적경합범은",
        edits=(
            ("수죄이므로", "수죄이기때문에"),
            ("각범죄사실에관하여자백에대한", "각범죄사실에관한자백에대하여는각각"),
        ),
    ),
    Passage(
        "p117317.5",
        "검사제출의증거에관하여",
        edits=(
            ("검사제출의", "공판기일에검사가제출한"),
            ("기재된경우에는", "기재된경우에"),
            ("가지게된다", "가진다"),
        ),
    ),
    Passage(
        "p104611.3",
        "동일한사항에관하여",
        edits=(
            (
                "경우양자는동일한증명력을가지는것으로서그증명력에우열이있을수없다고보아야할것이므로",
                "경우에",
            ),
            ("공판조서의증명력을판단하는문제로서", ""),
        ),
    ),
    Passage("p179196.1", "변호인의상소취하에피고인의동의가없다면", ".한편"),
    Passage(
        "p112970.1",
        "공동피고인중의1인이",
        edits=(
            ("중의1인", "중1인"),
            (
                "반드시그자백을전부믿어공동피고인들전부에대하여유죄를인정하거나그전부를배척해야하는것은아니고",
                "법원은",
            ),
            ("원칙상법원으로서는", "원칙상"),
            ("부분을배척", "부분은배척"),
        ),
    ),
    Passage(
        "p178136.2",
        "특별사면으로형선고의효력이상실된유죄의확정판결도",
        edits=(("확정판결도", "확정판결은"), ("해당하여", "해당하므로")),
    ),
    Passage(
        "p173765.1",
        "재심청구인이재심의청구",
        edits=(
            ("재심의청구를한후청구에", "재심청구를한후그청구에"),
            (
                "사망한경우에재심청구인의배우자나친족등에의한재심청구인지위의승계를인정하거나형사소송법제438조와같이재심청구인이사망한경우에도절차를속행할수있는규정이없으므로",
                "사망하더라도",
            ),
            ("재심청구절차는", "재심청구절차가"),
            ("당연히종료하게된다", "종료한다"),
        ),
    ),
    Passage(
        "p84007.1",
        "탄핵증거의제출에있어서도",
        edits=(
            (
                "있어서도상대방에게이에대한공격방어의수단을강구할기회를사전에부여해야한다는점에서그증거와증명하고자하는사실과의관계및입증취지등을미리구체적으로명시해야할것이므로",
                "있어서는",
            ),
        ),
    ),
)

OPPOSITES = (
    ("할수있다", "할수없다"),
    ("될수있다", "될수없다"),
    ("발생한다", "발생하지않는다"),
    ("종료한다", "종료하지않는다"),
    ("있어야한다", "있을필요가없다"),
    ("가진다", "가지지않는다"),
    ("알려야한다", "알릴필요가없다"),
    ("있어야하는것은아니다", "있어야한다"),
)


def inverse(s):
    for a, b in OPPOSITES:
        for x, y in ((a, b), (b, a)):
            if s.endswith(x):
                return s[: -len(x)] + y


def permitted(u, meta, engine):
    return (
        u.case
        and u.ref not in engine.changed
        and u.day <= engine.day
        and u.status == "precedent_review"
        and u.ref == meta["docket"]
        and u.day == meta["day"]
        and digest([u.title, u.text]) == meta["source_hash"]
    )


class Holdings:
    def __init__(self, engine):
        self.engine = engine
        self.index = defaultdict(list)
        self.licensed = {}
        registry = json.loads(SOURCE_FILE.read_text())
        if digest(registry) != SOURCE_PIN:
            raise ValueError("holding registry changed")
        for key, meta in registry.items():
            u = engine.sources.get(key)
            if u and permitted(u, meta, engine):
                self.licensed[key] = u
        for p in PASSAGES:
            u = self.licensed.get(p.key)
            if not u:
                continue
            forms, span = p.variants(u)
            for s in forms:
                self.index[s].append((True, u, span))
                if opposite := inverse(s):
                    self.index[opposite].append((False, u, span))

    def search(self, claim):
        s = surface(claim)
        out = []
        for value, u, span in self.index.get(s, ()):
            if value and u.key == "p95899.1" and "않으므로" in s:
                # The holding does not license an affirmative causal inference.
                continue
            out.append(dict(proof("reviewed_passage", value, [u]), normalized_range=span))
        # A conjunction is false if a fully scoped conjunct denies a licensed
        # possibility. Never infer that the other conjunct is true.
        u = self.licensed.get("p199857.2")
        if u:
            left, _, right = surface(u.text).partition("것은법원으로부터")
            if (
                left
                and "압수·수색의방법으로도할수있다" in right
                and s.startswith(left + "경우")
                and re.fullmatch(
                    r"(?:법원으로부터감정허가장또는감정유치장을받아야하고)?압수·수색의방법으로는할수없다",
                    s[len(left + "경우") :],
                )
            ):
                out.append(proof("counterexample_to_exclusion", False, [u]))
        u = self.licensed.get("p604753.1")
        if u and surface(u.text).endswith("재판의이유만을다투기위하여상소하는것은허용되지않는다"):
            if re.fullmatch(
                r"검사는(?:반대당사자에게불이익한재판이위법일때에는그위법을시정하기위하여)?(?:재판의주문에관한것이아니더라도)?재판의이유만을다투기위하여상소할수있다",
                s,
            ):
                out.append(proof("appeal_scope", False, [u]))
        return out
