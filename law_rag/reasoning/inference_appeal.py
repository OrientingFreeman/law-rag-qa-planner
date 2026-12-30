"""Procedural classification followed by an independent statutory remedy check."""

import re
from .doctrine_frames import extract, readings, verify
from .doctrine_lineage import bench
from .exam_live import digest

# Ordinary appeal, immediate appeal and reappeal are different actions.
CLASS = "판결전의소송절차"
LABEL = r"(?:(?:「형사소송법」|형사소송법)제(\d+)조의)?"
DECISION = r"([가-힣]{3,60}결정)은"
GROUND = r"(?:이|그)결정에대하여즉시항고를할수있는근거가없는이상"
APPEAL = r"(?:(?:이|그)결정에대하여는)?항고(?:도|를)할수(있다|없다)"
DENIED = re.compile(LABEL + DECISION + CLASS + r"(?:에관한결정)?이므로" + GROUND + APPEAL)
HEARING = re.compile(
    DECISION
    + CLASS
    + r"에관한결정(이므로|이아니므로)(?:이|그)결정에대하여불복이있을때에는"
    + APPEAL
)
HOLDING = re.compile(
    DECISION
    + r"(?:형사소송법제403조가규정하는)?"
    + CLASS
    + r"(?:에관한결정)?(이므로|에해당하는것이아니므로)(.+)"
)
EXCLUDE = re.compile("구금|보석|압수|환부|감정|유치|재항고|또는|경우|다만|특별|관할")
PROCEDURE = ("cpa.403.1", "cpa.403.2")


def continuous(history, unit, issued):
    """Retain *all* same-day editions. A single differing snapshot vetoes the join."""
    before = [v["day"] for v in history if v["day"] <= issued]
    if not before:
        return
    chain = [v for v in history if v["day"] >= max(before)]
    for version in chain:
        row = version["rows"].get(unit.key)
        if not row or row.get("caution") or readings(row["text"]) != readings(unit.text):
            return
    return digest([(v["id"], v["day"], v["rows"][unit.key]) for v in chain])


class Remedies:
    def __init__(self, timeline, laws, history):
        self.time = timeline
        self.laws = laws
        self.history = [v for v in history if v["day"] <= timeline.day]
        self.sources = []
        self.omissions = []
        for key, d in sorted(timeline.docs.items()):
            if d["ref"] in timeline.held or bench(d) == "plenary":
                continue
            refs = readings(d["articles"])
            if "형사소송법제417조" in refs and "준항고" in d["summary"]:
                group = list(extract(key, d))
                if (
                    len(group) == 3
                    and all(x.unit == group[0].unit for x in group)
                    and group[0].unit == ".".join(x.text for x in group)
                ):
                    self.omissions.append((key, group))
            if "형사소송법" not in refs or "제403조" not in refs:
                continue
            for x in extract(key, d):
                if x.standalone and (m := HOLDING.fullmatch(x.text)) and not EXCLUDE.search(m[1]):
                    self.sources.append((x, m.groups()))

    def prove(self, text):
        s = readings(text)
        regular = DENIED.fullmatch(s)
        available = HEARING.fullmatch(s)
        if not regular and not available:
            return []
        results = []
        for x, (subject, direction, tail) in self.sources:
            keys = list(PROCEDURE)
            document = self.time.docs[x.source]
            parts = []
            if regular:
                article, item, effect = regular.groups()
                if (
                    item != subject
                    or direction != "이므로"
                    or not re.fullmatch(
                        GROUND + r"(?:(?:그|이)결정에대하여는)?(?:재)?항고(?:도|를)할수없다", tail
                    )
                ):
                    continue
                if article:
                    heading = "cpa." + article + ".title"
                    if f"제{article}조" not in readings(document["articles"]):
                        continue
                    # Only link an article name. No eligibility or item in the earlier text is inferred.
                    start = max((v["day"] for v in self.history if v["day"] <= x.day), default=None)
                    if not start:
                        continue
                    named = [
                        (
                            v["id"],
                            v["day"],
                            {
                                row["title"]
                                for k, row in v["rows"].items()
                                if k.startswith("cpa." + article + ".")
                            },
                        )
                        for v in self.history
                        if v["day"] >= start
                    ]
                    if not named or len(named[0][2]) != 1:
                        continue
                    title = next(iter(named[0][2]))
                    if (
                        not title
                        or any(t != {title} for _, _, t in named)
                        or not item.startswith(readings(title))
                    ):
                        continue
                    parts.append(
                        dict(
                            id=heading,
                            hash=digest(title),
                            day=named[-1][1],
                            kind="heading",
                            source=named[-1][0],
                            binding=digest([(k, d, title) for k, d, _ in named]),
                        )
                    )
                verdict = effect == "없다"
                atoms = [True, verdict]
            else:
                item, premise, effect = available.groups()
                if item != subject or direction != "에해당하는것이아니므로":
                    continue
                if not re.fullmatch(
                    r"이결정에대하여불복이있을때에는같은법제402조에의한항고를할수있다고보아야할것이다",
                    tail,
                ):
                    continue
                keys.append("cpa.402.0")
                atoms = [premise == "이아니므로", effect == "있다"]
            if any(k not in self.laws for k in keys):
                continue
            if (
                readings(self.laws[keys[0]].text)
                != "법원의관할또는판결전의소송절차에관한결정에대하여는특히즉시항고를할수있는경우외에는항고를하지못한다"
            ):
                continue
            if (
                readings(self.laws[keys[1]].text)
                != "전항의규정은구금보석압수나압수물의환부에관한결정또는감정하기위한피고인의유치에관한결정에적용하지않는다"
            ):
                continue
            if (
                available
                and readings(self.laws[keys[2]].text)
                != "법원의결정에대하여불복이있으면항고를할수있다.단이법률에특별한규정이있는경우에는예외로한다"
            ):
                continue
            checks = [continuous(self.history, self.laws[k], x.day) for k in keys]
            if not all(checks):
                continue
            trace = [verify(x, document), *parts, *(self.laws[k].trace() for k in keys)]
            results.append(
                dict(
                    method="decision_then_remedy",
                    truth=all(atoms),
                    atoms=atoms,
                    query=digest(text),
                    ids=[p["id"] for p in trace],
                    trace=trace,
                    hashes=[p["hash"] for p in trace],
                    editions=checks,
                    subject=digest(subject),
                    depth=2,
                )
            )
        return results


