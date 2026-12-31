"""300. Link context before comparing individual predicates."""

from dataclasses import dataclass
import re
from .auto298_text import DEPENDENT, NEXT_LIMIT, normalize
from .exam_live import digest

STOP = re.compile(r"(?<=다)[.。](?=\s|$)")
QUALIFIER = re.compile(
    r"^(?:그렇지만|이에반하여|그럼에도|이에반해|다만|단서|특별한사정|반면|그예외|예외|그밖에|한편.{0,60}(?:다만|예외|제외|한정|달리|제한|경우|적용되지)|그렇지|이와달리|단,)|단서에따라|달리정한"
)
REVERSE = re.compile(
    r"^(?:다만|그러나).+(?:경우|때)(?:에|에는|에는그)?(?:그러하지아니하다|그렇지않다|그러하지않다)$"
)


@dataclass(frozen=True)
class Clause:
    start: int
    end: int
    text: str
    link: str
    raw_hash: str


def sentences(item):
    pos = 0
    parts = []
    # A paragraph break in a wrapped sentence is not itself a boundary.
    for m in [*STOP.finditer(item.raw), None]:
        end = m.start() if m else len(item.raw)
        chunk = item.raw[pos:end]
        a = item.start + pos + len(chunk) - len(chunk.lstrip())
        pos = m.end() if m else end
        raw = chunk.strip()
        if not raw:
            continue
        s = normalize(raw)
        if REVERSE.search(s):
            link = "explicit_exception"
        elif QUALIFIER.search(s) or NEXT_LIMIT.search(raw):
            link = "qualification"
        elif DEPENDENT.search(s):
            link = "dependent"
        else:
            link = "root"
        parts.append(Clause(a, a + len(raw), s, link, digest(raw)))
    return tuple(parts)


def groups(item):
    """Keep the ordered qualifications with the parent. Orphan clauses cannot testify."""
    group = []
    for part in sentences(item):
        if part.link == "root" and group:
            yield tuple(group)
            group = []
        group.append(part)
    if group:
        yield tuple(group)


def blocks_projection(parts):
    # Even distant qualifications can refer to the first rule in a summary item.
    return any(p.link in ("explicit_exception", "qualification") for p in parts)


def attached(rows, i):
    if i + 1 == len(rows):
        return False
    s = rows[i + 1].text
    return bool(
        QUALIFIER.search(s)
        or REVERSE.search(s)
        or re.match("^(?:그러나|그경우|이경우|그렇다고|다만|이때|이에따라)", s)
    )
