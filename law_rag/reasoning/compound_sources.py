"""Dated issue and reason bindings. Source discovery is independent of exam keys."""

from dataclasses import asdict
import re
from .exam_live import digest
from .meaning_norm import proof
from .ratio_sections import reasons, readings
from .passage_continuity import continuous
from .passage_review import neutral
from .compound_tree import Formula
from .compound_signed import Support, decide


class Book:
    def __init__(self, timeline, history):
        self.tl = timeline
        self.day = timeline.day
        self.history = [v for v in history if v["day"] <= self.day]
        self.current = max(self.history, key=lambda v: v["day"])
        self.titles = {}
        self.dispositions = {}
        self.alerts = {}
        for edge in timeline.edges:
            if edge[4] in ("change_review", "limit_review", "distinguished"):
                self.alerts.setdefault(edge[1], []).append(edge)
        for k, d in sorted(timeline.docs.items()):
            if d["day"] > self.day:
                raise ValueError("future judgment")
            self.titles[k] = readings(d["issue"])
            for h in re.split(r"[［\[]\d+[］\]]", self.titles[k]):
                if re.search("적극|소극", h):
                    self.dispositions.setdefault(neutral(h), set()).add(h)

    def law(self, key, pattern, *, since=None):
        trace = continuous(self.history, key, since or self.current["day"], self.day)
        row = self.current["rows"].get("cpa." + key)
        if not trace or not row or trace["hash"] != digest(row["text"]):
            return
        hit = re.search(pattern, readings(row["text"]))
        if hit:
            return dict(trace, span=hit.span(), binding=digest(hit[0]))

    def authorities(self, title, body):
        # Preselect on an independently matching issue. Keep adverse history for veto.
        for k, h in self.titles.items():
            m = re.search(title, h)
            if not m:
                continue
            doc = self.tl.docs[k]
            text = reasons(doc)
            if not text:
                continue
            hits = list(re.finditer(body, text))
            if len(hits) != 1:
                continue
            item = hits[0]
            if doc["ref"] in self.tl.held or any(
                len(self.dispositions.get(neutral(t), ())) > 1
                for t in re.split(r"[［\[]\d+[］\]]", h)
                if re.search(title, t)
            ):
                yield None
                continue
            yield dict(
                id=k,
                day=doc["day"],
                ref=doc["ref"],
                document=digest(doc),
                issue=m.span(),
                reasons=item.span(),
                hash=digest([m[0], item[0]]),
            )

    def link(self, title, body, statutes):
        found = list(self.authorities(title, body))
        if not found or not all(found) or any(self.alerts.get(t["id"]) for t in found):
            return []
        laws = [self.law(k, p, since=min(t["day"] for t in found)) for k, p in statutes]
        return found + laws if laws and all(laws) else []


class Join:
    """Tracks the source of each literal and keeps the signed claim separate."""

    def __init__(self, text, day, method):
        self.text = text
        self.day = day
        self.method = method
        self.scope = digest([text, day, method])
        self.sources = {}
        self.facts = []

    def add(self, key, sign, refs):
        if not refs or not all(refs):
            return
        ids = []
        for src in refs:
            if src["day"] > self.day:
                raise ValueError("future citation")
            i = digest(src)
            ids.append(i)
            self.sources[i] = src
        self.facts.append(Support(key, sign, tuple(ids), self.scope))

    def conclude(self, result, guard=None):
        form = Formula(result, guard, "if" if guard else "assert")
        decision = decide(form, self.scope, self.facts)
        if decision is None:
            return []
        refs = sorted({k for slot in decision["trace"].values() for k in slot["evidence"]})
        return [
            proof(
                self.text,
                self.method,
                decision["truth"],
                [self.sources[i] for i in refs],
                tree=asdict(form),
                derivation=decision,
            )
        ]
