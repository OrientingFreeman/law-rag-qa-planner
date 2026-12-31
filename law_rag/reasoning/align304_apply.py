"""303. Expose only fully corroborated matches to the existing conflict checks."""

from collections import Counter, defaultdict
from .auto298_apply import procedural
from .align304_context import groups
from .align304_sections import Item
from .align304_match import Alignment, combined
from .align304_logic import proposition
from .exam_live import digest
from .meaning_norm import proof
from .integrated274_proof import validate


def claim(text):
    packets = tuple(groups(Item(0, 0, len(text), text)))
    if len(packets) != 1 or packets[0][0].link != "root":
        return
    first, *tail = packets[0]
    return proposition(first.text, tuple(x.text for x in tail))


class Aligned:
    def __init__(self, prior, reverse=False):
        self.book = prior.book
        match = Alignment(prior)
        self.index = defaultdict(list)
        self.status = Counter()
        self.transitions = Counter()
        self.layouts = Counter()
        self.additions = Counter()
        signatures = []
        for bucket in prior.index.values():
            for rule, state, _ in bucket:
                p, result, units = match.certify(rule, state)
                self.status[result] += 1
                self.layouts[match.views[rule.key].layout.state] += 1
                self.transitions[state + "_" + result] += 1
                signatures.append((digest(rule.trace()), result, digest(units)))
                if result == "accepted":
                    self.index[p.key].append((p, rule, units))
        for k, doc in sorted(self.book.tl.docs.items(), reverse=reverse):
            if not procedural(doc):
                continue
            for p, r, units in combined(doc, k, prior.graph):
                self.index[p.key].append((p, r, units))
                signatures.append((digest(r.trace()), "combined", digest(units)))
                self.additions["compound" if p.tail else "paraphrase"] += 1
        # New forms must also respect contrary candidates from the original pool.
        for k, bucket in list(self.index.items()):
            if len({p.frame.sign for p, _, _ in bucket} | match.signs[k]) > 1:
                del self.index[k]
                self.additions["disputed"] += len(bucket)
        for group in self.index.values():
            group.sort(key=lambda t: (t[1].key, t[1].start))
        self.manifest = digest(sorted(signatures))

    def prove(self, q):
        if q.day != self.book.day or not q.text.strip():
            raise ValueError("wrong cutoff or empty claim")
        if q.context or q.goal or q.topic or q.hold:
            return [], "scope"
        t = claim(q.text)
        if not t:
            return [], "parse"
        bucket = self.index.get(t.key, ())
        if not bucket:
            return [], "no_match"
        if len({p.frame.sign for p, _, _ in bucket}) > 1:
            return [], "disputed"
        paths = []
        for p, r, units in bucket:
            for u in units:
                if "document" in u and u["document"] != digest(
                    self.book.tl.docs[u["id"]]
                ):
                    raise ValueError("changed document")
            agrees = t.frame.sign == p.frame.sign
            # Negating just the head of a qualified pair is not negating the pair.
            if p.tail and not agrees:
                continue
            path = proof(
                q.text,
                "aligned_holding",
                agrees,
                units,
                request=q.key,
                strict_key=digest(t.key),
                claim=t.trace(),
                authority=p.trace(),
            )
            validate(q, path)
            paths.append(path)
        return paths, "proved" if paths else "compound"
