"""Dated authority joins. Secondary positions can annotate, never authorize."""

from collections import defaultdict
from datetime import date

from .exam_doctrine import article_refs
from .exam_live import digest
from .rebuttal_search import dated


class Authorities:
    def __init__(self, day, laws, cases, warnings, inventory):
        self.day = day
        self.units = {u.key: u for u in dated(cases, warnings, laws, day)}
        self.history = defaultdict(list)
        self.links = defaultdict(list)
        self.annotations = defaultdict(list)
        self.anchors = {}
        self.withdrawn = {k: v for k, v in warnings.items() if v <= day}
        by_article = defaultdict(list)
        for d in sorted(laws.values(), key=lambda d: d["day"]):
            if d["law"] != "001671" or d["day"] > day:
                continue
            for k, row in d["rows"].items():
                self.history[k].append((d["day"], d["id"], digest(row["text"])))
        for k, u in self.units.items():
            if k.startswith("cpa."):
                by_article[u.ref].append(k)
            elif u.kind == "holding":
                anchor = inventory["anchors"].get(k)
                if not anchor or anchor["binding"] != u.binding:
                    raise ValueError("missing court linkage")
                self.anchors[k] = anchor
        for k in self.anchors:
            u = self.units[k]
            for ref, p in article_refs(u.text):
                n = len(self.links[k])
                for target in by_article[ref]:
                    if p and target.split(".")[2] != p:
                        continue
                    self.links[k].append(self.reference(target, u.day))
                if len(self.links[k]) == n:
                    self.links[k].append(dict(target=[ref, p], status="unverified"))

    def reference(self, k, issued):
        history = self.history.get(k, [])
        before = [v for v in history if v[0] <= issued]
        status = "unverified"
        if before:
            status = (
                "changed"
                if any(v[2] != before[-1][2] for v in history[len(before) :])
                else "aligned"
            )
        return dict(
            target=k,
            status=status,
            from_edition=before[-1][1] if before else None,
            to_edition=self.units[k].source,
        )

    def annotate(self, rows, issued):
        """Accept exam_commentary.Commentary.rows for ONE dated edition."""
        if date.fromisoformat(issued) > date.fromisoformat(self.day):
            raise ValueError("future commentary")
        rows = list(rows)
        if len({r["source"] for r in rows}) > 1:
            raise ValueError("mixed commentary editions")
        for r in rows:
            for k in r["targets"]:
                if k not in self.units:
                    continue
                u = self.units[k]
                edge = (
                    self.reference(k, issued)
                    if k in self.history
                    else dict(target=k, status="aligned" if u.day <= issued else "unverified")
                )
                self.annotations[k].append(
                    dict(
                        edge,
                        source=r["source"],
                        issued=issued,
                        page=r["page"],
                        passage=r["passage"],
                        kind=r["kind"],
                        positions=sorted(r["position"]),
                        assessment=r["status"],
                        binding=False,
                    )
                )

    def authorized(self, k):
        u = self.units[k]
        return u.eligible and (
            u.kind == "statute"
            or (
                k in self.anchors
                and all(edge["status"] == "aligned" for edge in self.links.get(k, ()))
            )
        )

    def fingerprint(self):
        return digest(
            [
                self.day,
                self.history,
                self.links,
                self.annotations,
                self.anchors,
                self.withdrawn,
                [u.trace() for u in self.units.values()],
            ]
        )