# Resolve a refusal to act separately from an objection to the later disposition.
OMISSION = re.compile(
    r"(검사가(?:압수·수색|압수|수색)영장의청구(?:등강제처분을위한조치)?를취하지)(?:않은|아니한)것(?:그자체)?에대하여(고소인|고발인)은준항고로(?:써)?불복할수(없다|있다)"
)
COUNSEL = "과제243조의2에따른변호인의참여등에관한처분"


def seizure_scope(text):
    # The addition is removable solely at the two noun-list boundaries. No change
    # to the actor, seizure term or remedy can pass this comparison.
    return (
        readings(text)
        .replace("환부에관한처분" + COUNSEL + "에대하여", "환부에관한처분에대하여")
        .replace("그처분" + COUNSEL + "의취소", "그처분의취소")
    )


def omission(archive, text):
    m = OMISSION.fullmatch(readings(text))
    law = archive.laws.get("cpa.417.0")
    if not m or not law:
        return []
    scope = seizure_scope(law.text)
    if not scope.startswith(
        "검사또는사법경찰관의구금압수또는압수물의환부에관한처분에대하여불복이있으면"
    ):
        return []
    results = []
    for key, items in archive.omissions:
        first, second, last = items
        if not (
            "고소인또는고발인" in first.text
            and m[2] in first.text
            and "조치를취하도록요구하거나신청할수있는권리를가진다고할수없고" in first.text
            and "법률상의지위가직접적으로어떤영향을받는다고도할수없다" in first.text
        ):
            continue
        before, sep, after = second.text.partition("별론으로하고")
        if not sep or "그불기소처분에대하여" not in before or "재정신청" not in before:
            continue
        if not re.fullmatch(
            re.escape(m[1])
            + r"아니한것그자체를형사소송법제417조소정의‘압수에관한처분’으로보아이에대하여준항고로써불복할수없다",
            after,
        ):
            continue
        if "재기수사명령" not in last.text or not last.text.endswith("달리볼것은아니다"):
            continue
        start = max((v["day"] for v in archive.history if v["day"] <= first.day), default=None)
        if not start:
            continue
        chain = [
            (v["id"], v["day"], v["rows"].get(law.key))
            for v in archive.history
            if v["day"] >= start
        ]
        if any(
            not row or row.get("caution") or seizure_scope(row["text"]) != scope
            for _, _, row in chain
        ):
            continue
        trace = [verify(x, archive.time.docs[key]) for x in items] + [law.trace()]
        results.append(
            dict(
                method="omission_and_standing",
                truth=m[3] == "없다",
                depth=2,
                trace=trace,
                ids=[t["id"] for t in trace],
                hashes=[t["hash"] for t in trace],
                query=digest(text),
                applicant=m[2],
                distinct_disposition=digest(before),
                omission=digest(after),
                editions=digest(chain),
                scope=digest(scope),
            )
        )
    return results
