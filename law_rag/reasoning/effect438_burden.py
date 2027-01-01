"""436. Statements about proof levels never supply a missing party."""

import re
from .track432_parse import read as paired, Burden, sentence
from .effect438_forms import formula, surface
from .ratio396_read import contested
from .ratio396_spans import numbered, clauses
from .link402_cite import verify
from .link402_quote import constitution
from .match366_frame import digest

ROLE = r"(거증책임|입증책임|증명책임)"
SINGLE = re.compile(
    r"([가-힣·]{2,60})(에대한|에관한)" + ROLE + r"[은는이가](검사|피고인)에게있다"
)


def read(raw):
    f = paired(raw)
    if f and f.kind == "proof_burden":
        return f
    m = SINGLE.fullmatch(surface(raw))
    if m and not re.search("다만|경우|제외|만약|한하여|불구|아니|없이|또는", m[1]):
        return formula("allocation", Burden(m[1] + m[2] + "입증", m[3], m[4]))


def alternatives(x):
    # Keep the factual premise even in searches for the opposite conclusion.
    if x.role == "standard":
        return {
            x.subject + "은" + term + "증명의대상이다": x.value == term
            for term in ("자유로운", "엄격한")
        }
    out = {}
    for role in ("거증책임", "증명책임", "입증책임"):
        for prefix in (
            x.subject + "의",
            (
                x.subject.removesuffix("입증")
                if x.subject.endswith(("에대한입증", "에관한입증"))
                else x.subject + "의"
            ),
        ):
            for particle in ("은", "이"):
                s = prefix + role + particle + x.value + "에게"
                out[s + "있다"] = True
                out[s + "없다"] = False
    return out


def queries(x):
    result = {sentence(x)}
    if x.role == "standard":
        result.update(alternatives(x))
        if "위드마크" in x.subject:
            result.add("위드마크공식을사용하여주취정도를계산함에있어그전제사실")
        if "몰수" in x.subject:
            result.add("몰수추징의사유가엄격한증명을요하는지여부")
    else:
        result.update(s for s in alternatives(x) if "책임은" in s)
    return sorted(result)


def check(idx, h, x):
    if h.lane == "law":
        return "law_only", None, ()
    d = idx.book.tl.docs.get(h.key)
    if not d or contested(d, idx, h.key):
        return "review", None, ()
    fields = numbered(d, h)
    if not fields or not fields["summary"]:
        return "sections", None, ()
    issue = surface(fields["issue"].raw)
    s = surface(fields["summary"].raw)
    v = alternatives(x).get(s)
    if v is None:
        return "different_subject_or_effect", None, ()
    if re.search("사례|한정|예외|적극|소극", issue):
        return "restriction", None, ()
    if x.subject.removesuffix("입증") not in issue:
        return "restriction", None, ()
    found = [p for p in clauses(d) if p.kind == "principle" and p.text == s]
    if len(found) != 1:
        return "restriction", None, ()
    state, refs = verify(idx, fields["articles"].raw, d["day"], constitution)
    if not refs:
        return state, None, ()
    (p,) = found
    u = dict(
        id=h.key,
        ref=d["ref"],
        day=d["day"],
        hash=p.raw_hash,
        document=digest(d),
        span=[p.start, p.end],
        sections={k: v.stamp for k, v in fields.items()},
        role=x.role,
    )
    return "holding", v, (u, *refs)
