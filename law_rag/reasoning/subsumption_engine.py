"""Stage 237. Bind every asserted element to an independently extracted source."""

import re
from .subsumption_rules import extract
from .subsumption_match import match
from .subsumption_catalog import TRIAL, EVIDENCE, NOTICE
from .passage_continuity import continuous
from .passage_review import Review, neutral
from .passage_sections import readings
from .meaning_norm import proof
from .exam_live import digest

CATALOG = TRIAL + EVIDENCE + (NOTICE,)


def statute(history, key, judgment, day):
    if key not in ("315.0:official", "364.3"):
        return continuous(history, key, judgment, day)
    # Compare the full provision after exactly one reviewed editorial change.
    # Never use this normalization for family records or another numbered item.
    name = "cpa." + key.split(":")[0]
    start = max((v["day"] for v in history if v["day"] <= judgment), default=None)
    if not start or judgment > day:
        return
    chain = sorted(
        (v for v in history if start <= v["day"] <= day), key=lambda v: (v["day"], v["id"])
    )
    forms = set()
    stamps = []
    for v in chain:
        row = v["rows"].get(name)
        if not row or row.get("caution"):
            return
        s = "".join(row["text"].split())
        if key == "364.3":
            s = s.removesuffix("<신설1963ㆍ12ㆍ13>")
            if s != "제1심법원에서증거로할수있었던증거는항소법원에서도증거로할수있다.":
                return
        else:
            s = re.sub(
                r"1[.](?:호적의등본또는초본|가족관계기록사항에관한증명서),공정증서등본",
                "1.공정증서등본",
                s,
            )
            if "기타공무원또는외국공무원의직무상증명할수있는사항에관하여작성한문서2." not in s:
                return
        stamps.append((v["day"], v["id"], digest(row["text"])))
        forms.add(s)
    if len(forms) == 1:
        date, source, checksum = stamps[-1]
        return dict(
            id="cpa." + key,
            day=date,
            hash=checksum,
            source=source,
            scope=digest(s),
            history=digest(stamps),
        )


def apply(text, schema, frame):
    assertion = match(text, schema)
    if not assertion or frame["relation"] != schema.relation or frame["holding"] != schema.holding:
        return
    if [name for name, _ in frame["conditions"]] != [e.axis for e in schema.elements]:
        return
    if not all(x for _, x in frame["conditions"]):
        return
    # Refuting a categorical bar does not prove a general power to punish.
    if schema.relation == "adult_proxy" and assertion["positive"]:
        return
    if schema.relation == "public_service":
        limits = re.search("법정형이([0-9]+)년이하", readings(text))
        if not limits or int(limits[1]) > 10:
            return
        assertion["ceiling_years"] = 10
    return assertion


class Engine(Review):
    def __init__(self, tl, history):
        super().__init__(tl, history)
        self.frames = {}

    def review(self, q, keys):
        if len(set(keys)) != len(keys) or any(k not in self.tl.docs for k in keys):
            raise ValueError("invalid ranking")
        paths = []
        blocked = set()
        stats = dict(candidates=0, aligned=0)
        active = [sc for sc in CATALOG if match(q.text, sc)]
        for k in keys:
            doc = self.tl.docs[k]
            if doc["day"] > self.tl.day:
                raise ValueError("future judgment")
            if k not in self.frames:
                self.frames[k] = [(sc, f) for sc in CATALOG if (f := extract(doc, sc))]
            for sc, f in self.frames[k]:
                stats["candidates"] += 1
                if sc not in active:
                    continue
                assertion = apply(q.text, sc, f)
                if not assertion:
                    continue
                stats["aligned"] += 1
                issues = re.split(r"[［\[]\d+[］\]]", readings(doc["issue"]))
                if (
                    k in self.alerts
                    or doc["ref"] in self.tl.held
                    or any(
                        len(self.dispositions.get(neutral(h), ())) > 1
                        for h in issues
                        if re.search(sc.issue, h)
                    )
                ):
                    blocked.add("authority")
                    continue
                units = [statute(self.history, x, doc["day"], self.tl.day) for x in sc.laws.split()]
                if not units or not all(units):
                    blocked.add("history")
                    continue
                evidence = dict(
                    id=k,
                    day=doc["day"],
                    ref=doc["ref"],
                    hash=digest(f),
                    frame=f,
                    document=digest(doc),
                )
                paths.append(
                    proof(
                        q.text,
                        sc.relation,
                        assertion["positive"] == f["holding"],
                        [evidence, *units],
                        assertion=assertion,
                    )
                )
        if len({p["truth"] for p in paths}) > 1:
            blocked.add("conflict")
        stats.update(blocked=sorted(blocked), active=len(active))
        return ([] if blocked else sorted(paths, key=digest)), stats
