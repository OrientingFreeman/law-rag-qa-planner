"""337. Exact integer ranking and a separate, fixed-budget retrieval experiment."""

from collections import Counter, defaultdict
from heapq import nsmallest
import re
from .link334_search import Search, grams
from .link334_statute import text
from .cite310_resolve import resolve


def scores(search, q):
    """Return exactly the 330 score. Term frequencies are per passage, not per document."""
    if q.day != search.day or not q.text.strip():
        raise ValueError("invalid query")
    words = grams(q.text)
    n = len(search.keys)
    weights = [0] * n
    shared = [0] * n
    active = []
    bits = 1 + n.bit_length()
    for word in words:
        row = search.postings.get(word, ())
        weight = bits - len(row).bit_length()
        for i in row:
            weights[i] += weight
            shared[i] += 1
            if shared[i] == 3:
                active.append(i)
    best = {}
    count = len(words)
    for i in active:
        value = weights[i] * 100000 // (count + search.length[i])
        k = search.keys[i]
        if value > best.get(k, -1):
            best[k] = value
    return best


def top(values):
    return tuple(nsmallest(12, values, key=lambda k: (-values[k], k)))


class Ranking:
    def __init__(self, index, links):
        self.index = index
        self.links = links
        self.titles = defaultdict(list)
        self.articles = defaultdict(list)
        for key, row in sorted(links.book.current["rows"].items()):
            if key not in index.catalog:
                continue
            title = text(row.get("title", ""))
            if len(title) >= 3:
                self.titles[title].append(key)
            self.articles[key.split(".")[1]].append(key)

    def compare(self, q):
        primary = scores(self.index, q)
        base = top(primary)
        # Preserve explicit statutory references. A bare number has no family.
        bonus = Counter()
        for ref in resolve(q.text).refs:
            u = ref.unit
            if u.law == "cpa" and u.article:
                for key in self.articles.get(u.article, ()):
                    if not u.para or key.endswith("." + u.para):
                        bonus[key] = max(bonus[key], 100000)
        raw = text(q.text)
        for title, keys in self.titles.items():
            if title in raw:
                for key in keys:
                    bonus[key] = max(bonus[key], 50000)
        for _, key in self.links.follow(base[:3]):
            if key in self.index.catalog:
                bonus[key] = max(bonus[key], 35000)
        for key, extra in bonus.items():
            primary[key] = primary.get(key, 0) + extra
        return base, top(primary)
