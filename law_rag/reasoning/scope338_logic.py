"""338. Bind both conjuncts and check each alternative under the same qualification."""

from dataclasses import asdict
import re
from .compound_tree import atom, both, Formula
from .compound_signed import Support, decide
from .meaning_norm import proof
from .integrated274_proof import validate
from .exam_live import digest
from .link334_statute import text
from .syntax322_korean import particle
from .scope338_links import paragraph, relations


def conjunction(q, method, parts):
    """Every leaf needs one independent truth determination, including after a false leaf."""
    scope = digest([q.text, q.day, method])
    formula = Formula(both(*(atom(k) for k, _, _ in parts)))
    supports = []
    units = {}
    for k, value, sources in parts:
        if not sources or type(value) != bool:
            return
        refs = {digest(u): u for u in sources}
        units.update(refs)
        supports.append(Support(k, value, tuple(refs), scope))
    d = decide(formula, scope, supports)
    if not d:
        return
    result = proof(
        q.text,
        method,
        d["truth"],
        list(units.values()),
        request=q.key,
        tree=asdict(formula),
        derivation=d,
    )
    validate(q, result)
    return result


def access(q, r):
    s = text(q.text)
    if not s.startswith(r.prefix):
        return
    tail = s[len(r.prefix) :]
    if r.kind == "list_limit" and tail == r.result:
        return proof(
            q.text,
            "defined_list_exception",
            True,
            r.units,
            request=q.key,
            restriction=digest(r.prefix),
            override=digest(tail),
        )
    if r.kind != "notice" or r.result != "서면":
        return
    if tail == "서면으로통지하여야한다":
        return proof(
            q.text,
            "mandatory_form",
            True,
            r.units,
            request=q.key,
            trigger=digest(r.prefix),
        )
    # The alternatives are advertised as independently sufficient ways to
    # discharge one duty. Writing is obligatory; speech ALONE cannot satisfy it.
    if tail in (
        "서면또는구두의방법으로통지하여야한다",
        "구두또는서면의방법으로통지하여야한다",
    ):
        return conjunction(
            q,
            "alternative_compliance",
            [
                ("written_suffices", True, r.units),
                ("oral_alone_suffices", False, r.units),
            ],
        )


# A general exception can restrict the scope of a statutory rule. It cannot
# supply a different trigger, remedy or actor or remove a statutory exception.
STAY = re.compile(
    r"([가-힣]{2,12})의(제기|신청)기간내와그\2가있는때에는([가-힣]+의[가-힣]+)(은|는)(정지|중단)된다"
)


def qualified(q, body, unit):
    m = STAY.fullmatch(body)
    if not m or re.search("않|없|아니|예외|제외|다만|제한|또는|만이|만은", body):
        return
    prefix = m[1] + "에있어서는다른특별한규정이없는한,"
    s = text(q.text)
    if not s.startswith(prefix):
        return
    target = s[len(prefix) :]
    alternate = body[: m.start(4)] + particle(m[3], "이", "가") + body[m.end(4) :]
    if target in (body, alternate):
        return proof(
            q.text,
            "restricted_scope",
            True,
            [unit],
            request=q.key,
            topic=digest(m[1]),
            restriction=digest(prefix),
            source_form=digest(body),
        )


# Read both express exceptions in the same article. An exception to a
# non-counting rule is used only in this binary inclusion/exclusion context.
FIRST = re.compile(
    r"기간의계산에관하여는[^.]+초일을산입하지아니한다[.]단,([가-힣]+)와([가-힣]+)의초일은(시간을계산함이없이1일로산정한다)"
)
LAST = re.compile(
    r"기간의말일이([가-힣]+또는[가-힣]+)에해당하는날은기간에산입하지아니한다[.]단,([가-힣]+)와([가-힣]+)의기간에관하여서는예외로한다"
)
PERIOD = re.compile(
    r"(?P<type>공소시효|형의시효|구속)기간을계산할때에는초일은시간을계산함이없이1일로산정(?P<first>하며|하지않으며),(?P=type)기간의말일이(?P<days>[가-힣]+또는[가-힣]+)에해당하는날인경우에도기간에산입(?P<last>한다|하지않는다)"
)


def period(q, book, article):
    m = PERIOD.fullmatch(text(q.text))
    if not m:
        return
    first = []
    last = []
    for k in sorted(book.current["rows"]):
        if not k.startswith(article + "."):
            continue
        item = paragraph(book, k)
        if not item:
            return
        raw, u = item
        if a := FIRST.fullmatch(raw):
            first.append((a, u))
        elif b := LAST.fullmatch(raw):
            last.append((b, u))
        elif re.search("초일|말일|예외|다만", raw):
            return
    if len(first) != 1 or len(last) != 1:
        return
    (a, left), (b, right) = first[0], last[0]
    if (a[1], a[2], b[2], b[3]) != ("시효", "구속기간", "시효", "구속") or m[
        "days"
    ] != b[1]:
        return
    return conjunction(
        q,
        "period_boundaries",
        [
            ("first_day", m["first"] == "하며", [left]),
            ("last_day", m["last"] == "한다", [right]),
        ],
    )


def statutory(q, book, hits):
    if q.day != book.day or q.context or q.goal or q.hold or q.topic:
        return
    s = text(q.text)
    articles = set()
    for key in hits:
        if key.startswith("cpa."):
            articles.add(key.rsplit(".", 1)[0])
            if "다른특별한규정이없는한" in s and (row := paragraph(book, key)):
                if p := qualified(q, *row):
                    yield p
    for article in sorted(articles):
        if "거부" in s:
            for r in relations(book, article):
                if p := access(q, r):
                    yield p
        if p := period(q, book, article):
            yield p
