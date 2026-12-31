"""Extract material elements from the authority first. Similarity never creates a rule."""

from dataclasses import dataclass, asdict
import re
from .ratio_sections import sections, readings, bind, reasons, verify
from .exam_live import digest
from .exam_doctrine import BACK, DANGER, FACT
from .logic_modal import modal


@dataclass(frozen=True)
class Frame:
    issue: str
    elements: tuple
    positive: bool

    def __post_init__(self):
        if (
            not self.elements
            or len(dict(self.elements)) != len(self.elements)
            or not all(v for _, v in self.elements)
            or type(self.positive) != bool
        ):
            raise ValueError("incomplete frame")

    def trace(self):
        return {k: digest(v) for k, v in self.elements}


def frame(issue, positive, **elements):
    return Frame(issue, tuple(sorted(elements.items())), positive)


@dataclass(frozen=True)
class Rule:
    location: object
    target: str
    frame: Frame
    rationale: str

    def fingerprint(self):
        return digest(asdict(self))


# A complete terminal rule may be paraphrased only along registered grammatical axes.
# Keep the parent and its rationale in the source binding even when not queried.
NOTICE = re.compile(
    r"법원으로서는피고인이([가-힣]{2,12})인경우(?:그)?([가-힣·]+)등을확인한다음(권리보호를위하여필요하다고인정하는)때에는(?:형사소송법|법)제33조제3항의규정에의하여(피고인의명시적의사에반하지않는)범위안에서국선변호인을선정하여방어권을보장해줄필요가있다"
)
CHARGE = re.compile(
    r"특히(포괄적?일죄)에있어서는그일죄의일부를구성하는개개의행위에대하여구체적으로특정되지않더라도그전체범행의([가-힣·]{8,90})등을명시하면그로써범죄사실은특정된것으로(보아야한다|볼수없다)"
)
ADDON = re.compile(
    r"따라서원심이제1심판결에서정한형과동일한형을선고하면서제1심에서정한([가-힣]+)기간보다더긴([가-힣]+)명령을부가하는것은전체적·실질적으로피고인에게불리하게변경한것이므로피고인만이항소한경우에는허용되지않는다"
)
RETRIAL = re.compile(
    r"따라서원판결이선고한집행유예가(실효또는취소됨이없이)유예기간이(지난후)에새로운형을정한재심판결이선고되는경우에도(.+)재심판결의형이원판결의형보다(중하지않다면)불이익변경금지의원칙이나이익재심의원칙에반한다고볼수없다"
)
LIMIT = re.compile(
    "다만|특별한사정|제외|한하여|한정|불구하고|경우에만|경우에는|이경우|경우라도|아니면|조건으로|예외"
)


def typed(p):
    """Return the evidence anchor, operative CPA provision and complete conditions."""
    if "비추어법원으로서는" in p:
        prefix, _, tail = p.rpartition("비추어")
        m = NOTICE.fullmatch(tail)
        if (
            m
            and "국선변호인제도" in prefix
            and not LIMIT.search(prefix.replace("피고인이" + m[1] + "인경우에는", "", 1))
            and "피고인이" + m[1] + "인경우" in prefix
        ):
            yield tail, "cpa.33.3", frame(
                "counsel",
                True,
                actor="법원",
                person=m[1],
                inquiry=m[2],
                need=m[3],
                limit=m[4],
                action="국선변호인선정",
                force="duty",
            )
    last = p.rsplit(".", 1)[-1]
    if (m := CHARGE.fullmatch(last)) and "공소사실" in p and "심판의대상" in p and "방어" in p:
        yield p, "cpa.254.4", frame(
            "particulars",
            m[3] == "보아야한다",
            offence="포괄일죄",
            individual="특정되지않음",
            listing=m[2],
            scope="전체범행",
            action="명시",
        )
    if (
        (m := ADDON.fullmatch(last))
        and m[1] == m[2]
        and "불이익변경금지원칙" in p
        and "전체적·실질적" in p
        and "피고인만이항소한사건" in p
    ):
        yield p, "cpa.368.0", frame(
            "aggravation",
            True,
            actor="피고인만",
            phase="항소심",
            sentence="동일",
            order=m[1],
            duration="더긴",
            base="제1심",
        )
    if (m := RETRIAL.fullmatch(last)) and "제439조" in p and "원판결" in p:
        explanation = m[3]
        if (
            not LIMIT.search(explanation)
            and explanation.startswith("그유예기간경과로인하여")
            and explanation.endswith("그집행유예의법률적효과까지없어진다하더라도")
        ):
            yield last, "cpa.439.0", frame(
                "suspension",
                False,
                phase="재심",
                order="집행유예",
                unchanged=m[1],
                timing=m[2],
                comparison="중하지않음",
                base="원판결",
            )


def direct(text):
    if (
        not 24 <= len(text) <= 400
        or FACT.search(text)
        or BACK.search(text)
        or DANGER.search(text)
        or re.search(
            "사례|사안|[.]|판시|여부|원심|기록에|이유로|따라서|함에도|이므로|종전|각호|경우에도",
            text,
        )
    ):
        return
    force = modal(text)
    if force and not force.exceptions and all(g[0] == "if" for g in force.guards):
        return frame("modal", force.positive, action=force.stem, kind=force.family)


def compile_case(key, doc):
    if not doc["summary"] or "형사소송법" not in doc["articles"]:
        return
    body = reasons(doc)
    if not body:
        return
    for n, raw in sections(doc["summary"]):
        p = readings(raw)
        if len(p) > 2000 or not p.endswith("다") or DANGER.search(p):
            continue
        rules = list(typed(p))
        # No arbitrary bridge to one of several possible authorities.
        single = re.fullmatch(r"형사소송법제(\d+)조(?:제(\d+)항)?", readings(doc["articles"]))
        if single and (simple := direct(p)):
            rules.append((p, f"cpa.{single[1]}.{single[2] or '0'}", simple))
        for anchor, target, f in rules:
            # In a general conditional about the lower court, the role is material.
            # It is not a finding about the particular lower court judgment.
            checked = p
            if f.issue == "aggravation":
                checked = p.replace("따라서원심이제1심판결에서정한형과동일한형을", "", 1)
            if FACT.search(checked):
                continue
            _, a, para = target.split(".")
            if not re.search("제" + a + r"조(?!의\d)", readings(doc["articles"])):
                continue
            item = bind(key, doc, n, p, anchor, body)
            if item:
                yield Rule(item, target, f, digest(p[: -len(anchor)]))


def verify_rule(rule, doc):
    trace = verify(rule.location, doc)
    if rule not in compile_case(rule.location.source, doc):
        raise ValueError("unbound interpretation")
    return dict(trace, rule=rule.fingerprint(), rationale=rule.rationale)
