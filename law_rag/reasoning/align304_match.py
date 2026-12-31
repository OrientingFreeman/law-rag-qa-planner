"""303. Compare complete propositions and retain the evidence surrounding a match."""

from collections import Counter, defaultdict
from dataclasses import dataclass
import re
from .auto298_scope import Rule
from .auto298_frame import parse
from .auto298_text import paragraphs
from .auto298_graph import references, legislation, ARTICLE
from .align304_sections import restore, references_for
from .align304_context import groups, blocks_projection, attached
from .align304_logic import proposition, compare, structure
from .exam_live import digest
from .exam_precedent_sources import OPINION


@dataclass(frozen=True)
class View:
    layout: object
    items: tuple
    reasons: tuple


def view(doc):
    layout = restore(doc["summary"])
    items = []
    for item in layout.items:
        packets = tuple(groups(item))
        parts = tuple(p for group in packets for p in group)
        for group in packets:
            if group[0].link != "root":
                continue
            main = group[0]
            tail = tuple(p.text for p in group[1:])
            items.append((item, main, proposition(main.text, tail), parts))
    return View(layout, tuple(items), paragraphs(doc))


def witness(p, v):
    labels = Counter()
    choices = []
    for item, part, other, parts in v.items:
        relation = compare(p, other)
        labels[relation] += 1
        if relation == "equivalent":
            choices.append((item, part, parts))
    if labels["contradiction"]:
        return "contradiction", None
    if len(choices) > 1:
        return "duplicate", None
    if not choices:
        return (
            next(
                (k for k in ("forward", "reverse", "conditional") if labels[k]),
                "insufficient",
            ),
            None,
        )
    item, part, parts = choices[0]
    if len(parts) > 1:
        if p.tail:
            if len(parts) != 1 + len(p.tail):
                return "neighbor", None
        else:
            # Do not infer from an isolated sentence cut out of a longer item.
            # The whole sequence must also be visible in the reasons.
            if blocks_projection(parts) or any(x.link != "root" for x in parts):
                return "neighbor", None
            seq = [x.text for x in parts]
            body = [r.text for r in v.reasons]
            if not any(body[i : i + len(seq)] == seq for i in range(len(body))):
                return "context", None
    return "matched", dict(
        item=item.number,
        summary=digest(item.raw),
        section=item.stamp,
        clause=[part.start, part.end, part.raw_hash],
        neighbors=[x.raw_hash for x in parts],
        layout=v.layout.state,
    )


def statute(book, doc, n, s):
    refs = references(references_for(doc["articles"], n), 0)
    if not refs or re.search(r"(?:형법|소송규칙|특례법|민법|헌법)제", s):
        return "references", []
    for a, sub, para in ARTICLE.findall(s):
        article = a + ("-" + sub if sub else "")
        if not any(k == article and (not para or not m or para == m) for k, m in refs):
            return "references", []
    units = legislation(book, refs, doc["day"])
    return ("accepted", units) if units else ("history", [])


def trace(rule, p, graph, doc, evidence):
    return dict(
        rule.trace(),
        document=digest(doc),
        citations=graph.incoming.get(rule.key, ()),
        proposition=p.trace(),
        **evidence,
    )


class Alignment:
    def __init__(self, index):
        self.index = index
        self.views = {k: view(index.book.tl.docs[k]) for k in index.candidates}
        self.positions = {
            k: {row.start: i for i, row in enumerate(v.reasons)}
            for k, v in self.views.items()
        }
        self.pool = defaultdict(list)
        self.signs = defaultdict(set)
        self.seen = Counter()
        for group in index.index.values():
            for r, state, _ in group:
                p = self.parse(r)
                self.seen[r.key, p.key] += 1
                self.signs[p.key].add(p.frame.sign)
                if state not in ("review", "opinion"):
                    self.pool[p.key].append(r)

    def parse(self, r):
        raw = self.index.book.tl.docs[r.key]["body"][r.start : r.end]
        if digest(raw) != r.raw_hash:
            raise ValueError("unbound rule")
        return proposition(raw) or structure(r.frame)

    def initial(self, r, p):
        v = self.views[r.key]
        if len(self.signs[p.key]) != 1:
            return "disputed", []
        if self.seen[r.key, p.key] != 1:
            return "duplicate", []
        if attached(v.reasons, self.positions[r.key][r.start]):
            return "neighbor", []
        book = self.index.book
        doc = book.tl.docs[r.key]
        if not v.layout.items:
            if v.layout.state != "missing":
                return v.layout.state, []
            ev = dict(item=0, layout="missing", summary=None)
        else:
            status, ev = witness(p, v)
            if not ev:
                return status, []
        status, laws = statute(book, doc, ev["item"], p.frame.stem)
        if not laws:
            return status, []
        return ("missing" if ev["layout"] == "missing" else "accepted"), [
            trace(r, p, self.index.graph, doc, ev),
            *laws,
        ]

    def certify(self, r, state):
        p = self.parse(r)
        if state in ("review", "opinion"):
            return p, state, []
        status, units = self.initial(r, p)
        if status != "missing":
            return p, status, units
        # An empty summary needs a separate, independently licensed full witness.
        book = self.index.book
        doc = book.tl.docs[r.key]
        for peer in sorted(self.pool[p.key], key=lambda t: (t.key, t.start)):
            other = book.tl.docs[peer.key]
            if (
                peer.ref == r.ref
                or other["body"] == doc["body"]
                or peer.key in book.tl.neighbors[r.key]
                or peer.ref in doc["body"]
                or r.ref in other["body"]
            ):
                continue
            ok, extra = self.initial(peer, p)
            if ok == "accepted":
                return p, "accepted", units + extra
        return p, "missing", []


def combined(doc, key, graph):
    """New forms and parent-with-exception pairs, outside the legacy denominator."""
    if (
        doc["ref"] in graph.book.tl.held
        or key in graph.book.alerts
        or OPINION.search(doc["summary"])
        or re.search("반대의견|다수의견|별개의견|보충의견", doc["summary"])
    ):
        return
    if not doc["summary"]:
        return
    v = view(doc)
    for i, row in enumerate(v.reasons):
        if row.kind != "principle":
            continue
        if (
            not parse(row.text)
            and not attached(v.reasons, i)
            and not re.search("단서|달리정한|전단에서|후단에서", row.text)
        ):
            p = proposition(row.text)
            if p:
                status, ev = witness(p, v)
                if ev and sum(proposition(x.text) == p for x in v.reasons) == 1:
                    status, laws = statute(graph.book, doc, ev["item"], row.text)
                    if laws:
                        r = Rule(
                            key,
                            doc["ref"],
                            doc["day"],
                            row.start,
                            row.end,
                            row.fingerprint,
                            p.frame,
                        )
                        yield p, r, [trace(r, p, graph, doc, ev), *laws]
        if i + 1 == len(v.reasons):
            continue
        following = v.reasons[i + 1]
        if (
            row.kind != "principle"
            or not following.text.startswith(("다만", "그러나"))
            or attached(v.reasons, i + 1)
        ):
            continue
        if following.kind != "dependent" or not following.text.endswith("다"):
            continue
        p = proposition(row.text, (following.text,))
        if not p or sum(x.text == row.text for x in v.reasons) != 1:
            continue
        status, ev = witness(p, v)
        if not ev:
            continue
        status, laws = statute(graph.book, doc, ev["item"], row.text + following.text)
        if not laws:
            continue
        raw = doc["body"][row.start : following.end]
        r = Rule(
            key, doc["ref"], doc["day"], row.start, following.end, digest(raw), p.frame
        )
        yield p, r, [trace(r, p, graph, doc, ev), *laws]
