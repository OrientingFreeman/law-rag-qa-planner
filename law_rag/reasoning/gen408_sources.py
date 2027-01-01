"""406. Bind intact statutory clauses or corroborated court statements, never hit scores."""

from dataclasses import dataclass
import re
from .dep384_logic import compile_text, surface, digest
from .gen408_degree import pair, agree, compare
from .link402_cite import verify
from .link402_quote import constitution
from .ratio396_read import contested
from .ratio396_spans import numbered, clauses
from .route372_scope import statute
from .syntax322_index import usable

ALTERNATE = re.compile(r"할수는(없|있)(으나|고|으며),?")


def read(raw):
    if len(raw) > 1200:
        return
    dual = pair(raw)
    if dual:
        return dual
    s = surface(raw).replace("에대해서는", "에대하여는")
    s = ALTERNATE.sub(r"할수\1\2,", s)
    f = compile_text(s)
    if not f or f.operator != "and":
        return
    if len(f.effects) > 1 and any(
        re.search(
            r"^(?:위|해당|이러한|그|이를|또한|전술)|경우|때에는|다만|오직|그에|이에|이때",
            e.body,
        )
        or e.guards
        for e in f.effects
    ):
        return
    return f


@dataclass(frozen=True)
class Authority:
    note: object
    reason: object
    units: tuple

    def compare(self, f, leaf):
        if self.note.kind != f.kind:
            return "structure", None
        if f.kind == "degree":
            value = compare(leaf, self.note, self.reason)
            return ("effect" if value is None else "bound"), value
        ref = self.note.effects[0]
        if ref.guards != leaf.guards:
            return (
                "condition"
                if (ref.family, ref.body) == (leaf.family, leaf.body)
                else "structure"
            ), None
        if (ref.family, ref.body) != (leaf.family, leaf.body):
            return ("effect" if ref.guards else "structure"), None
        if leaf.sign != ref.sign and not (ref.invertible and leaf.invertible):
            return "restriction", None
        return "bound", leaf.sign == ref.sign


def inspect(index, h):
    if h.lane == "law":
        data = statute(index, h.key)
        if not data or not usable(data[0]):
            return "dependent_law", None
        raw = data[0]["text"]
        if digest(raw) != h.stamp:
            raise ValueError("changed statute")
        if h.key.startswith("jury.") and "국민참여재판" not in surface(raw):
            return "jurisdiction", None
        f = read(raw)
        if not f or len(f.effects) != 1:
            return "law_structure", None
        return "intact_law", Authority(f, None, (data[1],))
    d = index.book.tl.docs.get(h.key)
    if not d or contested(d, index, h.key):
        return "review", None
    fields = numbered(d, h)
    if not fields or not fields["summary"]:
        return "incomplete_sections", None
    note = pair(fields["summary"].raw)
    if not note:
        return "other_holding", None
    state, refs = verify(index, fields["articles"].raw, d["day"], constitution)
    if not refs:
        return state, None
    matches = []
    for p in clauses(d):
        if p.kind != "principle":
            continue
        f = pair(p.text, reason=True)
        if agree(fields["issue"].raw, note, f):
            matches.append((p, f))
    if len(matches) != 1:
        return "crosscheck", None
    p, f = matches[0]
    unit = dict(
        id=h.key,
        day=d["day"],
        ref=d["ref"],
        document=digest(d),
        hash=p.raw_hash,
        span=[p.start, p.end],
        sections={k: v.stamp for k, v in fields.items()},
        binding=digest([note.stamp, f.stamp]),
    )
    return "corroborated_pair", Authority(note, f, (unit, *refs))


def lookup(f, leaf, sources):
    signs = set()
    units = {}
    reasons = set()
    for source in sources:
        state, value = source.compare(f, leaf)
        reasons.add(state)
        if value is not None:
            signs.add(value)
            units.update((digest(u), u) for u in source.units)
    if len(signs) > 1 or "restriction" in reasons:
        return ("conflict" if len(signs) > 1 else "restriction"), None, (), ()
    if not signs:
        reason = next((s for s in ("condition", "effect") if s in reasons), "missing")
        return reason, None, (), ()
    return "bound", signs.pop(), tuple(units[k] for k in sorted(units)), (f.kind,)
