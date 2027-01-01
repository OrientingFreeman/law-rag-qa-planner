"""434. Read the appellate court's reasoning, including the advisory proviso."""

import re
from .effect438_forms import Effect, formula, surface
from .auto298_text import paragraphs, NEXT_LIMIT
from .ratio396_read import contested
from .ratio396_spans import numbered
from .link402_cite import verify
from .link402_quote import constitution
from .match366_frame import digest

RETRIAL = r"(?:항소법원|항소심)[이가]항소이유에포함되지(?:아니한|않은)사유를직권으로심리하여제1심판결을파기하고다시판결하는경우"
RECORD = re.compile(
    RETRIAL
    + r"(?:에는|에)?,?(?:피고인의)?항소이유에(?:관한|대한)판단을따로(?:설시|기재)(하여야한다|해야한다|할필요가없다)"
)
TIMELY = r"항소인(?:또는|이나)변호인이법정기간내에항소이유서를제출하였으나항소이유를특정하여구체적으로명시하지(?:아니한|않은)경우"
FILING = re.compile(
    TIMELY
    + r"(?:에는|에)?,?(?:법정)?기간내에항소이유서가제출되지(?:않은|아니한)것으로보아야하므로항소법원은결정으로항소를기각(하여야한다|해야한다|할수없다)"
)
A = "항소심이항소이유에포함되지아니한사유를직권으로심리하여제1심판결을파기하고다시판결하는경우"
B = "항소인이나변호인이법정기간내에항소이유서를제출하였으나항소이유를특정하여구체적으로명시하지아니한경우"


def read(raw):
    s = surface(raw)
    if m := RECORD.fullmatch(s):
        return formula(
            "retrial",
            Effect(
                A,
                "separate_reasons",
                m[1] != "할필요가없다",
                A + "항소이유에대한판단을따로설시",
            ),
        )
    if m := FILING.fullmatch(s):
        return formula(
            "brief",
            Effect(
                B,
                "deemed_absent",
                True,
                B + "항소이유서가법정의기간내에제출되지아니한것과같이보아",
            ),
            Effect(
                B,
                "dismiss_for_omission",
                m[1] != "할수없다",
                B + "결정으로항소를기각할수있는지여부",
            ),
        )
    # A minimum requirement does not itself establish a sufficiency claim.
    if m := re.fullmatch(
        r"증거의요지를(?:명시|기재)할때어느증거의어느부분에의하여범죄사실을인정하였(?:느)?냐하는이유까지설명할필요[가는](있|없)고,?어떤증거에의하여어떤범죄사실을인정하였는가를알수있을정도로증거의중요부분을표시(하면된다|하여야한다)",
        s,
    ):
        return formula(
            "evidence_summary",
            Effect(
                "증거의요지",
                "explain",
                m[1] == "있",
                "어느증거의어느부분에의하여범죄사실을인정",
            ),
            Effect(
                "증거의요지",
                "sufficient" if m[2] == "하면된다" else "minimum",
                True,
                "증거의중요부분을표시하여야",
            ),
        )


# Both the numbered summary and a complete original reason must instantiate
# the same rule. A sentence about a lower court's mistake cannot qualify.
APPEAL = re.compile(
    A
    + r"(?:에는|에있어서는),?항소인이들고있는항소이유의당부에관하여따로판단한바가없다고하더라도,?"
    r"항소심이자판을함에있어서이미항소이유의당부는판단되었다고보아야하므로,항소심이그판결에서피고인의항소이유에대한판단을따로설시하지않았다고하여위법이라고할수없다"
    r"(?:\(대법원[0-9도.,선고판결등]+참조\))?\.다만,형사소송법제369조의취지와법률심인대법원의적정한기능수행을고려할때,"
    r"항소심(?:이|으로서는)직권으로제1심판결을파기하는경우(?:라도|에도)주된항소이유에대한판단이필요하다고인정하는때에는이에대한판단을판결서에기재하여주는것이적절하다"
)
BRIEF = re.compile(
    r"(?:나아가직권으로살피건대,)?형사소송법제361조의4제1항은항소인이나변호인이같은법제361조의3제1항의기간내에항소이유서를제출하지아니한때에는"
    r"직권조사사유가있거나항소장에항소이유의기재가있는경우를제외하고결정으로항소를기각하여야한다고규정하고있으므로,"
    r"항소인이나변호인이항소이유서에항소이유를특정하여구체적으로명시하지아니하였다고하더라도항소이유서가법정의기간내에적법하게제출된경우에는"
    r"이를항소이유서가법정의기간내에제출되지아니한것과같이보아형사소송법제361조의4제1항에의하여결정으로항소를기각할수는없다(?:\(대법원[0-9.자모결정]+참조\))?"
)
SUMMARY = re.compile(
    r"(?:그러나)?형사소송법제323조제1항은형의선고를하는때에는판결이유에범죄될사실,증거의요지와법령의적용을명시하여야한다고규정하고있는바,"
    r"여기에서'증거의요지'는어느증거의어느부분에의하여범죄사실을인정하였냐하는이유설명까지할필요는없지만적어도어떤증거에의하여어떤범죄사실을인정하였는가를알아볼정도로증거의중요부분을표시하여야"
    r"(?:하고|하는것이고\(대법원[0-9.선고도판결등]+참조\)),피고인의자백이그피고인에게불이익한유일의증거인때에는이를유죄의증거로하지못하는것이므로,"
    r"[^.]{10,190}형사소송법제323조제1항을위반한위법을저지른것이라고아니할수없다"
)
RULES = {
    "evidence_summary": (
        r"판결이유에명시할것이요구되는'증거의요지'의설시정도및[^.]+적부\(소극\)",
        SUMMARY,
        "형사소송법제310조,제323조제1항,제396조",
        "형사소송법제310조,제323조제1항,제396조",
    ),
    "retrial": (
        r"항소심이직권으로제1심판결을파기하고다시판결하는경우,피고인의항소이유에관한판단을설시해야하는지여부",
        APPEAL,
        "형사소송법제364조",
        "형사소송법제364조,제369조",
    ),
    "brief": (
        TIMELY
        + r",형사소송법제361조의4제1항에의하여결정으로항소를기각할수있는지여부\(소극\)",
        BRIEF,
        "형사소송법제361조의4제1항",
        "형사소송법제361조의4제1항",
    ),
}


