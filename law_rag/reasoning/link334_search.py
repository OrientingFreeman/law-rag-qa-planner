"""330. Rank source units, never truth values. Keep ties independent of input order."""

from collections import Counter, defaultdict
from heapq import nsmallest
import re
from .align304_sections import restore
from .bridge328_index import current
from .syntax322_korean import compact
from .exam_live import digest


def grams(raw):
    text = re.sub("[^가-힣0-9]", "", compact(raw))
    return {text[i : i + 3] for i in range(len(text) - 2)}


def material(book, laws):
    for key, row in book.current["rows"].items():
        if key.startswith("cpa."):
            yield key, row["text"]
    for family in ("rules", "jury"):
        v = current(laws, family, book.day)
        if v:
            for key, row in v.rows.items():
                yield family + "." + key, row["text"]
    for key, doc in book.tl.docs.items():
        if doc["day"] > book.day or not doc["summary"].strip():
            continue
        layout = restore(doc["summary"])
        if not layout.items:
            yield key, doc["summary"]
        for item in layout.items:
            yield key, item.raw


class Search:
    def __init__(self, book, laws, reverse=False):
        self.day = book.day
        self.catalog = set()
        self.postings = defaultdict(list)
        self.length = []
        self.keys = []
        stamps = []
        for key, raw in sorted(material(book, laws), reverse=reverse):
            features = grams(raw)
            if not features:
                continue
            self.catalog.add(key)
            for term in features:
                self.postings[term].append(len(self.keys))
            self.keys.append(key)
            self.length.append(len(features))
            stamps.append((key, digest(raw)))
        self.manifest = digest([book.day, sorted(stamps)])

    def rank(self, q):
        if q.day != self.day or not q.text.strip():
            raise ValueError("invalid request")
        words = grams(q.text)
        scores = Counter()
        shared = Counter()
        for term in words:
            rows = self.postings.get(term, ())
            weight = 1 + len(self.keys).bit_length() - len(rows).bit_length()
            for i in rows:
                scores[i] += weight
                shared[i] += 1
        best = {}
        for i, total in scores.items():
            if shared[i] < 3:
                continue
            k = self.keys[i]
            value = total * 100000 // (len(words) + self.length[i])
            best[k] = max(best.get(k, 0), value)
        return tuple(nsmallest(12, best, key=lambda k: (-best[k], k)))
