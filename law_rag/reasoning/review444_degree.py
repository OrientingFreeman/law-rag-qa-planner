"""441. Distinguish a lower bound from an express sufficiency holding."""

import re
from .effect438_forms import surface
from .effect438_reasons import check
from .ratio396_read import contested
from .ratio396_spans import numbered
from .auto298_text import paragraphs, NEXT_LIMIT
from .link402_cite import verify
from .link402_quote import constitution
from .match366_frame import digest

STANDARD = (
    "어떤증거에의하여어떤범죄사실을인정하였는가를알아볼정도로증거의중요부분을표시"
)
NOTE = re.compile(
    "판결이유에서밝힐증거의요지는제목만표시하여서는안되나"
    + STANDARD
    + "(?:만)?하면된다"
)
REASON = re.compile(
    r'그러나,유죄판결에서밝혀야될이유로서의"증거의요지"는필요한증거의제목만을표시하여서는안되나그렇다고어느증거의어느부분에의하여범죄사실을인정하였냐하는이유설명까지를할필요는없으며,다만'
    + STANDARD
    + r"하면된다함이당원의판례\([0-9.선고형상판결]+\)이므로,원심이인용한제1심판결이유중증거의요지를보면그적시증거중판시사실에부합또는조응하는부분이라고명시하고있어증거설시로서부족함이있다고보기어렵고,거기에소론위법이없다\.」논지는이유없다"
)


def assess(idx, h, x):
    prior = check(idx, h, "evidence_summary", x)
    if prior[0] != "other" or x.action != "sufficient":
        return prior
    d = idx.book.tl.docs[h.key]
    fields = numbered(d, h)
    if (
        contested(d, idx, h.key)
        or surface(fields["issue"].raw) != "판결이유에밝힐증거요지의설시정도"
    ):
        return prior
    if surface(fields["articles"].raw) != "형사소송법제323조" or not NOTE.fullmatch(
        surface(fields["summary"].raw)
    ):
        return "restriction", None, ()
    parts = paragraphs(d)
    matches = [
        i
        for i, p in enumerate(parts)
        if REASON.fullmatch(surface(d["body"][p.start : p.end]))
    ]
    if len(matches) != 1:
        return "restriction", None, ()
    i = matches[0]
    p = parts[i]
    if i + 1 < len(parts) and NEXT_LIMIT.search(surface(parts[i + 1].text)):
        return "restriction", None, ()
    if digest(d["body"][p.start : p.end]) != p.fingerprint:
        raise ValueError("changed passage")
    status, units = verify(idx, fields["articles"].raw, d["day"], constitution)
    if not units:
        return "sufficiency_" + status, None, ()
    u = dict(
        id=h.key,
        day=d["day"],
        ref=d["ref"],
        hash=p.fingerprint,
        span=[p.start, p.end],
        document=digest(d),
        sections={k: v.stamp for k, v in fields.items()},
        action=x.action,
        limit="express_sufficiency",
    )
    return "express_sufficiency", x.positive, (u, *units)
