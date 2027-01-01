"""451. A lossless antecedent sequence with directional, clause-local features."""

import re
from dataclasses import dataclass
from .clause420_split import outside, Clause
from .clause420_scope import local
from .match366_frame import surface

BOUNDARY = re.compile(
    r"(?P<only>경우에한하여|경우에만|때에만|때에한하여)"
    r"|(?P<even>경우에도|경우라도|때에도|때라도|하더라도|더라도)"
    r"|(?P<ordinary>경우에는|경우는|경우에(?!따라|한)|경우(?![에의가를라로])|때에는|때에(?!따라|한)|다면|라면|(?<=하)면(?!된다$)|(?<=되)면(?!된다$))"
    r"|(?P<exception>다만|단,|제외하고|불구하고)"
    r"|(?P<sequence>한다음|한후|된후|은다음)"
)
INVALID = re.compile(
    r"^(?:다만|단,|예외적으로|항상|원칙적으로)|[“”‘’『』\"'?!;]|(?:이사건|전항|전조|다음각|각호|준용)"
)
ALTERNATIVES = re.compile(r"또는|거나|혹은|내지")
JOINED = re.compile(
    r"하여야하고|해야하고|할수있고|할수없고|허용되고|(?:있|없)으며|으로서|그러므로|하므로|이므로|으므로"
)


@dataclass(frozen=True)
class Frame:
    parts: tuple

    @property
    def tail(self):
        return self.parts[-1].clause.body

    @property
    def path(self):
        return tuple(p.clause.relation for p in self.parts[:-1])

    @property
    def reconstructed(self):
        return "".join(p.clause.body + p.clause.marker for p in self.parts)


def frame(raw):
    s = surface(raw)
    if not s or len(s) > 750 or INVALID.search(s):
        return
    try:
        mask = outside(s)
    except ValueError:
        return
    parts = []
    pos = 0
    for m in BOUNDARY.finditer(mask):
        end = m.end() + int(s[m.end() :].startswith(","))
        if len(parts) >= 8 or m.start() - pos < 2:
            return
        parts.append(
            local(Clause(pos, end, s[pos : m.start()], s[m.start() : end], m.lastgroup))
        )
        pos = end
    if (
        not parts
        or len(s) - pos < 3
        or not any(p.clause.relation in ("ordinary", "even", "only") for p in parts)
    ):
        return
    parts.append(local(Clause(pos, len(s), s[pos:], "", "result")))
    return Frame(tuple(parts))


def condition(p):
    c = p.clause
    t = c.body + c.marker.rstrip(",")
    if c.relation == "ordinary":
        t = re.sub(r"경우(?:에는|는|에)?$", "경우", t)
        t = re.sub(r"때(?:에는|에)$", "때", t)
        t = re.sub("하였다면$", "한경우", t)
        t = re.sub("되었다면$", "된경우", t)
    return (c.relation, t, p.actors, p.recipients, p.negative, p.timing, p.limits)


def conditions(f):
    return tuple(condition(p) for p in f.parts[:-1])


def flags(f):
    if not f:
        return ()
    cues = set(f.path)
    if len(f.path) > 1:
        cues.add("nested")
    if any(p.negative for p in f.parts[:-1]):
        cues.add("negative_premise")
    if any(p.timing for p in f.parts):
        cues.add("time")
    if len({a for p in f.parts for a in p.actors}) > 1:
        cues.add("multiple_actors")
    if ALTERNATIVES.search(f.reconstructed):
        cues.add("alternative")
    if JOINED.search(f.tail):
        cues.add("multiple_effects")
    return tuple(sorted(cues))
