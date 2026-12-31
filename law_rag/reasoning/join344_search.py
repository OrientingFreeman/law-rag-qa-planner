"""341. Preserve the first twelve and compare same-budget citation expansion to lexical depth."""

from collections import defaultdict
from heapq import nsmallest
import re
from .scope338_rank import scores
from .bridge328_index import current
from .auto298_graph import ARTICLE
from .syntax322_korean import compact
from .align304_sections import restore
from .cite310_resolve import resolve


def expand(primary, wide, neighbors, bundle=()):
    # Round robin among seed sources. Add lexical fallbacks only after edges.
    chosen = dict.fromkeys(primary)
    if (
        tuple(wide[:12]) != tuple(primary)
        or len(wide) > 24
        or len(set(wide)) != len(wide)
    ):
        raise ValueError("bad baseline")
    # Reserve at most half the extra budget for one explicit paragraph dependency.
    if len(bundle) <= 6:
        chosen.update(dict.fromkeys(bundle))
    for depth in range(max(map(len, neighbors), default=0)):
        for group in neighbors:
            if depth < len(group):
                chosen.setdefault(group[depth])
            if len(chosen) >= len(wide):
                return tuple(chosen)[: len(wide)]
    return tuple(dict.fromkeys((*chosen, *wide)))[: len(wide)]


class Links:
    def __init__(self, index):
        self.book = index.book
        self.catalog = index.search.catalog
        self.citations = index.citations
        self.article = defaultdict(list)
        self.edges = defaultdict(set)
        for k in sorted(self.catalog):
            if k.startswith("cpa."):
                self.article[k.split(".")[1]].append(k)
        rules = current(index.laws, "rules", self.book.day)
        for key, row in self.book.current["rows"].items():
            if key in self.catalog and key.startswith("cpa."):
                self.connect(key, row)
        if rules:
            for n, row in rules.rows.items():
                self.connect("rules." + n, row)

    def connect(self, key, row):
        if key not in self.catalog or row.get("transition") or row.get("caution"):
            return
        raw = compact(row["text"])
        # A local reference in the Act, or an explicit reference to the Act in the Rules.
        for m in ARTICLE.finditer(raw):
            left = raw[: m.start()]
            if key.startswith("rules.") and not left.endswith(("법", "형사소송법")):
                continue
            if re.search(r"(?:형법|민법|헌법|특례법|규칙|법률|법」)$", left):
                continue
            art = m[1] + ("-" + m[2] if m[2] else "")
            for k in self.article.get(art, ()):
                if not m[3] or k.endswith("." + m[3]):
                    self.edges[key].add(k)
                    self.edges[k].add(key)

    def neighbors(self, key, values):
        linked = set(self.edges.get(key, ()))
        if key.startswith("cpa."):
            linked.update(self.article[key.split(".")[1]])
        elif key in self.book.tl.docs:
            doc = self.book.tl.docs[key]
            if (
                key in self.book.alerts
                or doc["ref"] in self.book.tl.held
                or doc["day"] > self.book.day
            ):
                return []
            linked.update(k for _, k in self.citations.follow([key], laws=False))
            for item in restore(doc["articles"]).items:
                for ref in resolve(item.raw.strip(" /")).refs:
                    u = ref.unit
                    if u.law == "cpa" and u.article:
                        linked.update(
                            k
                            for k in self.article.get(u.article, ())
                            if not u.para or k.endswith("." + u.para)
                        )
        return sorted(
            (linked & self.catalog) - {key}, key=lambda k: (-values.get(k, 0), k)
        )

    def bundle(self, primary, groups):
        if not primary or not primary[0].startswith("cpa."):
            return ()
        seed = primary[0]
        source = self.book.current["rows"][seed]
        if not re.search(r"전[0-9]*항", compact(source["text"])):
            return ()
        family = seed.split(".")[1]
        keys = set(self.article[family])
        for k in groups[0]:
            if k in self.edges[seed] and k.startswith("cpa."):
                row = compact(self.book.current["rows"][k]["text"])
                if re.search(r"제[0-9]+항", row):
                    keys.update(self.article[k.split(".")[1]])
        return sorted(keys - set(primary))

    def search(self, index, q):
        values = scores(index.search, q)
        wide = tuple(nsmallest(24, values, key=lambda k: (-values[k], k)))
        primary = wide[:12]
        groups = [self.neighbors(k, values) for k in primary]
        linked = expand(primary, wide, groups, self.bundle(primary, groups))
        return wide, linked
