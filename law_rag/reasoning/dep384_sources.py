"""383. Compare the same signed structures on both sides of the evidence boundary."""

from collections import defaultdict
from dataclasses import asdict
from .dep384_logic import compile_text, digest, surface
from .route372_court import Court
from .route372_scope import statute
from .route372_rank import provisions
from .syntax322_index import usable
from .compound_tree import Formula, atom, both, either
from .compound_signed import Support, decide
from .meaning_norm import proof
from .integrated274_proof import validate


def court_reading(raw, *, authority):
    # The reason reader compacts the judgment. Use the identical token policy
    # for corroborating numbered headnotes. No title can settle the question.
    return compile_text(surface(raw), authority=authority)


def licensed(index, key):
    data = statute(index, key)
    if not data or not usable(data[0]):
        return
    raw = data[0]["text"]
    # A special act's jurisdiction is not implicit in an ordinary request.
    if key.startswith("jury.") and "국민참여재판" not in surface(raw):
        return
    reading = compile_text(raw, authority=True)
    if reading:
        return reading, (data[1],)


class Evidence:
    def __init__(self, index):
        self.index = index
        self.facts = defaultdict(list)
        self.court = Court(index, court_reading)
        for key in sorted(k for k, _ in provisions(index)):
            data = licensed(index, key)
            if not data:
                continue
            reading, units = data
            for leaf in reading.effects:
                for form in leaf.keys():
                    self.facts[form].append((leaf, units))

    def lookup(self, leaf, cases):
        keys = set(leaf.keys())
        candidates = []
        for key in sorted(keys):
            for matched, units in self.facts.get(key, ()):
                data = licensed(self.index, units[0]["id"])
                if not data or data[1] != units or matched not in data[0].effects:
                    raise ValueError("unbound statutory comparison")
                candidates.append((matched, units, key[0]))
        for other, units in cases:
            if next(other.keys()) in keys:
                key = units[0]["id"]
                if digest(self.index.book.tl.docs[key]) != units[0]["document"]:
                    raise ValueError("changed opinion")
                candidates.append((other, units, "text"))
        if not candidates:
            return "missing", None, (), ()
        signs = {match.sign for match, _, _ in candidates}
        if len(signs) != 1:
            return "conflict", None, (), ()
        sign = signs.pop()
        if sign != leaf.sign and not (
            leaf.invertible and all(m.invertible for m, _, _ in candidates)
        ):
            return "restriction", None, (), ()
        refs = {digest(u): u for _, units, _ in candidates for u in units}
        methods = tuple(sorted({method for _, _, method in candidates}))
        return "bound", sign == leaf.sign, tuple(refs[k] for k in sorted(refs)), methods

    def evaluate(self, q):
        if q.day != self.index.book.day or not q.text.strip():
            raise ValueError("invalid proposition")
        if q.hold or q.context or q.topic or q.goal:
            return "scope", None, [], None
        formula = compile_text(q.text)
        if not formula:
            return "unsupported", None, [], None
        # Search both candidate sets. Ranking orders inspection, not truth.
        ranks = self.index.ranker.rank(q)
        pool = set(dict(ranks)) | set(self.index.candidates[q][1])
        cases = []
        for key in sorted(k for k in pool if k.startswith("p")):
            for reading, units in self.court.inspect(key)[2]:
                cases.extend((item, units) for item in reading.effects)
        rows = [self.lookup(leaf, cases) for leaf in formula.effects]
        for reason in ("conflict", "restriction", "missing"):
            if any(s == reason for s, *_ in rows):
                return reason, formula, rows, None
        return "proved", formula, rows, combine(q, formula, rows)


def combine(q, formula, rows):
    if formula != compile_text(q.text):
        raise ValueError("different claim")
    method = "dependency_alignment"
    scope = digest([q.text, q.day, method])
    units = {}
    leaves = []
    supports = []
    for effect, (state, value, refs, methods) in zip(
        formula.effects, rows, strict=True
    ):
        if state != "bound" or type(value) is not bool or not methods or not refs:
            raise ValueError("incomplete semantic proof")
        key = digest(asdict(effect))
        sources = {digest(u): u for u in refs}
        units.update(sources)
        leaves.append(atom(key))
        supports.append(Support(key, value, tuple(sources), scope))
    op = {"and": both, "or": either}[formula.operator]
    tree = Formula(leaves[0] if len(leaves) == 1 else op(*leaves))
    result = decide(tree, scope, supports)
    if not result or len(result["trace"]) != len(leaves):
        raise ValueError("incomplete or duplicate effect")
    p = proof(
        q.text,
        method,
        result["truth"],
        list(units.values()),
        request=q.key,
        tree=asdict(tree),
        derivation=result,
        reading=formula.stamp,
        alignment=[r[3] for r in rows],
    )
    validate(q, p)
    return p
