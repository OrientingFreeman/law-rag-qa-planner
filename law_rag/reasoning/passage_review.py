"""Join extracted candidates to dated law. Rankings control recall only."""

import re
from .passage_links import BRIDGES
from .passage_sections import partition, readings
from .passage_rules import extract
from .passage_continuity import continuous
from .meaning_norm import proof
from .exam_live import digest


class Review:
    def __init__(self, tl, history):
        self.tl = tl
        self.history = history
        self.alerts = {
            e[1] for e in tl.edges if e[4] in ("distinguished", "limit_review", "change_review")
        }
        self.parts = {}
        # A top-k cut must not hide an opposite disposition on an identical issue.
        self.dispositions = {}
        for k, d in sorted(tl.docs.items()):
            for title in re.split(r"[［\[]\d+[］\]]", readings(d["issue"])):
                if re.search("적극|소극|무효|유효", title):
                    self.dispositions.setdefault(neutral(title), set()).add(title)

    def review(self, q, keys):
        if len(set(keys)) != len(keys) or any(k not in self.tl.docs for k in keys):
            raise ValueError("invalid candidate list")
        active = [(a, m) for a in BRIDGES if (m := a.assertion(readings(q.text)))]
        rejected = set()
        paths = []
        candidates = []
        for k in keys:
            doc = self.tl.docs[k]
            if doc["day"] > self.tl.day:
                raise ValueError("future case")
            if k not in self.parts:
                self.parts[k] = partition(doc)
            for r in extract(doc, self.parts[k], q):
                spans = r.trace(doc)
                candidates.append((k, digest(spans)))
                for a, (sign, bindings) in active:
                    if not a.accepts(doc, r, bindings):
                        continue
                    issue = readings(r.issue.raw(doc))
                    if (
                        k in self.alerts
                        or doc["ref"] in self.tl.held
                        or len(self.dispositions.get(neutral(issue), ())) > 1
                    ):
                        rejected.add("authority")
                        continue
                    chain = [
                        continuous(self.history, x, doc["day"], self.tl.day)
                        for x in a.statutes.split()
                    ]
                    if not all(chain):
                        rejected.add("history")
                        continue
                    src = dict(
                        id=k,
                        ref=doc["ref"],
                        day=doc["day"],
                        document=digest(doc),
                        hash=digest(spans),
                        evidence=spans,
                    )
                    paths.append(
                        proof(
                            q.text,
                            a.name,
                            sign == a.effect,
                            [src, *chain],
                            asserted=sign,
                            holding=a.effect,
                        )
                    )
        if len({p["truth"] for p in paths}) > 1:
            rejected.add("conflict")
        return ([] if rejected else paths), dict(candidates=candidates, blocked=sorted(rejected))


def neutral(s):
    return re.sub("적극|소극|무효|유효", "?", s)
