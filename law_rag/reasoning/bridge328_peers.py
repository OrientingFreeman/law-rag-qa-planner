"""324. Freeze verified court witnesses before evaluating unanchored candidates."""

from collections import defaultdict
from .exam_live import digest
from .exam_precedent_sources import DOCKET
from .cite310_index import independent, review
from .align304_match import Alignment


def separate(book, left, right):
    if not independent(book, left, right):
        return False
    refs = []
    for rule in (left, right):
        doc = book.tl.docs[rule.key]
        if (
            doc["day"] != rule.day
            or rule.day > book.day
            or rule.ref != doc["ref"]
            or rule.ref in book.tl.held
            or rule.key in book.alerts
            or digest(doc["body"][rule.start : rule.end]) != rule.raw_hash
        ):
            return False
        refs.append(
            {
                m[0]
                for field in ("summary", "body", "refs")
                for m in DOCKET.finditer(doc.get(field, ""))
            }
        )
    return not (refs[0] & refs[1] or right.ref in refs[0] or left.ref in refs[1])


class Peers:
    def __init__(self, source, laws):
        self.book = source.book
        self.pool = defaultdict(list)
        self.rows = {}
        self.match = Alignment(source)
        for group in source.index.values():
            for r, state, _ in group:
                p, old, _ = self.match.certify(r, state)
                if old not in ("accepted", "references", "missing", "history"):
                    continue
                item = review(self.match, laws, p, r, old)
                self.rows[digest(r.trace())] = item
                if item.state == "verified" and (
                    item.summary or item.link.source == "direct"
                ):
                    self.pool[p.key].append(item)
        for entries in self.pool.values():
            entries.sort(key=lambda x: (x.r.day, x.r.key, x.r.start))

    def find(self, row, link, units):
        for peer in self.pool.get(row.p.key, ()):
            if (
                peer.p != row.p
                or peer.link.units != link.units
                or not separate(self.book, row.r, peer.r)
            ):
                continue
            evidence, *laws = peer.units
            if digest(self.book.tl.docs[peer.r.key]) != evidence["document"] or {
                (t["id"], t["hash"]) for t in laws
            } != {(t["id"], t["hash"]) for t in units}:
                continue
            return peer.units
        return []