def check(idx, h, kind, x):
    if h.lane == "law":
        return "law_only", None, ()
    d = idx.book.tl.docs.get(h.key)
    if not d or contested(d, idx, h.key):
        return "review", None, ()
    fields = numbered(d, h)
    if not fields or not fields["summary"]:
        return "sections", None, ()
    if kind not in RULES:
        return "scope", None, ()
    title, rule, required, refs = RULES[kind]
    issue = surface(fields["issue"].raw)
    if (
        kind == "brief"
        and issue.endswith("(적극)")
        and re.fullmatch(title, issue[:-4] + "(소극)")
    ):
        return "restriction", None, ()
    if not re.fullmatch(title, issue):
        return "other", None, ()
    # A narrower ruling concerns a filing with only an abstract complaint.
    # Check the actual disposition and its dated references, but do not
    # generalize it to every deficient brief or treat it as contrary authority.
    if (
        kind == "brief"
        and surface(fields["articles"].raw).rstrip("/")
        == "형사소송법제361조의3제1항,제361조의4제1항"
    ):
        note = surface(fields["summary"].raw)
        narrow = "추상적으로제1심판결이부당하다고만기재함으로써"
        normalized = (
            note.replace(narrow, "")
            .replace("항소인또는변호인", "항소인이나변호인")
            .replace("그법제", "같은법제")
            .replace("있으므로항소인", "있으므로,항소인")
        )
        if note.count(narrow) != 1 or not BRIEF.fullmatch(normalized):
            return "restriction", None, ()
        confirmations = [
            p
            for p in paragraphs(d)
            if surface(d["body"][p.start : p.end]) == "그러나" + note + "고할것이다"
        ]
        if len(confirmations) != 1:
            return "restriction", None, ()
        state, units = verify(idx, fields["articles"].raw, d["day"], constitution)
        return "narrower_facts" if units else state, None, ()
    if surface(fields["articles"].raw) != required or not rule.fullmatch(
        surface(fields["summary"].raw)
    ):
        return "restriction", None, ()
    parts = paragraphs(d)
    matches = [p for p in parts if rule.fullmatch(surface(d["body"][p.start : p.end]))]
    if len(matches) != 1:
        return "restriction", None, ()
    (p,) = matches
    if digest(d["body"][p.start : p.end]) != p.fingerprint:
        raise ValueError("changed reason")
    next_pos = parts.index(p) + 1
    if next_pos < len(parts) and NEXT_LIMIT.search(surface(parts[next_pos].text)):
        return "restriction", None, ()
    state, units = verify(idx, refs, d["day"], constitution)
    if not units:
        return state, None, ()
    unit = dict(
        id=h.key,
        day=d["day"],
        ref=d["ref"],
        hash=p.fingerprint,
        span=[p.start, p.end],
        document=digest(d),
        sections={k: v.stamp for k, v in fields.items()},
        action=x.action,
        limit={
            "retrial": "separate_statement_not_adjudication",
            "brief": "timely_filing_given",
            "evidence_summary": "minimum_only",
        }[kind],
    )
    if x.action == "sufficient":
        return "minimum_only", None, ()
    if kind == "brief":
        unit["filing_history"] = period_history(idx, d["day"])
        if not unit["filing_history"]:
            return "continuity", None, ()
    return "judgment", x.positive == (x.action == "minimum"), (unit, *units)


def period_history(idx, since):
    # Filing on time is a premise. Never calculate timeliness across a change
    # in filing methods. Check the core and the only recognized addition.
    chain = [v for v in idx.laws.get("cpa", ()) if v.day <= idx.book.day]
    start = max((v.day for v in chain if v.day <= since), default=None)
    if not start:
        return
    base = "항소인또는변호인은전조의통지를받은날로부터20일이내에항소이유서를항소법원에제출하여야한다"
    seen = {}
    for v in chain:
        if v.day < start:
            continue
        row = v.rows.get("361-3.1")
        if (
            v.partial
            or not row
            or any(row.get(k) for k in ("transition", "caution", "items"))
        ):
            return
        raw = surface(row["text"])
        if (
            raw not in (base, base + ".이경우제344조를준용한다")
            or seen.setdefault(v.day, raw) != raw
        ):
            return
    return digest(sorted(seen.items()))
