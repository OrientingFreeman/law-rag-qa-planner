"""296. Citation relationships are reasons to review, not additional votes."""

from collections import defaultdict, Counter
import re
from .exam_live import digest
from .ratio_sections import sections
from .exam_precedent_sources import OPINION
from .auto298_scope import certify

ADVERSE = {"change_review", "distinguished", "limit_review"}
ARTICLE = re.compile(r"제(\d+)조(?:의(\d+))?(?:제(\d+)항)?")
PARA = re.compile(r"제(\d+)항")


def references(raw, index):
    groups = dict(sections(raw))
    s = groups.get(index, groups.get(0, "")).strip(" /")
    s = re.sub(r"\s+", "", s)
    if not s.startswith("형사소송법제"):
        return ()
    out = []
    article = None
    for part in s.split(","):
        if m := ARTICLE.fullmatch(part.removeprefix("형사소송법")):
            article = m[1] + ("-" + m[2] if m[2] else "")
            out.append((article, m[3]))
        elif article and (m := PARA.fullmatch(part)):
            out.append((article, m[1]))
        else:
            return ()
    return tuple(out)


def legislation(book, refs, since):
    # An article without a paragraph number requires every paragraph, even
    # ones that disappeared or were added between identical end versions.
    if not refs:
        return
    needed = set()
    for a, n in refs:
        if n:
            needed.add(a + "." + n)
        else:
            prefix = "cpa." + a + "."
            start = max(
                (v["day"] for v in book.history if v["day"] <= since), default=None
            )
            if not start:
                return
            sets = {
                tuple(sorted(k[4:] for k in v["rows"] if k.startswith(prefix)))
                for v in book.history
                if start <= v["day"] <= book.day
            }
            if len(sets) != 1 or not next(iter(sets)):
                return
            needed.update(next(iter(sets)))
    units = [book.law(key, r".+", since=since) for key in sorted(needed)]
    if units and all(units):
        return units


class Graph:
    def __init__(self, book):
        self.book = book
        self.incoming = defaultdict(list)
        self.counts = Counter()
        for edge in sorted(book.tl.edges):
            later, earlier, section, span, kind, *_ = edge
            if (
                not book.tl.docs[earlier]["day"]
                < book.tl.docs[later]["day"]
                <= book.day
            ):
                raise ValueError("invalid citation dates")
            self.incoming[earlier].append((kind, digest(edge)))
            self.counts[kind] += 1

    def review(self, rule):
        book = self.book
        doc = book.tl.docs[rule.key]
        edges = self.incoming.get(rule.key, ())
        if (
            rule.day > book.day
            or rule.ref in book.tl.held
            or rule.key in book.alerts
            or any(k in ADVERSE for k, _ in edges)
        ):
            return "review", []
        if OPINION.search(doc["summary"]) or re.search(
            "반대의견|다수의견|별개의견|보충의견", doc["summary"]
        ):
            return "opinion", []
        trace = certify(rule, doc)
        if not trace:
            return "summary", []
        refs = references(doc["articles"], trace["item"])
        if not refs:
            return "references", []
        # A rule cannot silently depend on a different or unlisted article.
        for a, sub, n in ARTICLE.findall(rule.frame.stem):
            article = a + ("-" + sub if sub else "")
            if not any(
                x == article and (not n or not para or para == n) for x, para in refs
            ):
                return "references", []
        if re.search(r"(?:형법|소송규칙|특례법|민법|헌법)제", rule.frame.stem):
            return "references", []
        laws = legislation(book, refs, rule.day)
        if not laws:
            return "history", []
        return "accepted", [dict(trace, citations=edges), *laws]
