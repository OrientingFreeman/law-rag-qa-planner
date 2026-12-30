"""Dated BM25 with separate article, judgment and reason channels. No truth votes."""

from collections import defaultdict, Counter
import re
from .exam_hybrid import BM25
from .exam_queries import expand
from .exam_issue_retry import distinct
from .exam_multisearch import search_form, grams
from .exam_adversarial import reverse_query
from .exam_doctrine import article_refs, DOCKET


def ordered(scores, n):
    return sorted(scores, key=lambda k: (-scores[k], k))[:n]


def lexical(text):
    s = search_form(text)
    return re.sub(
        "여부|가부|문제되는|할것인지|할수있는지|여하|뜻하는바|판단기준|의미및|의의", "", s
    )


class LegalIndex:
    def __init__(self, units, day, links=()):
        self.units = units
        self.refs = defaultdict(list)
        self.neighbors = defaultdict(set)
        self.pool = defaultdict(set)
        self.grams = {}
        for k, u in sorted(units.items()):
            if not u.day or u.day > day or k != u.key:
                raise ValueError("source outside index")
            self.refs[u.ref].append(k)
            self.pool["reasons" if "@" in k else "cases" if u.case else "laws"].add(k)
            self.grams[k] = grams(search_form(u.text))
        self.ms = BM25({k: u.text for k, u in units.items()})
        for a, b in links:
            if a in self.refs and b in self.refs:
                self.neighbors[a].add(b)
                self.neighbors[b].add(a)

    def top(self, text):
        # Labels and issue headings are never indexed here.
        q = grams(lexical(text))
        raw = self.ms.rank(text)
        reduced = self.ms.rank(lexical(text))
        primary = ordered(raw, 60)
        extra = ordered(reduced, 60)
        score = {}
        for k in set(primary + extra):
            common = len(self.grams[k] & q)
            score[k] = raw.get(k, 0) + 0.34 * reduced.get(k, 0) + 0.21 * common / max(len(q), 1)
        rank = ordered(score, 80)
        return dict(bm25=primary[:10], scoped=distinct(rank, self.units, 10))

    def find(self, stem, text):
        hits = self.top(text)
        scores = self.ms.rank(text)
        for kind, keys in self.pool.items():
            hits[kind] = ordered({k: scores[k] for k in keys if k in scores}, 6)
        views = expand(stem, text)
        hits["variants"] = ordered(
            self.ms.rank(" ".join((views.topic, *views.alternatives, text))), 6
        )
        hits["negative"] = ordered(self.ms.rank(reverse_query(text)), 6)
        direct = []
        missing = []
        for ref, part in [*article_refs(text), *((m[0], "") for m in DOCKET.finditer(text))]:
            found = [k for k in self.refs.get(ref, ()) if not part or k.endswith("." + part)]
            if not found:
                missing.append((ref, part))
            direct.extend(found)
        hits["direct"] = direct[:12]
        linked = {
            k
            for root in hits["cases"][:4]
            for ref in self.neighbors[self.units[root].ref]
            for k in self.refs[ref]
            if k in scores
        }
        hits["citation"] = ordered({k: scores[k] for k in linked}, 8)
        return dict(
            channels=hits,
            ids=list(dict.fromkeys(k for v in hits.values() for k in v)),
            missing=missing,
        )
