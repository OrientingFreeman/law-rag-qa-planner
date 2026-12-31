"""331. Confirm the entire holding in a second channel, down to the final effect."""

import re
from .auto298_graph import ADVERSE, references
from .auto298_text import paragraphs, NEXT_LIMIT, APPLICATION
from .align304_sections import restore, references_for
from .align304_match import statute
from .exam_precedent_sources import OPINION
from .exam_live import digest
from .syntax322_korean import compact
from .syntax322_scope import outside

# Only the source may carry a recital, and its citations must equal the
# independently parsed complete reference list for this numbered holding.
RECITAL = re.compile(r"^(형사소송법제[\d조의항제,]+)및그입법목적등을종합하여보면,")
VETO = re.compile(
    "주장한다|주장에|상고이유|다만|반대의견|별개의견|한사례|소수의견|다수의견|결론은|이사건|[;?!]|다[.]"
)
ACTIONS = "심판|판단|송달|통지|선고|제출|심리|심사|신청|교부|지정|청구"


def surface(text):
    s = compact(text).replace("「형사소송법」", "형사소송법")
    if not outside(s) or VETO.search(s) or APPLICATION.search(s):
        return ""
    # Do not edit quoted language or accept a partially quoted string.
    if any(c in s for c in "'\""):
        return ""
    masked = outside(s)
    edits = []
    for pattern, repl in (
        (r"할수없는것이고,", "할수없고,"),
        (rf"({ACTIONS})[을를]하여야한다$", r"\1하여야한다"),
        (r"한경우에는,", "한경우,"),
        (r"(제\d+항)및(?=제\d+항에서)", r"\1,"),
    ):
        for m in re.finditer(pattern, masked):
            edits.append((m.start(), m.end(), m.expand(repl)))
    for a, b, repl in sorted(edits, reverse=True):
        s = s[:a] + repl + s[b:]
    return s if len(s) >= 20 and s.endswith("다") else ""


def reason(raw, kind, recital):
    s = compact(raw)
    if kind == "principle":
        return surface(s)
    if kind == "application":
        # A general rule followed by an application to the lower court.
        # Restrict the break to this explicit grammatical boundary.
        m = re.fullmatch(r"(?:그러나|한편)?(.{20,}하여야)하는것인바,원심의[^.]+", s)
        if m and not re.search(
            "다만|예외|제외|한정|달리|불구|아니하나|그러나", s[m.end(1) :]
        ):
            return surface(m[1] + "한다")
    if recital and kind == "dependent":
        lead = "이러한형사소송법의규정및그입법목적등을종합하여보면,"
        if s.startswith(lead):
            s = s[len(lead) :]
            if s.count("증거능력") == 1:
                s = s.replace("므로그증거능력을", "므로증거능력을")
            return surface(s)
    return ""


def license_item(book, graph, key, doc, item, target):
    raw = compact(item.raw)
    intro = RECITAL.match(raw)
    if intro:
        cited = references(references_for(doc["articles"], item.number), 0)
        if not cited or references(intro[1], 0) != cited:
            return
        raw = raw[intro.end() :]
    if surface(raw) != target:
        return
    state, units = statute(book, doc, item.number, raw)
    if state != "accepted":
        return
    parts = paragraphs(doc)
    hits = []
    for i, part in enumerate(parts):
        span = doc["body"][part.start : part.end]
        if reason(span, part.kind, bool(intro)) != target:
            continue
        if i + 1 < len(parts) and NEXT_LIMIT.search(compact(parts[i + 1].text)):
            return
        hits.append(part)
    if len(hits) != 1:
        return
    p = hits[0]
    return [
        dict(
            id=key,
            day=doc["day"],
            hash=p.fingerprint,
            document=digest(doc),
            span=[p.start, p.end],
            section=item.stamp,
            recital=digest(intro[1]) if intro else None,
            citations=graph.incoming.get(key, ()),
        ),
        *units,
    ]


def corroborate(book, graph, key, target):
    doc = book.tl.docs[key]
    if (
        not target
        or graph.book is not book
        or doc["day"] > book.day
        or doc["ref"] in book.tl.held
        or key in book.alerts
        or OPINION.search(doc["summary"])
        or any(k in ADVERSE for k, _ in graph.incoming.get(key, ()))
    ):
        return
    layout = restore(doc["summary"])
    if len(layout.items) > 1 and not all(item.number for item in layout.items):
        return
    paths = [
        units
        for item in layout.items
        if (units := license_item(book, graph, key, doc, item, target))
    ]
    if len(paths) == 1:
        return paths[0]
