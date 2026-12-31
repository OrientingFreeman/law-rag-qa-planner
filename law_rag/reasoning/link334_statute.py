"""332. Expand bounded statutory references while retaining all restrictions."""

import re
from .exam_live import digest
from .syntax322_korean import compact, ACTOR

NUMBER = re.compile(r"(?:^|\s)(\d+)[.]\s+")
BLOCK = re.compile(
    r"다만|각호|예외|제외|경과조치|한정|단서|준용|불구|삭제|동시에|전부|일괄|모두|다음중|[①-⑳;?!]|다[.]"
)
CROSS = re.compile(r"제\d+[조항호]|전항|전조|전호|같은법|위와같")
HEAD = re.compile(
    rf"(?P<left>{ACTOR}[은는][가-힣ㆍ,·]{{3,180}}에게)다음(?P<type>[가-힣]{{2,9}})(?P<right>의[가-힣ㆍ·]{{2,32}}[을를](?:요구|청구|신청)할수있다)"
)
DECISION = re.compile(
    rf"(?P<actor>{ACTOR}[은는])(?P<who>[가-힣,ㆍ]{{4,60}}[이가]합의하여)제(?P<a>\d+)조(?:의(?P<b>\d+))?제(?P<p>\d+)항의결정을(?P<verb>취소|변경|철회)할것을신청한때에는그결정을(?P=verb)하여야한다"
)
TARGET = re.compile(
    r"결정으로([가-힣]{2,16})[을를]지정하여(?:[가-힣]+등)?([가-힣]{2,12})에참여하게할수있다$"
)


def text(raw):
    return compact(raw).replace("·", "ㆍ").replace("․", "ㆍ")


def licensed(book, key):
    row = book.current["rows"].get(key)
    if (
        not row
        or row.get("caution")
        or row.get("transition")
        or not key.startswith("cpa.")
        or BLOCK.search(text(NUMBER.split(row["text"])[0]))
    ):
        return
    unit = book.law(key[4:], r".+")
    if unit and unit["hash"] == digest(row["text"]):
        return row, unit


def numbered(row):
    raw = row["text"]
    marks = list(NUMBER.finditer(raw))
    if (
        not row.get("items")
        or len(marks) < 2
        or [m[1] for m in marks] != [str(i + 1) for i in range(len(marks))]
    ):
        return
    head = text(raw[: marks[0].start()])
    m = HEAD.fullmatch(head)
    if not m or CROSS.search(head) or head.count("다음") != 1:
        return
    values = [
        text(raw[n.end() : marks[i + 1].start() if i + 1 < len(marks) else None])
        for i, n in enumerate(marks)
    ]
    if (
        any(BLOCK.search(v) for v in values)
        or not all(values)
        or len(set(values)) != len(values)
    ):
        return
    for i, value in enumerate(values):
        if (
            not value.endswith(m["type"])
            or value == m["type"]
            or CROSS.search(value)
            or not re.fullmatch("[가-힣ㆍ]+", value)
            or "다음" in value
        ):
            continue
        yield m["left"] + value + m["right"], dict(
            item=i + 1, head=digest(head), object=digest(value)
        )


def render(book, key):
    main = licensed(book, key)
    if not main:
        return
    row, unit = main
    if row.get("items"):
        for phrase, parts in numbered(row):
            yield phrase, "numbered_object", [unit], parts
        return
    m = DECISION.fullmatch(text(row["text"]))
    if not m:
        return
    article = m["a"] + ("-" + m["b"] if m["b"] else "")
    ref = "cpa." + article + "." + m["p"]
    linked = licensed(book, ref)
    if not linked or ref == key:
        return
    target, other = linked
    s = text(target["text"])
    t = TARGET.search(s)
    if (
        not t
        or target.get("items")
        or not s.startswith(m["actor"])
        or s.count("결정으로") != 1
        or CROSS.search(s)
        or text(target.get("title", "")) != t[1] + "의참여"
    ):
        return
    noun = t[1] + "의" + t[2] + "참여결정"
    condition = m["who"] + noun + "을" + m["verb"] + "할것을신청한때에는"
    effect = "그결정을" + m["verb"] + "하여야한다"
    for phrase in (m["actor"] + condition + effect, condition + m["actor"] + effect):
        yield phrase, "decision_reference", [unit, other], dict(
            reference=ref,
            name=digest(noun),
            condition=digest(condition),
            title=digest(target["title"]),
        )
