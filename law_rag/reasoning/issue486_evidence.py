"""483. Separate procedural foundation, prosecution evidence and penalty scope."""

from dataclasses import replace
from .match366_frame import digest, surface
from .link402_quote import constitution
from .link402_cite import verify
from .bind474_burden import check as charge, provisions
from .proof462_authority import check as reviewed
from .issue486_parse import OBJECTS, CHARGE
from .issue486_history import forfeiture
from .split468_sources import BLOCK, NO

SUBMIT = {
    "cpa.294.1": "검사,피고인또는변호인은서류나물건을증거로제출할수있고,증인·감정인·통역인또는번역인의신문을신청할수있다"
}
WRITING = {
    "cpa.313.1": "전2조의규정이외에피고인또는피고인이아닌자가작성한진술서나그진술을기재한서류로서그작성자또는진술자의자필이거나그서명또는날인이있는것은공판준비나공판기일에서의그작성자또는진술자의진술에의하여그성립의진정함이증명된때에는증거로할수있다.단,피고인의진술을기재한서류는공판준비또는공판기일에서의그작성자의진술에의하여그성립의진정함이증명되고그진술이특히신빙할수있는상태하에서행하여진때에한하여피고인의공판준비또는공판기일에서의진술에불구하고증거로할수있다"
}
# Act 14179 applies to new prosecutions. Only the shared handwritten
# statement predicate is used. Refuse case-specific or digital inquiries.
MEDIA = "(피고인또는피고인아닌자가작성하였거나진술한내용이포함된문자·사진·영상등의정보로서컴퓨터용디스크,그밖에이와비슷한정보저장매체에저장된것을포함한다.이하이조에서같다)"
AMENDED = {
    "cpa.313.1": WRITING["cpa.313.1"].replace(
        "있는것은공판", "있는것" + MEDIA + "은공판"
    )
}
PENAL = "형법제41조제9호,제48조제2항,제49조"


def doctrine(x, rule):
    # Reviewed secondary interpretations. They do not supply a missing
    # historical edition or assert a direct ruling on the question.
    method = x.action == "standard"
    page = "28646" if method else "28783"
    day = "2013-06-17" if method else "2013-07-01"
    data = dict(
        id="doctrine." + rule,
        day=day,
        source="https://www.lec.co.kr/news/articleView.html?idxno=" + page,
        classification=x.basis,
        action=x.action,
        rule=rule,
    )
    return dict(data, hash=digest(data))


def document(idx, x):
    if x.basis[:2] != ("admissibility", "검사"):
        return BLOCK
    expected = dict(SUBMIT)
    if x.subject == "authorship":
        # Preserve the statutory manner of establishing authenticity. This
        # says nothing about the truth of the writing or its trustworthiness.
        expected.update(AMENDED if idx.book.day >= "2016-05-29" else WRITING)
    elif x.subject != "document" or x.action != "bearer":
        return NO
    laws = provisions(idx, expected)
    if not laws:
        return BLOCK
    if x.action == "standard":
        rule, value = "procedural_foundation", "자유로운"
    else:
        rule, value = "proponent", x.basis[1]
    return rule, x.value == value, (*laws, doctrine(x, rule))


def inputs(idx, hits, x):
    # Identify the proffered scientific input from the court's reasoning
    # even when only the bearer is asked about. No standard fixes a bearer.
    standard = replace(x, action="standard", value="엄격한")
    matches = [reviewed(idx, h, standard, True) for h in hits]
    valid = [r for r in matches if r[2]]
    if len(valid) != 1 or valid[0][1] is not True or BLOCK in matches:
        return BLOCK
    u, *refs = valid[0][2]
    raw = idx.book.tl.docs[u["id"]]["body"][slice(*u["span"])]
    if "범죄구성요건사실의존부를알아내기위해" not in surface(raw):
        return BLOCK
    if x.action == "standard":
        return "input_standard", x.value == standard.value, (u, *refs)
    general = replace(x, subject="charge", query=CHARGE, basis=())
    cases = idx.sections.rank(CHARGE, frozenset())
    checks = [charge(idx, h, general) for h in cases]
    signs = {v for _, v, r in checks if r}
    if len(signs) != 1 or BLOCK in checks:
        return BLOCK
    evidence = tuple(t for _, _, r in checks for t in r)
    link = dict(u, action=x.action, scope="prosecution_inputs_only")
    return (
        "input_bearer",
        signs.pop(),
        (link, *refs, *evidence, doctrine(x, "charged_element")),
    )


def evidence(idx, hits, x, generic):
    if x.action not in ("standard", "bearer"):
        return [NO]
    if x.subject in OBJECTS and x.basis != OBJECTS[x.subject]:
        return [BLOCK]
    if not "2013-07-01" <= idx.book.day <= "2020-12-31":
        return [("outside_edition", None, ())]
    if x.subject in ("authorship", "document"):
        return [document(idx, x)]
    if generic:
        return [("review_disabled", None, ())]
    if x.subject == "formula_inputs":
        return [inputs(idx, hits, x)]
    if x.subject == "trust":
        return [reviewed(idx, h, x, True) for h in hits]
    if x.subject == "forfeiture":
        if x.action == "standard":
            return [forfeiture(idx, hits, x)]
        # General Criminal Act only. Forfeiture is listed as a penalty and
        # substitute collection is tied to its value. No special act presumed.
        _, laws = verify(idx, PENAL, idx.book.day, constitution)
        if not laws:
            return [BLOCK]
        return [
            ("penalty_scope", x.value == "검사", (*laws, doctrine(x, "penalty_scope")))
        ]
    return [NO]
