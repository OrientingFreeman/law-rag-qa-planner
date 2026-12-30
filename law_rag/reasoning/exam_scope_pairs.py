"""Compare complete predicates and narrowly attested propositions with no option context."""

import re
from .exam_modality import standard, predicate
from .exam_scoped_semantics import canonical
from .exam_doctrine import DANGER, FACT

# Use only a bounded legal subject and an unambiguous passive construction.
ROLE = r"(?:법원|검사|피고인|변호인|재판장|판사|사법경찰관)"
OBJECT = r"(?:신청|기록|서류|조서|증거|청구|영장)"
ACTION = r"(?:제출|발부|작성|기각|채택|인용|접수|선정)"
ACTIVE = re.compile(rf"({ROLE})[은는이가]({OBJECT})[을를]({ACTION})한다")
PASSIVE = re.compile(rf"({OBJECT})[은는이가]({ROLE})에의하여({ACTION})된다")
RISK = re.compile(
    "않을수|아니할수|아닐수|다만|이경우|그경우|주장|아니라|한하여|하여도|다음각|단서|불구하고|오직|에만|[.?!]"
)
ALWAYS = re.compile("반드시|항상|예외없이|언제나|모든|어떠한")
ENDS = (
    ("적용된다", "적용되지않는다"),
    ("해당한다", "해당하지않는다"),
    ("효력이있다", "효력이없다"),
    ("인정된다", "인정되지않는다"),
    ("필요하다", "필요하지않다"),
    ("기속된다", "기속되지않는다"),
)


def clean(t):
    return re.sub(r"「([가-힣]+법)」", r"\1", standard(t)).replace("포괄1죄", "포괄일죄")


def predicate_pair(source, claim):
    a, b = clean(source), clean(claim)
    if (
        not a
        or not b
        or min(len(a), len(b)) < 6
        or any(DANGER.search(x) or FACT.search(x) for x in (a, b))
    ):
        return None
    if a == b:
        return True
    for x, y in ((a, b), (b, a)):
        m, n = ACTIVE.fullmatch(x), PASSIVE.fullmatch(y)
        if m and n and (m[1], m[2], m[3]) == (n[2], n[1], n[3]):
            return True
    if any(RISK.search(x) for x in (a, b)):
        return None
    if ALWAYS.search(a) or ALWAYS.search(b):
        return None
    a, b = canonical(a), canonical(b)
    if a == b:
        return True
    left, right = predicate(a), predicate(b)
    if left.mode and right.mode and left.body == right.body:
        return left.compare(right)
    for yes, no in ENDS:
        for x, y in ((a, b), (b, a)):
            if (
                x.endswith(yes)
                and y.endswith(no)
                and len(x) > len(yes) + 3
                and x[: -len(yes)] == y[: -len(no)]
            ):
                return False
    return None


def pair(method, value, *anchors):
    return method, value, anchors


def definition(s, t, units):
    m = re.fullmatch(
        r'형사소송법제(\d+)조제(\d+)항본문은"([^"]+)"고규정하고있는바여기서(.{2,28})다함은(.{3,100}의미하고)(.{3,140}말한다)',
        s,
    )
    if not m:
        return
    k = f"cpa.{m[1]}.{m[2]}"
    u = units.get(k)
    if not u or not (clean(u.text) + ".").startswith(m[3]) or m[4] not in m[3]:
        return
    n = re.fullmatch(r"형사소송법제(\d+)조제(\d+)항(?:\(([^)]+)\))?의['‘]([^’']+)['’][은는](.+)", t)
    if not n or n[1] != m[1] or n[2] != m[2] or n[4] != m[4] or (n[3] and n[3] != clean(u.title)):
        return
    if n[5] in {m[5] + m[6], m[5] + "여기서" + m[6]}:
        return pair("quoted_definition", True, k)


def project(p, claim, units):
    """No projection may apply outside its exact source clause and complete claim pattern."""
    s, t = clean(p["fragment"]), clean(claim)
    kind = p["kind"]
    if kind == "whole":
        v = predicate_pair(s, t)
        if v is not None:
            return pair("whole_relation", v)
    if kind == "definition":
        return definition(s, t, units)
    if kind == "requirement":
        m = re.fullmatch(
            r"(.{5,60})으로하며(.{2,20})인(.{2,12})에있어서도(.{8,80})를요구하고있는점", s
        )
        if not m:
            return
        prefix = m[1] + "으로하는" + m[2] + "로서의" + m[3] + "에있어서는" + m[4] + "를"
        for effect, v in (("필요로한다", True), ("필요로하지않는다", False)):
            if t == prefix + effect:
                return pair("required_element", v)
    if kind == "nonapplication":
        m = re.fullmatch(
            r"(.{8,160}제출되는[가-힣]{2,10})[은는]그서류의.{8,240}이에대하여는형사소송법제(\d+)조의(\d+)에서정한(.{2,18})이적용될여지가없다",
            s,
        )
        if not m:
            return
        k = f"cpa.{m[2]}-{m[3]}.0"
        prefix = m[1] + "에대하여는형사소송법제" + m[2] + "조의" + m[3] + "에따른" + m[4] + "이"
        if k in units and t in (prefix + "적용된다", prefix + "적용되지않는다"):
            return pair("nonapplication", t.endswith("적용되지않는다"), k)
    if kind == "classification":
        m = re.fullmatch(
            r"(.{3,35})이요증사실인경우에는(.{2,15})이나(.{3,35})가요증사실인경우에는(.{2,15})이지\2가아니다",
            s,
        )
        if not m:
            return
        intro = "타인의진술을내용으로하는진술이" + m[2] + "인지여부는요증사실과의관계에서정해지므로"
        if not clean(units[p["unit"]].text).startswith(
            intro.replace("인지여부", "인지").replace(
                "과의관계에서정해지므로", "과관계에서정하여지는데"
            )
        ):
            return
        prefix = intro + "요증사실이" + m[1] + "이아니라" + m[3] + "인경우에도" + m[2] + "에"
        if t in (prefix + "해당한다", prefix + "해당하지않는다"):
            return pair("object_of_proof", t.endswith("해당하지않는다"))
    if kind == "consequence":
        m = re.fullmatch("(.{10,60})하지않았다하더라도이로써(.{10,90})해당한다고할수없고", s)
        if m:
            for end, v in (("해당한다고할수없다", True), ("해당한다", False)):
                if t == m[1] + "하지않은경우이는" + m[2] + end:
                    return pair("single_consequence", v)
