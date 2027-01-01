"""424. Narrow application adapter. Never use a recital of lower-court facts alone."""

import re
from .auto298_text import paragraphs, NEXT_LIMIT
from .ratio396_read import contested
from .ratio396_spans import numbered
from .link402_cite import verify
from .link402_quote import constitution
from .match366_frame import surface, digest

DOCUMENT = r"(신분증|여권|면허증)"
TITLE = re.compile(
    r"위조"
    + DOCUMENT
    + r"의현존이동\1의제시행사사실의자백에대한보강증거능력유무\(적극\)"
)
PRINCIPLE = (
    r"자백에대한보강증거는피고인의임의적인자백사실이가공적인것이아니고진실하다고인정될정도의증거이면"
    r"직접증거이거나간접증거이거나보강증거능력이있다할것이고,반드시그증거만으로객관적구성요건에해당하는"
    r"사실을인정할수있는정도의것임을요하는것[이은]아니라할것"
)
APPLICATION = (
    r"위조" + DOCUMENT + r"을제시행사한사실을자백하고있고,?위제시행사한\1이현존한다면"
    r"그자백이임의성이?없는것이아닌한위\1은피고인의위자백사실의진실성을인정할간접증거[가는]된다고보아야"
)
HOLDING = re.compile(PRINCIPLE + "이므로,피고인이" + APPLICATION + "한다")
REASON = re.compile(
    PRINCIPLE
    + "인바,원심판시와같이공판정에이르기까지피고인의이사건"
    + APPLICATION
    + r"함에도불구하고원심이그현존사실만으로는위제시하였다는증거로삼을수없다하여무죄를선고한것은"
    r"필경보강증거의법리를오해한것으로보지않을수없으므로논지는이유있다"
)


def anchor(doc, description):
    parts = paragraphs(doc)
    found = []
    for i, p in enumerate(parts):
        raw = doc["body"][p.start : p.end]
        if digest(raw) != p.fingerprint:
            raise ValueError("changed reason span")
        s = surface(raw)
        if NEXT_LIMIT.search(s):
            return
        m = REASON.fullmatch(s)
        if m and m[1] == description:
            found.append((i, p))
    if len(found) != 1:
        return
    pos, part = found[0]
    # Do not silently truncate a subsequent limitation or contrary disposition.
    tail = [surface(doc["body"][p.start : p.end]) for p in parts[pos + 1 :]]
    if (
        len(tail) not in (1, 2)
        or not tail[0].startswith("따라서원심판결중무죄부분을파기환송하기로")
        or (len(tail) == 2 and not tail[1].startswith("대법관"))
    ):
        return
    return part


def inspect(idx, h, leaf):
    if h.lane == "law":
        return "law_alone", ()
    doc = idx.book.tl.docs.get(h.key)
    if not doc or contested(doc, idx, h.key):
        return "review", ()
    fields = numbered(doc, h)
    if not fields or not fields["summary"]:
        return "sections", ()
    issue = surface(fields["issue"].raw)
    title = TITLE.fullmatch(issue)
    if not title or "위조" + title[1] != leaf.item:
        if issue.startswith(
            leaf.item
            + "의현존이동"
            + leaf.item[2:]
            + "의제시행사사실의자백에대한보강증거능력"
        ):
            return "restriction", ()
        return "unrelated", ()
    note = HOLDING.fullmatch(surface(fields["summary"].raw))
    part = anchor(doc, title[1])
    if not note or note[1] != title[1] or not part:
        return "restriction", ()
    cites = fields["articles"].raw
    if surface(cites) != "형사소송법제310조":
        return "restriction", ()
    state, refs = verify(idx, cites, doc["day"], constitution)
    if not refs:
        return state, ()
    unit = dict(
        id=h.key,
        day=doc["day"],
        ref=doc["ref"],
        hash=part.fingerprint,
        span=[part.start, part.end],
        document=digest(doc),
        sections={k: v.stamp for k, v in fields.items()},
        condition="voluntary_confession",
        effect="potential_indirect_support",
        item=leaf.item,
    )
    return "corroboration", (unit, *refs)
