"""377. Require independent, unopposed support for every leaf, including OR."""

from dataclasses import asdict
from .compound_tree import Formula, atom, both, either
from .compound_signed import Support, decide
from .integrated274_proof import validate
from .meaning_norm import proof
from .atom378_sources import current, digest, compile_row
from .atom378_plan import plan


def establish(book, facts, request, index):
    rows = []
    for leaf in request.atoms:
        votes = {}
        for sign, units in facts.get(leaf.key, ()):
            if type(sign) is not bool or not units:
                raise ValueError("invalid source assertion")
            # The final unit is the licensing clause. Recompile it, including
            # all references, before accepting a cached match.
            k = units[-1]["id"]
            data = current(book, k, index)
            if not data or not any(
                a.key == leaf.key and a.sign == sign and evidence == units
                for a, evidence in compile_row(book, k, *data)
            ):
                raise ValueError("changed atomic evidence")
            votes.setdefault(sign, {}).update({digest(u): u for u in units})
        if len(votes) != 1:
            rows.append(("conflict" if votes else "missing", None, ()))
            continue
        sign, bound = next(iter(votes.items()))
        if (
            leaf.relation == "predicate"
            and sign != leaf.sign
            and any(g.direction == "only_if" for g in leaf.args[0])
        ):
            # Restricting permission and restricting prohibition to A are not
            # Boolean complements. Do not invert a necessary condition.
            rows.append(("direction", None, ()))
            continue
        rows.append(("proved", sign == leaf.sign, tuple(bound.values())))
    return rows


def resolve(q, book, facts, index=None):
    if q.day != book.day or not q.text.strip():
        raise ValueError("invalid date or empty proposition")
    if q.context or q.topic or q.goal or q.hold:
        return "scope", None, [], None
    request = plan(q.text)
    if not request:
        return "unsupported", None, [], None
    rows = establish(book, facts, request, index)
    if any(status == "conflict" for status, _, _ in rows):
        return "conflict", request, rows, None
    if any(status != "proved" for status, _, _ in rows):
        return "incomplete", request, rows, None
    method = "atomic_" + request.kind
    scope = digest([q.text, q.day, method])
    keys = [digest(asdict(leaf)) for leaf in request.atoms]
    if len(set(keys)) != len(keys) or not keys:
        raise ValueError("duplicate or empty atom")
    nodes = [atom(k) for k in keys]
    operator = {"and": both, "or": either}[request.operator]
    formula = Formula(nodes[0] if len(nodes) == 1 else operator(*nodes))
    support = []
    units = {}
    for key, (_, value, sources) in zip(keys, rows, strict=True):
        bound = {digest(u): u for u in sources}
        units.update(bound)
        support.append(Support(key, value, tuple(bound), scope))
    derivation = decide(formula, scope, support)
    if not derivation or set(derivation["trace"]) != set(keys):
        raise ValueError("missing atom")
    path = proof(
        q.text,
        method,
        derivation["truth"],
        list(units.values()),
        request=q.key,
        tree=asdict(formula),
        derivation=derivation,
        reading=digest(asdict(request)),
    )
    validate(q, path)
    return "proved", request, rows, path
