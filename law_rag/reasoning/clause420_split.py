"""415. A lossless partition of the normalized statement, prior to proof."""

from dataclasses import dataclass
import re
from .match366_frame import surface

PAIR = {
    "(": ")",
    "[": "]",
    "「": "」",
    "『": "』",
    "“": "”",
    "‘": "’",
    '"': '"',
    "'": "'",
}
CONNECT = re.compile(
    r"(?P<only>경우에한하여|경우에만|때에만|때에한하여)"
    r"|(?P<even>경우라도|경우에도|때에도|더라도|(?<=기)라도)"
    r"|(?P<if_>경우에는|경우는|경우에(?!따라)|경우(?![의를가로에])|때에는|때에(?!따라)|다면|라면|(?<=하)면(?!된다$)|(?<=되)면(?!된다$))"
    r"|(?P<sequence>한후|한다음|은다음|된후)"
    r"|(?P<contrast>하였으나|되었으나|하지만|되지만|이면서도)"
    r"|(?P<and_>하였으며|되었으며|하였고|하여야하고|(?<=인정)하고|(?<=판결을)하고|(?<=증명)하고)"
    r"|(?P<or_>하였거나|되었거나|거나)"
    r"|(?P<reason>하므로|으므로|있으므로|없으므로)"
    r"|(?P<exception>다만,?)"
    r"|(?P<then>하여,|하고,|하고있고,?)"
)
GUARDS = {"only", "even", "if"}


@dataclass(frozen=True)
class Clause:
    start: int
    end: int
    body: str
    marker: str
    relation: str


def outside(s):
    """Mask quotations, citations and parentheses without shifting offsets."""
    masked = list(s)
    stack = []
    for i, c in enumerate(s):
        if stack and c == stack[-1]:
            stack.pop()
            masked[i] = " "
        elif c in PAIR:
            stack.append(PAIR[c])
            masked[i] = " "
        elif c in PAIR.values():
            raise ValueError("unbalanced group")
        elif stack:
            masked[i] = " "
    if stack:
        raise ValueError("open group")
    return "".join(masked)


def split(raw):
    if not raw.strip() or len(raw) > 1800:
        return ()
    s = surface(raw)
    try:
        mask = outside(s)
    except ValueError:
        return ()
    pos = 0
    parts = []
    for m in CONNECT.finditer(mask):
        if len(parts) >= 14 or m.start() == pos:
            return ()
        end = m.end() + int(s[m.end() :].startswith(","))
        parts.append(
            Clause(
                pos,
                end,
                s[pos : m.start()],
                s[m.start() : end],
                m.lastgroup.rstrip("_"),
            )
        )
        pos = end
    if pos >= len(s):
        return ()
    parts.append(Clause(pos, len(s), s[pos:], "", "result"))
    return tuple(parts)
