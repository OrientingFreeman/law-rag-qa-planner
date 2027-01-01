"""454. Separate generic comparisons from explicitly bounded court applications."""

import re
from .guard456_logic import read, compare
from .guard456_history import timeline_fields, validate_refs
from .match366_frame import surface, digest
from .ratio396_read import contested
from .ratio396_spans import numbered
from .scope450_reasons import passage
from .route372_scope import statute
from .syntax322_index import usable

NO = ("different_issue", None, ())
BLOCK = ("restriction", None, ())
SENTENCE = "검사가양형에관한의견진술을하지않은것이판결에영향을미친법률위반이있는경우에해당하는지여부"
FUNDS = "회사의대표이사가회사자금을빼돌려횡령한다음그중일부를배임증재에공여한사안에서"
OMISSION = "검사가양형에관한의견진술을하지않았다하더라도이로써판결에영향을미친법률위반이있는경우에해당한다고할수없고"
DISTINCT = "서로범의및행위의태양과보호법익을달리하는별개의행위"
FINAL = "위횡령의점에대하여약식명령이확정되었다고하더라도"


def scenario(x):
    facts = tuple((g[0], g[1]) for g in x.guards)
    if (
        x.action == "class"
        and x.body == "판결에영향을미친법률위반에"
        and len(facts) == 1
    ):
        mode, t = facts[0]
        if mode == "ordinary" and re.fullmatch(
            r"최종변론시(?:에)?검사가양형에관한(?:의견을진술|의견진술을)하지(?:않았다면|않은경우)",
            t,
        ):
            return "opportunity"
    if (
        x.action == "scope"
        and x.body in ("그기판력은배임증재의범죄사실에도", "그기판력은배임증재의점에도")
        and len(facts) == 3
    ):
        if (
            facts[0]
            == ("sequence", "회사의대표이사가업무상보관하던회사자금을빼돌려횡령한다음")
            and facts[1][0] == "ordinary"
            and re.fullmatch(
                r"그중일부를더많은납품계약을체결할수있도록(?:도와달라는|해달라는)취지의청탁과함께배임증재에공여한경우",
                facts[1][1],
            )
            and facts[2] == ("ordinary", "업무상횡령에대한약식명령이확정된경우")
        ):
            return "separate_acts"


def fact_pattern(kind, issue, note, refs):
    if kind == "opportunity" and issue.startswith(SENTENCE):
        if (
            issue != SENTENCE + "(소극)및검사의구형에법원이구속되는지여부(소극)"
            or refs != "형사소송법제302조,제383조제1호"
            or note
            != OMISSION
            + ",검사의구형은양형에관한의견진술에불과하여법원이그의견에구속된다고할수없다"
        ):
            return False

        def accepts(s):
            return bool(
                re.fullmatch(
                    r"원심제[0-9]+회공판기일에서작성된공판조서를보면,그기일에원심재판장은피고인신문과증거조사가종료되었음을선언한후검사에게의견진술의기회를주었음이명백한바,이러한경우"
                    + OMISSION
                    + r"\(대법원[0-9.선고도판결]+참조\)"
                    + re.escape(note[len(OMISSION) :]),
                    s,
                )
            )

        return accepts
    if kind == "separate_acts" and issue.startswith(FUNDS):
        if (
            issue
            != FUNDS
            + ",위횡령의범행과배임증재의범행은서로별개의행위라고보아횡령의점에대해확정된약식명령의기판력이배임증재의점에는미치지않는다고본원심판결을수긍한사례"
            or refs != "형법제37조,형사소송법제298조,제326조제1호"
            or note
            != "회사의대표이사가업무상보관하던회사자금을빼돌려횡령한다음그중일부를더많은장비납품등의계약을체결할수있도록해달라는취지의묵시적청탁과함께배임증재에공여한사안에서,위횡령의범행과배임증재의범행은"
            + DISTINCT
            + "라고보아,"
            + FINAL
            + "그기판력이배임증재의점에는미치지아니한다고본원심판결을수긍한사례"
        ):
            return False
        return lambda s: bool(
            re.fullmatch(
                r"그렇다면,위법리에비추어피고인\d*의위횡령의범행과이사건배임증재의범행은"
                + DISTINCT
                + "라고할것이므로"
                + FINAL
                + ",그기판력이이사건배임증재의점에는미치지아니한다고할것이다",
                s,
            )
        )


def same(f, x):
    if not f:
        return
    for y in f.effects:
        if compare(x, y) == ("same_conditions", True):
            return True


def check(idx, h, x, scoped):
    if h.lane == "law":
        pair = statute(idx, h.key)
        if not pair or not usable(pair[0]):
            return NO
        if digest(pair[0]["text"]) != h.stamp:
            raise ValueError("changed law")
        f = read(pair[0]["text"])
        if not f or f.kind != "ordered":
            return NO
        method, sign = compare(x, f.effects[0])
        return (
            method,
            sign,
            (dict(pair[1], condition=digest(x.guards)),) if sign is not None else (),
        )
    d = idx.book.tl.docs.get(h.key)
    if not d or contested(d, idx, h.key):
        return "review", None, ()
    timeline = x.action in ("prior_dismissal", "later_only_single")
    if timeline and not scoped:
        return NO
    fields = timeline_fields(d, h) if timeline else numbered(d, h)
    if not fields or not fields["summary"]:
        return "sections", None, ()
    issue, note, refs = (
        surface(fields[t].raw) for t in ("issue", "summary", "articles")
    )
    if timeline:
        if not same(read(note), x):
            return NO

        def match(s):
            m = re.fullmatch(r"([^()]+)\(당원[0-9.선고도판결;]+참조\)", s)
            return m and same(read(m[1]), x)

        method, sign = "temporal", True
        refs = "형사소송법제326조제1호"
    elif (
        scoped
        and (kind := scenario(x))
        and (accept := fact_pattern(kind, issue, note, refs)) is not None
    ):
        if not accept:
            return BLOCK
        if not x.positive:
            return "narrower_facts", None, ()
        method, sign, match = kind, False, accept
    else:
        f = read(note)
        if not f or f.kind != "ordered" or re.search("사례|한정|예외|적극|소극", issue):
            return NO
        method, sign = compare(x, f.effects[0])
        if sign is None:
            return method, None, ()
        match = lambda s: s == note
    u = passage(h, d, fields, x.action, match)
    if not u:
        return BLOCK
    status, units = validate_refs(idx, refs, d["day"])
    if not units:
        return status, None, ()
    return (
        method,
        sign,
        (dict(u, condition=digest(x.guards), limit=method, citation=refs), *units),
    )
