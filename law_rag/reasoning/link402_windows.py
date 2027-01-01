"""400. Keep a paired time boundary distinct from the result in the case."""

import re
from .auto298_text import paragraphs, NEXT_LIMIT, DOCKET
from .ratio396_read import OPTIONAL
from .ratio396_spans import CITATION
from .match366_frame import surface

TIME = re.compile(
    r"간주의대상인(증거동의)는(증거조사)가완료되기전까지(철회|취소)또는(취소|철회)할수(있|없)으나"
    r"일단\2를완료한뒤에는\4또는\3가인정(되지아니하는|되는)점"
)
CONTEXT = re.compile(
    r"(?:그리고)?약식명령에불복하여정식재판을청구한피고인이정식재판절차의제1심에서"
    r"2회불출정하여(?:형사소송)?법제318조제2항에따른증거동의가간주된후증거조사를완료한이상,"
)
ACTION = re.compile(r"(?:차후|다음)공판기일에피고인이출석하여(증거동의)를(철회|취소)")
BEFORE = re.compile(r"(?:아직)?(증거조사)가완료되지(?:않았|아니하였)")
AFTER = re.compile(r"(?:이미)?(증거조사)가완료되었")


def pairs(text):
    head = CONTEXT.match(text)
    if not head:
        return
    m = TIME.match(text, head.end())
    if not m or m[3] == m[4] or (m[5] == "있") == (m[6] == "되는"):
        return
    tail = text[m.end() :]
    if (
        not tail.startswith(
            ",증거동의간주가피고인의진의와는관계없이이루어지는점등에비추어,"
        )
        or not tail.endswith(
            ("증거능력이상실되는것이아니다", "증거능력이상실되는것이아니라고할것이다")
        )
        or re.search("다만|제외|예외|한하여|면제|특별한사정", tail)
    ):
        return
    return (m[1], m[2], m[3], m[4]), m[5] == "있"


def time_match(leaf, key):
    if leaf.family != "permission" or len(leaf.guards) != 2:
        return
    (event, relation), (when, conditional) = leaf.guards
    if (
        relation != "even_if"
        or conditional != "hypothesis"
        or event
        not in (
            "피고인이불출석으로증거동의가의제된",
            "피고인이불출석으로증거동의가간주된",
        )
    ):
        return
    action = ACTION.fullmatch(leaf.body)
    if not action or action[1] != key[0] or action[2] not in key[2:]:
        return
    for pattern, before in ((BEFORE, True), (AFTER, False)):
        m = pattern.fullmatch(when)
        if m and m[1] == key[1]:
            return before


def dismissal(text):
    # Rejoin only a formulaic disposition immediately following a full holding.
    # A different continuation, a proviso or a dependent statement stays intact.
    raw = text.rsplit(".또한", 1)[-1].replace(
        "자수한이에대하여는", "자수한자에대하여는"
    )
    for cite in CITATION.finditer(raw):
        if not DOCKET.search(cite[0]):
            continue
        tail = raw[cite.end() :]
        if tail == ",이부분상고이유는받아들일수없다" and raw[: cite.start()].endswith(
            "없으므로"
        ):
            return raw[: cite.start()].removesuffix("으므로") + "다"
        if not tail:
            return raw[: cite.start()]
    return raw


def passage(doc, items, ids):
    if not items["summary"]:
        return
    issue = surface(items["issue"].raw)
    note = surface(items["summary"].raw)
    window = pairs(note)
    optional = OPTIONAL.fullmatch(dismissal(note))
    if (
        window
        and {"cpa.318.2", "cpa.365.1", "cpa.365.2", "cpa.458.2"} <= ids
        and issue.startswith("제1심에서증거동의간주후증거조사를완료한이상,")
        and issue.endswith("증거능력이상실되는지여부(소극)")
    ):
        check = lambda text: pairs(text) == window
        rule = ("consent_window", *window)
    elif (
        optional
        and {"criminal.52.1", "cpa.323.2"} <= ids
        and "자수감경주장" in issue
        and issue.endswith("여부(소극)" if optional[2] == "없" else "여부(적극)")
    ):
        check = lambda text: dismissal(text) == optional[0]
        rule = ("discretionary_omission", (optional[1],), optional[2] == "있")
    else:
        return
    parts = paragraphs(doc)
    found = []
    for i, p in enumerate(parts):
        if p.kind not in ("principle", "application"):
            continue
        if i + 1 < len(parts) and NEXT_LIMIT.search(surface(parts[i + 1].text)):
            continue
        if check(surface(doc["body"][p.start : p.end])):
            found.append((p.start, p.end))
    if len(found) == 1:
        return *rule, found[0]
