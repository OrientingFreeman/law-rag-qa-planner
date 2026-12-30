"""Date-scoped citation graph. Edge labels trigger review, never establish truth."""

from collections import Counter, defaultdict
from datetime import date
import re
from .exam_asof import equivalent
from .exam_precedent_sources import DOCKET, CHANGE
from .exam_live import digest


def relation(text):
    if CHANGE.search(text) or re.search("폐기|더이상유지할수없", text):
        return "change_review"
    if re.search("사안.{0,15}(달라|다르|달리)|원용하기에?적절하지", text):
        return "distinguished"
    if re.search("제한하여|범위에서만|한정하여|예외로", text):
        return "limit_review"
    if re.search("적용|참조|인용", text):
        return "application_hint"
    return "citation"


def bench(d):
    if "전원합의체" in d["kind"] + d["body"][:120]:
        return "plenary"
    if re.search(r"대법원\s*제[123]부", d["body"][:120]):
        return "panel"
    return "unspecified"


class Timeline:
    def __init__(self, docs, day, editions, warnings, notes=None):
        cutoff = date.fromisoformat(day)
        self.day = day
        self.notes = notes or {}
        self.docs = {k: d for k, d in docs.items() if date.fromisoformat(d["day"]) <= cutoff}
        self.history = sorted(
            (d for d in editions if date.fromisoformat(d["day"]) <= cutoff), key=lambda d: d["day"]
        )
        if len(set(v["day"] for v in self.history)) != len(self.history):
            raise ValueError("ambiguous law edition")
        self.by_ref = defaultdict(list)
        self.neighbors = defaultdict(set)
        self.edges = []
        self.held = {ref for ref, t in warnings.items() if date.fromisoformat(t) <= cutoff}
        for k, d in sorted(self.docs.items(), key=lambda x: (x[1]["day"], x[0])):
            self.by_ref[d["ref"]].append(k)
        self.held.update(r for r, ids in self.by_ref.items() if len(ids) > 1)
        for k, d in self.docs.items():
            for section in ("refs", "summary", "body"):
                for m in DOCKET.finditer(d[section]):
                    ids = self.by_ref.get(m[0], ())
                    if len(ids) != 1 or self.docs[ids[0]]["day"] >= d["day"]:
                        continue
                    old = ids[0]
                    tail = re.split(r"(?<=다)[.]|\n", d[section][m.end() : m.end() + 420], 1)[0]
                    kind = relation("".join(tail.split()))
                    if kind in {"change_review", "limit_review"}:
                        self.held.add(m[0])
                    self.neighbors[k].add(old)
                    self.neighbors[old].add(k)
                    self.edges.append((k, old, section, m.span(), kind, bench(d), digest(tail)))

    def bridge(self, k, key):
        """Compare every available intermediate snapshot, including reversions."""
        d = self.docs[k]
        if d["ref"] in self.held or not self.history:
            return None
        start = max((i for i, v in enumerate(self.history) if v["day"] <= d["day"]), default=None)
        note = None
        if start is None:
            note = self.notes.get(key)
            if (
                not note
                or note["day"] >= d["day"]
                or not any(v["id"] == note["edition"] for v in self.history)
            ):
                return None
            start = 0
        chain = self.history[start:]
        row = chain[0]["rows"].get(key)
        if not all(equivalent(row, v["rows"].get(key)) for v in chain):
            return None
        if note and note["hash"] != digest(row["text"]):
            return None
        return dict(
            revision=note,
            id=key,
            hash=digest(row["text"]),
            editions=[(v["id"], v["day"]) for v in chain],
        )

    def stats(self):
        return dict(
            sources=len(self.docs),
            edges=Counter(e[4] for e in self.edges),
            held=len(self.held),
            benches=Counter(bench(d) for d in self.docs.values()),
            graph=digest(sorted(self.edges)),
        )


def revision_notes(html, edition):
    """Parse only single, dated amendment notes adjoining the full paragraph."""
    from html import unescape

    raw = "".join(unescape(re.sub("<[^>]*>", "", html)).split())
    notes = {}
    for k, row in edition["rows"].items():
        if not k.startswith("cpa.") or row.get("caution"):
            continue
        _, ref, p = k.split(".")
        if not p.isdigit() or int(p) > 20:
            continue
        head = (
            "제"
            + ref.replace("-", "조의")
            + ("" if "-" in ref else "조")
            + "("
            + "".join(row["title"].split())
            + ")"
        )
        if raw.count(head) != 1:
            continue
        section = re.split(r"제[0-9]+조(?:의[0-9]+)?\(", raw.split(head)[1], 1)[0]
        prefix = chr(0x245F + int(p)) if int(p) else "^"
        body = "".join(row["text"].split())
        hit = re.search(
            prefix + re.escape(body) + r"<(개정|신설)(\d{4})\.(\d{1,2})\.(\d{1,2})\.>", section
        )
        if hit and hit[2] < edition["day"][:4]:
            notes[k] = dict(
                day=date(*map(int, hit.groups()[1:])).isoformat(),
                edition=edition["id"],
                hash=digest(row["text"]),
                binding=digest(hit[0]),
            )
    return notes
