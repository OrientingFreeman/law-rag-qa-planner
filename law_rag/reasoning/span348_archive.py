"""347. Re-index missing summaries using the original issues and reasons, never inferred text."""

from collections import defaultdict, Counter
from .auto298_text import paragraphs
from .doctrine_lineage import Timeline
from .link334_search import grams
from .exam_live import digest


class Supplement:
    def __init__(self, book, applications, reverse=False):
        self.day = book.day
        old = book.tl
        if old.docs.keys() & applications.keys():
            raise ValueError("overlapping archives")
        # New applications may cite an older judgment or introduce ambiguity.
        timeline = Timeline(
            {**old.docs, **applications}, book.day, [], {r: book.day for r in old.held}
        )
        self.held = timeline.held
        self.docs = {}
        self.origin = {}
        self.rejected = {}
        self.postings = defaultdict(list)
        self.items = []
        stamps = []
        for key, d in sorted(timeline.docs.items(), reverse=reverse):
            new = key in applications
            if not new and d["summary"].strip():
                continue
            if not d["body"].strip() or d["ref"] in self.held or key in book.alerts:
                self.rejected[key] = (
                    "missing_body" if not d["body"].strip() else "review"
                )
                continue
            chunks = [d["summary"], d["issue"]]
            chunks.extend(
                d["body"][p.start : p.end]
                for p in paragraphs(d)
                if p.kind == "principle"
            )
            before = len(self.items)
            for raw in chunks:
                words = grams(raw)
                if len(words) < 3:
                    continue
                i = len(self.items)
                for word in words:
                    self.postings[word].append(i)
                self.items.append((key, len(words)))
            if before == len(self.items):
                self.rejected[key] = "no_passage"
                continue
            self.docs[key] = d
            self.origin[key] = "application" if new else "empty_summary"
            stamps.append((key, digest(d), digest(chunks)))
        self.manifest = digest([book.day, sorted(stamps), sorted(self.held)])

    def status(self, key):
        return self.origin.get(key, self.rejected.get(key, "unavailable_at_cutoff"))

    def rank(self, q):
        if q.day != self.day or not q.text.strip():
            raise ValueError("invalid query")
        words = grams(q.text)
        shared = Counter(i for w in words for i in self.postings.get(w, ()))
        best = {}
        for i, n in shared.items():
            key, size = self.items[i]
            score = 20000 * n // (len(words) + size)
            if n >= 6 and score >= 2800:
                best[key] = max(best.get(key, 0), score)
        return sorted(best, key=lambda k: (-best[k], k))
