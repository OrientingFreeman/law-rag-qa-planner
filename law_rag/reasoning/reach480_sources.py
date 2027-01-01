"""478. Bind appellate scope and remedy to separate, dated sources."""

from .match366_frame import digest
from .bind474_burden import provisions
from .reach480_order import holding, order, NO, BLOCK
from .reach480_dismissal import dismissal

SEVERED = "28ebf0ba8ec2d0f14d4320f67ded274b0ecc3fe8c703e48fb338c518e5ac52a2"
PART = {
    "cpa.342.1": "상소는재판의일부에대하여할수있다",
    "cpa.342.2": "일부에대한상소는그일부와불가분의관계에있는부분에대하여도효력이미친다",
}
DECISION = {
    "cpa.402.0": "법원의결정에대하여불복이있으면항고를할수있다.단,이법률에특별한규정이있는경우에는예외로한다"
}

# Reviewed projections of art. 33(1),(5), rewritten 2009-11-02.
# This table is deliberately not a copy of the whole special statute.
SOURCE = "https://www.law.go.kr/LSW/lsInfoP.do?efYd=20100503&lsiSeq=98002"
START = "2010-05-03"
THROUGH = "2020-12-31"
AWARD = {
    "transfer": ("33.1", "유죄판결상소", "피고사건과함께", "이심된다"),
    "independent": (
        "33.5",
        "피고인",
        "유죄판결에상소없음",
        "배상명령만",
        "상소제기기간",
        "즉시항고",
    ),
    "later": ("33.5", "즉시항고후", "상소권자의적법한상소", "취하된것으로본다"),
}


def compensation(idx, x):
    if not START <= idx.book.day <= THROUGH or x.action not in AWARD:
        return "outside_edition", None, ()
    rule = AWARD[x.action]
    data = dict(id="expedition." + rule[0], day=START, source=SOURCE, rule=rule)
    extra = ()
    if x.action == "independent":
        # A specific statutory instance suffices to disprove a blanket denial
        # of access. A stated ordinary appeal is not an alias of 즉시항고.
        if x.basis not in (("상소",), ("즉시항고",)):
            return NO
        extra = provisions(idx, DECISION)
        if not extra:
            return BLOCK
        data.update(qualification=AWARD["later"], requested=x.basis[0])
        sign = x.value == "yes"
    else:
        sign = x.value == rule[-1]
    return "article_33", sign, (dict(data, hash=digest(data)), *extra)


def partial(idx, hits, x):
    laws = provisions(idx, PART)
    if not laws:
        return BLOCK
    if x.subject == "part":
        return "part_permission", x.value == "yes", laws
    if x.action not in ("review", "sentence", "reverse") or x.basis[1:3] != (
        "검사만",
        "무죄부분",
    ):
        return NO
    lines = {
        6: (
            "판결주문이수개일때",
            "분리확정되므로",
            "검사만이무죄부분",
            "무죄부분만을파기하여야한다",
        )
    }
    if x.action != "reverse":
        if x.basis[3:] != ("유죄부분확정",):
            return BLOCK
        # Read both paragraphs together. The latter expressly rejects a joint
        # sentence. No narcotics elements or penalty are being decided here.
        lines[7] = ("유죄부분은확정되고", "무죄부분만을심리·판단하여야한다")
        lines[8] = (
            "유죄로확정된부분까지다시심리",
            "무죄부분과함께형을선고",
            "심리의범위에관한법리를오해",
        )
    for h in hits:
        d = idx.book.tl.docs.get(h.key)
        if not d or d["ref"] != "2010도10985":
            continue
        refs = holding(
            idx,
            h,
            x,
            SEVERED,
            1,
            lines,
            "파기범위(=무죄부분)",
            "항소심에계속된사건은무죄판결부분에대한공소뿐",
        )
        if not refs:
            return BLOCK
        rule = {"review": "exclude", "sentence": "separate", "reverse": "무죄부분만"}[
            x.action
        ]
        return "severed_" + x.action, x.value == rule, (*refs, *laws)
    return NO


def support(idx, x, hits, generic):
    if x.subject == "award":
        row = compensation(idx, x)
    elif x.subject == "part":
        row = partial(idx, hits, x)
    elif x.subject == "dismissal" and x.action == "remedy":
        row = dismissal(idx, hits, x)
    elif generic:
        row = ("review_disabled", None, ())
    elif x.subject == "order":
        row = order(idx, hits, x)
    elif x.subject == "dismissal":
        row = dismissal(idx, hits, x)
    elif x.subject == "severed":
        row = partial(idx, hits, x)
    else:
        row = NO
    return [row]
