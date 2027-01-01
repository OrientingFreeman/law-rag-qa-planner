"""353. Require an explicit principle, a consistent issue and a continuous statute."""

import re
from .span348_index import Index as Prior
from .span348_forms import Reading
from .link334_statute import text
from .auto298_text import paragraphs, NEXT_LIMIT
from .exam_precedent_sources import OPINION
from .scope338_logic import conjunction
from .exam_live import digest
from .passage_continuity import continuous


def inclusion(raw, issue, book, day):
    """Resolve a part of a named record to the same numbered item as its parent."""
    m = re.fullmatch(
        r"(?P<owner>다른피고인에대한형사사건의)(?P<whole>공판조서)는"
        r"(?P<law>형사소송법제315조제3호에정한서류로서당연히증거능력이있)는바"
        r"(?:\(대법원[0-9.선고도판결,등]+참조\))?,(?P=whole)중일부인"
        r"(?P<part>[가-힣]{2,12}조서)역시(?P=law)다고보아야할것이다",
        raw,
    )
    if not m:
        return
    subject = m["owner"] + m["whole"] + "중일부인" + m["part"]
    if issue.count(subject + "의증거능력유무(적극)") != 1:
        return
    row = book.current["rows"].get("cpa.315.0", {})
    item = re.fullmatch(
        r"다음에게기한서류는증거로할수있다\.1\..+?2\..+?3\.([가-힣]+)",
        text(row.get("text", "")),
    )
    if not item or row.get("transition"):
        return
    # The third item can survive a change to another item. Bind both
    # the scope history and the exact item in the current paragraph.
    law = continuous(book.history, "315.0:3", day, book.day)
    if not law or law["hash"] != digest(row["text"]):
        return
    law.update(binding=digest(item[1]), compact_span=item.span(1))
    stems = tuple(
        subject + "는" + v + "에"
        for v in ("‘" + item[1] + "’", "형사소송법제315조제3호의서류")
    )
    return (
        Reading(
            "record_item_binding",
            ("part_of_record", "express_item"),
            tuple(x + "해당한다" for x in stems),
            tuple(x + "해당하지않는다" for x in stems),
            (),
        ),
        law,
    )


def restriction(raw, issue, book, day):
    """Retain the 'alone' qualification and the attempt rather than completed conduct."""
    m = re.fullmatch(
        r"나아가,신체구속을당한피의자또는피고인이범한것으로의심받고있는범죄행위에해당변호인이관련되어있다는등의사유에기하여"
        r"그변호인의변호활동을광범위하게규제하는변호인의제척(?:\(除斥\))?과같은제도를두고있지아니한우리법제아래에서는,"
        r"변호인의접견교통의상대방인(?P<actor>신체구속을당한사람)이그변호인을"
        r"(?P<attempt>자신의범죄행위에공범으로가담시키려고하였다는)등의사정만으로"
        r"그변호인의(?P=actor)과의(?P<act>접견교통을금지하는)것이정당화될수는없다",
        raw,
    )
    if not m or not issue.endswith("그변호인과의접견교통을금지할수있는지여부(소극)"):
        return
    if book.current["rows"].get("cpa.34.0", {}).get("transition"):
        return
    law = book.law("34.0", "신체구속을당한피고인또는피의자와접견하고", since=day)
    if not law:
        return
    stems = []
    for person, agent, contact in (
        (m["actor"] + "이그", "", "신체구속을당한사람과그변호인의"),
        ("구속피의자가", "수사기관이", "그변호인의구속피의자와의"),
    ):
        stem = person + "변호인을" + m["attempt"] + "사정만으로"
        for comma in (",", ""):
            stems.append(stem + comma + agent + contact + m["act"] + "것은정당화될수")
    return (
        Reading(
            "insufficient_ground",
            ("custody", "attempt_alone"),
            tuple(x + "없다" for x in stems),
            tuple(x + "있다" for x in stems),
            (),
        ),
        law,
    )


def support(index, key, reader):
    book = index.book
    doc = index.supplement.docs.get(key)
    if (
        not doc
        or doc["day"] > book.day
        or doc["summary"].strip()
        or doc["ref"] in index.supplement.held
        or key in book.alerts
        or OPINION.search(doc["issue"])
    ):
        return
    ps = paragraphs(doc)
    matches = []
    for i, p in enumerate(ps):
        if p.kind != "principle" or (
            i + 1 < len(ps) and NEXT_LIMIT.search(ps[i + 1].text)
        ):
            continue
        raw = doc["body"][p.start : p.end]
        if digest(raw) != p.fingerprint:
            raise ValueError("changed source")
        result = reader(text(raw), text(doc["issue"]), book, doc["day"])
        if result:
            reading, law = result
            unit = dict(
                id=key,
                day=doc["day"],
                ref=doc["ref"],
                document=digest(doc),
                hash=p.fingerprint,
                span=[p.start, p.end],
                issue=digest(doc["issue"]),
            )
            matches.append((reading, unit, law))
    if len(matches) == 1:
        return matches[0]


class Matcher(Prior):
    def additions(self, q):
        self.find(q)
        if q.hold or q.goal or q.context or q.topic:
            return
        claim = text(q.text)
        if "조서" in claim:
            reader = inclusion
        elif "접견교통" in claim:
            reader = restriction
        else:
            return
        for key in self.candidates[q][1]:
            match = support(self, key, reader)
            if not match:
                continue
            reading, unit, law = match
            sign = reading.sign(claim)
            if sign is None:
                continue
            path = conjunction(
                q,
                reading.method,
                [
                    (reading.premises[0], True, [unit]),
                    (reading.premises[1], True, [unit, law]),
                    ("claimed_effect", sign, [unit, law]),
                ],
            )
            if path:
                yield path, reading

    def match(self, q):
        return super().match(q) + [p for p, _ in self.additions(q)]
