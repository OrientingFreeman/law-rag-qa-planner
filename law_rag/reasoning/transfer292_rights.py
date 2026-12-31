"""291. Do not derive an election from waiver of an objection or from silence."""

from dataclasses import replace
import re
from .cases286_evidence import complete, source
from .compound_tree import Formula, atom
from .rules280_alignment import align
from .rules280_audit import Audit
from .rules280_concepts import compact
from .rules280_sources import CASES

CHECK = replace(
    CASES["notice"],
    markers=(
        "국민참여재판대상사건의공소제기가있으면",
        "서면등의방법으로반드시확인해야",
    ),
    holding="duty_to_ask",
)
DEFECT = replace(
    CASES["notice"],
    markers=("의사의확인절차를거치지아니한채", "중대한침해", "소송행위도무효"),
    holding="unlawful_ordinary_procedure",
)
EXCEPTION = replace(
    CASES["notice"],
    markers=("피고인이국민참여재판을원하지아니하거나", "배제결정", "예외적으로"),
    holding="exception_to_participation",
)
DIRECT = re.compile(
    r"국민참여재판대상사건의공소제기가있으면법원은피고인에게국민참여재판희망여부를(확인해야한다|확인할필요가없다)"
)
WAIVER = re.compile(r"상소의(포기|취하)는공판정에서구술로(할수있다|할수없다)")


def rights(book, q):
    if q.day != book.day or q.goal or q.topic or q.context or q.hold:
        return [], dict(stop="scope")
    s = compact(q.text)
    if m := DIRECT.fullmatch(s):
        key, value, sources = (
            "confirmation",
            m[1] == "확인해야한다",
            [source(book, CHECK)],
        )
    elif m := WAIVER.fullmatch(s):
        key, value, sources = (
            "oral_in_court",
            m[2] == "할수있다",
            [book.law("352.1", "상소의포기또는취하는서면.{0,22}공판정에서는구술로써")],
        )
    else:
        audit = Audit(q.key, "jury")
        f = align("jury", q.text, audit)
        if not f:
            return [], dict(stop="parse")
        obligations = {
            "defect": ("court", "eligible", "omission", "ordinary_trial"),
            "opportunity": ("appeal", "notice", "time", "deliberation"),
            "election": ("opt_out",),
            "objection": ("waiver",),
        }
        missing = {
            k: sorted(set(v) - set(f.facts))
            for k, v in obligations.items()
            if not set(v) <= set(f.facts)
        }
        specs = (EXCEPTION, CHECK, DEFECT, CASES["notice"], CASES["waiver"])
        sources = [source(book, x) for x in specs]
        info = dict(
            sequence=f.facts, missing=missing, checked=[t for t in sources if t]
        )
        if not all(sources):
            return [], dict(info, stop="authority")
        if missing:
            return [], dict(
                info,
                stop=(
                    "missing_election"
                    if set(missing) == {"election"}
                    else "incomplete_cure"
                ),
            )
        paths = complete(
            q,
            "jury_process",
            Formula(atom("cure")),
            [("cure", f.sign, sources)],
            sequence=f.facts,
            requirements=obligations,
        )
        return paths, dict(info, stop="proved" if paths else "authority")
    paths = complete(
        q,
        "appeal_form" if key == "oral_in_court" else "jury_process",
        Formula(atom(key)),
        [(key, value, sources)],
        effect=key,
    )
    return paths, dict(stop="proved" if paths else "authority")
