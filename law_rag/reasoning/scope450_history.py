"""446. A bounded backwards projection for CPA 323, isolated from other laws."""

from types import SimpleNamespace
from .cite310_laws import Edition
from .exam_live import digest
from .review444_degree import assess

SOURCE = "https://www.law.go.kr/lsRvsDocListP.do?gt=&lsId=001671"
# The complete amendments between the 1963 edition and l53850 leave
# both paragraphs untouched. These dates are effective dates.
DATES = (
    ("1963-12-17", 1500),
    ("1973-02-01", 2450),
    ("1973-12-20", 2653),
    ("1980-12-18", 3282),
)
ANCHOR = "2e8134630710617c5c738b180569d59c549f447248d5693161d1103dcbdf77e1"


def projected(idx, since):
    anchor = DATES[-1][0]
    versions = idx.laws.get("cpa", ())
    if not DATES[0][0] <= since < anchor <= idx.book.day:
        return
    # A newly imported earlier snapshot must be reviewed in its own right.
    if any(v.day < anchor for v in versions):
        return
    first = [v for v in versions if v.day == anchor]
    if (
        len(first) != 1
        or first[0].source != "l53850"
        or first[0].partial
        or first[0].law != "cpa"
    ):
        return
    rows = {k: r for k, r in first[0].rows.items() if k.startswith("323.")}
    if digest(rows) != ANCHOR:
        return
    back = [
        Edition("cpa", date, f"projected-323-{number}", rows)
        for date, number in DATES[:-1]
    ]
    # Only assess()'s literal citation to CPA 323 can use this private view.
    return SimpleNamespace(
        laws={"cpa": [*back, *versions]}, book=idx.book, supplement=idx.supplement
    )


def degree(idx, h, x):
    prior = assess(idx, h, x)
    if prior[0] != "sufficiency_continuity":
        return prior
    view = projected(idx, idx.book.tl.docs[h.key]["day"])
    if not view:
        return prior
    method, value, units = assess(view, h, x)
    if method != "express_sufficiency" or {u["id"] for u in units[1:]} != {
        "cpa.323.1",
        "cpa.323.2",
    }:
        return prior
    note = dict(source=SOURCE, editions=DATES, anchor=ANCHOR, scope="cpa.323")
    return "amendment_history", value, (dict(units[0], projection=note), *units[1:])
