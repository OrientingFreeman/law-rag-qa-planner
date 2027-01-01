"""460. Narrow projections for proof only, never a full equivalence of statutes."""

from .link402_cite import verify
from .link402_quote import constitution
from .ratio396_laws import operative
from .match366_frame import digest

OFFENSE = "공연히사실을적시하여사람의명예를훼손한자는2년이하의징역이나금고또는"
PRE = "1만5천환이하의벌금에처한다."
POST = "500만원이하의벌금에처한다."
OLD_HOME = "사람의주거,간수하는저택,건조물이나선박또는점유하는방실에침입한자는3년이하의징역또는"
NEW_HOME = "사람의주거,관리하는건조물,선박이나항공기또는점유하는방실에침입한자는3년이하의징역또는"
SPOUSE = "전항의죄는배우자의고소가있어야논한다.단"
LIMIT = "배우자가간통을종용또는유서한때에는고소할수없다."


def expected(day, code):
    old = day < "1996-07-01"
    if code == "319.1":
        return (OLD_HOME if old else NEW_HOME) + (PRE if old else POST)
    if code == "307.1":
        return OFFENSE + (PRE if old else POST)
    if code == "241.2":
        return SPOUSE + ("," if day >= "2005-07-29" else "") + LIMIT
    if code == "307.0":
        return "사실의인정은증거에의하여야한다."
    raise ValueError("unknown projection")


def projection(idx, code, since):
    end = idx.book.day
    if since > end or (code == "241.2" and end >= "2015-02-26"):
        return
    family = "cpa" if code == "307.0" else "criminal"
    editions = [v for v in idx.laws.get(family, ()) if v.day <= end]
    start = max((v.day for v in editions if v.day <= since), default=None)
    if not start:
        return
    records = []
    for v in sorted(editions, key=lambda v: (v.day, v.source)):
        if v.day < start:
            continue
        key = "307.1" if family == "cpa" and v.day >= "2007-12-21" else code
        r = v.rows.get(key)
        if (
            v.law != family
            or v.partial
            or not r
            or any(r.get(t) for t in ("transition", "caution", "items"))
            or operative(r["text"]) != expected(v.day, code)
        ):
            return
        if family == "cpa" and ("307.0" if key == "307.1" else "307.1") in v.rows:
            return
        records.append((v.day, v.source, key, digest(r["text"])))
    day, source, key, checksum = records[-1]
    if family == "cpa":
        current = idx.book.current["rows"].get("cpa." + key)
        if not current or digest(current["text"]) != checksum:
            return
    return dict(
        id=family + "." + key,
        day=day,
        source=source,
        hash=checksum,
        history=digest(records),
        since=since,
        projection=code,
    )


# Only the named subject and the matching, reviewed article list invoke these.
LINKS = {
    "public_interest": ("형법제310조,형사소송법제310조의2", "307.1", "1995-12-28"),
    "observed_absence": ("형사소송법제310조,형법제241조제1항", "241.2", None),
    "motive_only": ("형사소송법제310조,형법제319조제2항", "319.1", None),
    "formula_inputs": ("형사소송법제323조제1항", "307.0", None),
    "charge": ("형사소송법제308조", "307.0", None),
}


def references(idx, subject, raw, since):
    if subject not in LINKS:
        return verify(idx, raw, since, constitution)
    text, code, anchor = LINKS[subject]
    status, units = verify(idx, text, since, constitution)
    if not units:
        return status, ()
    u = projection(idx, code, anchor or since)
    if not u:
        return "continuity", ()
    return "verified", (*units, u)
