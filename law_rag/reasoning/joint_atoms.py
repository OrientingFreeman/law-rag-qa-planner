"""Closed coordination grammar with offsets into the original proposition."""

from dataclasses import dataclass
import re

from .exam_claims import ROLES
from .exam_live import digest
from .exam_modality import standard
from .joint_meaning import normalize

JOIN = re.compile(
    r"(?P<end>있|없|하|되)(?:으며|며|고|지만),?\s+|(?<=다)\.\s*(?P<link>그리고|또한|그러나|다만|단|또는)[,，]?\s+"
)
TOPIC = re.compile(rf"^(?:{ROLES})[은는이가]\s+")
LIMIT = re.compile(
    "경우|때에는|때에만|라면|한하여|위하여|불구하고|예외|제외|따라서|다고|[“”‘’]|여부|주장|아니면"
)
DEPENDENT = re.compile(
    r"^(?:이때|이경우|그경우|이를|이에|그때|그러한|이러한|그러하지|그결정|위와같)"
)


@dataclass(frozen=True)
class Atom:
    text: str
    start: int
    end: int

    def trace(self, original):
        return dict(
            span=[self.start, self.end],
            quote=digest(original[self.start : self.end]),
            reading=digest(self.text),
        )


@dataclass(frozen=True)
class Group:
    op: str
    parts: tuple
    paired: bool

    def evaluate(self, values):
        if len(values) != len(self.parts):
            raise ValueError("incomplete atom vector")
        if any(type(v) is not bool for v in values):
            return None
        return all(values) if self.op == "and" else any(values)


def split(text):
    """An unbound proviso is only comparable as a complete pair in original order."""
    matches = list(JOIN.finditer(text))
    if not 1 <= len(matches) <= 3:
        return None
    parts = []
    ops = set()
    paired = False
    start = 0
    for m in matches:
        end = m.start() + int(bool(m["end"]))
        raw = text[start:end].strip()
        if m["end"] and not re.search(
            r"(?:수\s*있|수\s*없|효력[이가]\s*없|해야\s*하|하여야\s*하|한다는\s*것은\s*아니|된다|없|있)$",
            raw,
        ):
            return None
        parts.append(
            Atom(raw[:-1] + "한다" if raw.endswith("하") else raw + "다", start, end)
            if m["end"]
            else Atom(raw, start, end)
        )
        ops.add("or" if m["link"] == "또는" else "and")
        paired |= m["link"] in ("단", "다만", "그러나") or "지만" in m[0]
        start = m.end()
    parts.append(Atom(text[start:].strip(), start, len(text)))
    if len(ops) > 1 or paired and len(parts) != 2:
        return None
    for atom in parts:
        s = standard(atom.text)
        if (
            len(s) < 7
            or not s.endswith("다")
            or LIMIT.search(s)
            or DEPENDENT.search(s)
            or not normalize(atom.text)
        ):
            return None
        if not paired and not TOPIC.match(atom.text):
            return None
    return Group(ops.pop(), tuple(parts), paired)


def compose(original, group, proof_lists):
    """Consume all packets before deciding, even for false AND and true OR."""
    if len(proof_lists) != len(group.parts):
        raise ValueError("missing atom")
    atoms = []
    values = []
    sources = {}
    for atom, paths in zip(group.parts, proof_lists, strict=True):
        votes = set()
        for p in paths:
            if type(p["truth"]) is not bool or not p["ids"]:
                raise ValueError("unsupported atom")
            votes.add(p["truth"])
            for k, h, t in zip(p["ids"], p["hashes"], p["trace"], strict=True):
                if k != t["id"] or not h or k in sources and h != sources[k][0]:
                    raise ValueError("detached atom")
                sources[k] = (h, t)
        values.append(next(iter(votes)) if len(votes) == 1 else None)
        atoms.append(dict(atom.trace(original), truth=values[-1], paths=paths))
    value = group.evaluate(values)
    if value is None:
        return None
    return dict(
        method="all_atoms189",
        truth=value,
        ids=list(sources),
        hashes=[v[0] for v in sources.values()],
        trace=[v[1] for v in sources.values()],
        atoms=atoms,
        operator=group.op,
        paired=group.paired,
    )
