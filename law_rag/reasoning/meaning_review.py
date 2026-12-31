"""Index by issue vocabulary only. Verify both court locations and legal continuity."""

from collections import defaultdict
from .meaning_patterns import echo, deadline, filing, single_ground, definition
from .meaning_scope import (
    parallel_limits,
    remedy,
    tender,
    prior_collection,
    indivisible,
    resubmission,
)
from .meaning_norm import proof, Unit, Norms, statutes
from .meaning_frame import parse
from .logic_tree import clean
from .exam_live import digest
from .ratio_sections import reasons, readings
from .ratio_review import challenge
from .doctrine_frames import locate

ROUTES = (
    ("상고심", indivisible),
    ("임의제출", resubmission),
    ("공소시효", parallel_limits),
    ("재심", remedy),
    ("무죄에관한자료", tender),
    ("지문채취", prior_collection),
    ("증인신청", echo),
    ("증거동의", echo),
    ("접견교통", single_ground),
    ("공소취소", deadline),
    ("항고이유서", filing),
    ("감청", definition),
)


def current(key, judgment, day, units, history, extra):
    unit = units.get(key)
    if not unit or unit.day > day or judgment > day:
        return
    if key.startswith("comm."):
        chain = [v for v in extra.values() if v["law"] == "000036" and v["day"] <= day]
        index = 0 if key == "comm.2.3" else 1
        if not any(v["day"] <= judgment for v in chain) or not all(
            v["rows"][index] == unit.text for v in chain
        ):
            return
    else:
        chain = [v for v in history if v["day"] <= day]
        if key == "cpa.255.1" and "53856" in extra:
            v = extra["53856"]
            chain.append(
                dict(day=v["day"], id=v["id"], rows={key: dict(text=v["rows"][0].split("①")[1])})
            )
        start = max((v["day"] for v in chain if v["day"] <= judgment), default=None)
        if not start:
            return
        chain = [v for v in chain if start <= v["day"] <= day]
        for v in chain:
            row = v["rows"].get(key)
            if (
                not row
                or row.get("caution")
                or row.get("items")
                or clean(row["text"]) != clean(unit.text)
            ):
                return
    return dict(unit.trace(), history=digest(sorted((v["day"], v["id"]) for v in chain)))


def inventory(laws, extra, day):
    versions = list(laws.values()) + [v for v in extra.values() if v["law"] == "005988"]
    units = statutes(versions, day)
    for v in extra.values():
        if v["day"] > day:
            continue
        if v["law"] == "001669":
            units["summary.10"] = Unit("summary.10", v["rows"][0], v["id"], v["day"])
        if v["law"] == "000036":
            for i, n in enumerate((3, 7)):
                k = f"comm.2.{n}"
                if k not in units or units[k].day < v["day"]:
                    units[k] = Unit(k, v["rows"][i], v["id"], v["day"])
    return units


class Reviewer:
    def __init__(self, tl, laws, history, extra):
        self.tl = tl
        self.extra = extra
        self.units = inventory(laws, extra, tl.day)
        self.norms = Norms(self.units)
        self.history = history + [
            v for v in laws.values() if v["law"] == "001671" and v["day"] > history[-1]["day"]
        ]
        self.alerts = {
            edge[1]
            for edge in tl.edges
            if edge[4] in ("distinguished", "limit_review", "change_review")
        }
        self.routes = defaultdict(list)
        self.bodies = {}
        for k, d in sorted(tl.docs.items()):
            if d["day"] > tl.day:
                raise ValueError("future case")
            fields = [(field, readings(d[field])) for field in ("summary", "issue") if d.get(field)]
            for word, adapter in ROUTES:
                if any(word in h for field, h in fields):
                    self.routes[word].append((k, fields))

    def cases(self, text):
        q = readings(text)
        paths = []
        rejected = []
        for word, adapter in ROUTES:
            if word not in q:
                continue
            if adapter is indivisible and "일죄" not in q and "1죄" not in q:
                continue
            for k, fields in self.routes[word]:
                d = self.tl.docs[k]
                if k not in self.bodies:
                    self.bodies[k] = reasons(d)
                b = self.bodies[k]
                if any(op in h for op in challenge(q) for _, h in fields):
                    rejected.append("counter_summary")
                if not b:
                    continue
                for field, h in fields:
                    if word not in h:
                        continue
                    match = adapter(q, h, b, self.units)
                    if not match:
                        continue
                    anchor, truth, keys = match
                    pos = locate(b, anchor)
                    if not pos or k in self.alerts or d["ref"] in self.tl.held:
                        rejected.append("authority")
                        continue
                    links = [
                        current(key, d["day"], self.tl.day, self.units, self.history, self.extra)
                        for key in keys
                    ]
                    if not all(links):
                        rejected.append("history")
                        continue
                    src = dict(
                        id=k,
                        ref=d["ref"],
                        day=d["day"],
                        document=digest(d),
                        field=field,
                        head=digest(h),
                        reasons=pos,
                        hash=digest(b[slice(*pos)]),
                    )
                    paths.append(proof(text, adapter.__name__, truth, [src, *links]))
                    break
        return paths, rejected

    def review(self, text, context):
        frame = parse(text)
        audit = dict(
            frame=frame.trace(),
            links=frame.shape,
            kind=frame.atom.family if frame.atom else "other",
        )
        if context:
            return [], dict(audit, status="context")
        matches = list(self.norms.match(text))
        paths, blocked = self.cases(text)
        matches.extend((p, 225) for p in paths)
        if blocked or len({p["truth"] for p, s in matches}) > 1:
            return [], dict(audit, status="veto", blocked=blocked)
        for p, s in matches:
            p["frame"] = frame.verify(text)
        return matches, dict(audit, status="proved" if matches else "unmatched")
