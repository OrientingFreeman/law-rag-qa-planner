"""288. Separate opening a procedure from preserving an existing evidentiary effect."""

import re
from .cases286_evidence import complete
from .cases286_events import clean
from .cases286_scope import expand
from .compound_tree import Formula, atom, leaves
from .exam_live import digest

# A manually reviewed secondary proposition, not a court holding. Use the end
# of the course year as a conservative cutoff, not a fabricated publication day.
COURSE = "https://www.kocw.net/home/search/kemView.do?kemId=1039493"
SLIDE = "https://contents.kocw.or.kr/KOCW/document/2014/mmu/parkjusang/12.pdf#page=15"
SCOPE = "제1심 관할사건 (항소심, 상고심 X)"
INTRO = (
    "286-2.0",
    "공판정에서공소사실에대하여자백한경우에는법원은그공소사실에한하여간이공판절차",
)
CARRY = ("364.3", "제1심법원에서증거로할수있었던증거는항소법원에서도증거로할수있다")
EXTEND = (
    ("370.0", "본장에특별한규정이없으면항소의심판에준용"),
    ("399.0", "본장에특별한규정이없으면상고의심판에준용"),
)


def note():
    return dict(
        id="kocw.1039493.12.7",
        day="2014-12-31",
        source=SLIDE,
        course=COURSE,
        hash=digest([COURSE, SLIDE, "간이공판절차의 요건", SCOPE]),
        kind="secondary",
        scope="initial_order_only",
        date_basis="course_year_end",
    )


def stage(book, q, *, allow_note=True):
    if q.day != book.day or q.context or q.hold or q.goal or q.topic:
        return [], dict(stop="scope")
    text = clean(q.text).removesuffix(".")
    m = re.fullmatch(
        r"제1심(?:법원)?에서(?:간이공판절차에따라)?증거로할수있었던증거는항소(?:법원|심)에서도증거로할수(있다|없다)",
        text,
    )
    if m:
        paths = complete(
            q,
            "continued_evidence",
            Formula(atom("available")),
            [("available", m[1] == "있다", [book.law(*CARRY)])],
            effect="carry",
        )
        return paths, dict(stop="proved" if paths else "authority", effect="carry")
    formula = expand(q.text)
    if not formula:
        return [], dict(stop="parse")
    opening = book.law(*INTRO)
    facts = []
    missing = []
    for k in sorted(set(leaves(formula.result))):
        first = k in ("single", "panel")
        sources = [opening]
        if not first:
            # A chain of general cross-references cannot establish applicability.
            # Require unchanged provisions from the course cutoff as well.
            n = note()
            if not allow_note or book.day < n["day"]:
                missing.append(k)
                continue
            sources = [n, book.law(*INTRO, since=n["day"])]
            for key, pat in EXTEND[: 1 if k == "appeal" else 2]:
                sources.append(book.law(key, pat, since=n["day"]))
        if not all(sources):
            missing.append(k)
        else:
            facts.append((k, first, sources))
    paths = complete(
        q,
        "stage_scope",
        formula,
        facts,
        effect="open",
        basis="secondary_and_statute" if any(not f[1] for f in facts) else "statute",
    )
    return paths, dict(
        stop="proved" if paths else "unproved_scope", effect="open", missing=missing
    )
