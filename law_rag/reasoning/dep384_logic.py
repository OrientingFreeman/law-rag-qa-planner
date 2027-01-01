"""382. Compile intact ordered conditions and individually signed consequences."""

from dataclasses import asdict, dataclass
import re
from .dep384_events import ordered
from .match366_frame import digest, surface
from .logic_tree import split_outer

# Only explicit pairs in the same family can disagree. A prohibition does
# not stand for lack of a duty. Direction remains part of the proposition.
PAIRS = (
    ("permission", "할수있다", "할수없다"),
    ("possibility", "될수있다", "될수없다"),
    ("duty", "하여야한다", "할필요가없다"),
    ("allowed", "허용된다", "허용되지않는다"),
    ("status", "인정된다", "인정되지않는다"),
    ("class", "에해당한다", "에해당하지않는다"),
    ("valid", "효력이있다", "효력이없다"),
    ("reach", "미친다", "미치지않는다"),
    ("violation", "위배된다", "위배되지않는다"),
    ("unlawful", "위법하다", "위법하지않다"),
    ("need", "있어야한다", "있을필요가없다"),
    ("identity", "동일하다", "동일하지않다"),
    ("view", "볼수있다", "볼수없다"),
)
ALIASES = (
    ("하여야할필요는없다", "할필요가없다"),
    ("할필요는없다", "할필요가없다"),
    ("할의무가없다", "할필요가없다"),
    ("할의무가있다", "하여야한다"),
    ("해야한다", "하여야한다"),
    ("할수는없다", "할수없다"),
    ("되지아니한다", "되지않는다"),
    ("하지아니한다", "하지않는다"),
    ("미치지아니한다", "미치지않는다"),
)
GUARDS = re.compile(
    r"경우에한하여|경우에만|때에한하여|때에만|경우에는|때에는|경우에도|때에도|경우라도|경우는|(?<=한)경우,|(?<=된)경우,|더라도|다면"
)
JOIN = re.compile(
    r"(?P<suffix>할수있|할수없|하여야하|해야하|허용되|인정되|해당하|위배되)(?:으며|며|고|지만|으나),?|다\.(?P<link>그리고|또는)"
)
UNSAFE = re.compile(
    r"다만|예외|불구하|전항|전조|준용|[甲乙丙丁A-Z]|[“”‘’「」!?;①-⑳]|제\d+조|이사건|원심|판시와같|별개의견|이하같|반대의견|단서"
)
COMPLEX = re.compile(
    r"되나|하지만|하나,|하며|하고,|면서도|거나|또는|및|아니면|하였으나|있으나|없으나|이지만|필요는없고|수도있고|그리고|그러나|반면|다\."
)
BLOCK_SIGN = re.compile(
    r"오직|만을|한하여|한정|경우에만|때에만|항상|반드시|무조건|모두|각각|전부|외에는|라하더라도|하지않|아니|금지|없|못|부정|불허|만이|서만|가장"
)


@dataclass(frozen=True)
class Literal:
    guards: tuple
    family: str
    sign: bool
    body: str
    action: str
    roles: tuple
    invertible: bool

    def keys(self):
        yield ("text", self.guards, self.family, self.body)
        if self.roles:
            yield ("roles", self.guards, self.family, self.action, self.roles)


@dataclass(frozen=True)
class Formula:
    operator: str
    effects: tuple
    kind: str = "dependency"

    @property
    def stamp(self):
        return digest(asdict(self))


def literal(raw):
    s = surface(raw)
    if not s or UNSAFE.search(s) or COMPLEX.search(s):
        return
    guards = []
    offset = 0
    for m in split_outer(s, GUARDS):
        text = s[offset : m.start()]
        if not text or len(guards) >= 3 or re.search(r"[.!?]", text):
            return
        marker = m[0]
        rel = (
            "only_if"
            if marker.endswith(("만", "한하여"))
            else (
                "even_if"
                if marker.endswith(("에도", "라도"))
                else "hypothesis" if marker == "다면" else "if"
            )
        )
        # Preserve the tense and wording of each antecedent.
        guards.append((text, rel))
        offset = m.end() + int(
            not marker.endswith(",") and s[m.end() :].startswith(",")
        )
    tail = s[offset:]
    for a, b in ALIASES:
        if tail.endswith(a):
            tail = tail[: -len(a)] + b
            break
    matches = [
        (family, sign, end)
        for family, yes, no in PAIRS
        for sign, end in ((True, yes), (False, no))
        if tail.endswith(end)
    ]
    if len(matches) != 1:
        return
    family, sign, end = matches[0]
    body = tail[: -len(end)]
    if len(body) < 3 or re.search(r"[.?!]|^,|,$", body):
        return
    roles = ()
    action = ""
    # Reordering requires a complete dependency parse of every argument.
    # When spacing is absent the exact surface key is still available.
    if not guards and family in ("permission", "duty"):
        compact_end = next(
            (x for x in (end, *(a for a, b in ALIASES if b == end)) if s.endswith(x)),
            None,
        )
        if compact_end:
            offsets = [i for i, c in enumerate(raw) if not c.isspace()]
            if raw.rstrip().endswith("."):
                offsets.pop()
            fragment = raw[: offsets[-len(compact_end)]].strip().split()
            if len(fragment) >= 3 and re.fullmatch("[가-힣]{2,10}", fragment[-1]):
                roles = ordered(" ".join(fragment[:-1])) or ()
                if roles:
                    action = fragment[-1]
    safe = not BLOCK_SIGN.search(s[:offset] + body) and all(
        r == "if" for _, r in guards
    )
    return Literal(tuple(guards), family, sign, body, action, roles, safe)


def compile_text(raw, *, authority=False):
    if not raw.strip() or len(raw) > 1200:
        return
    s = surface(raw)
    try:
        joins = split_outer(s, JOIN)
    except ValueError:
        return
    if not joins:
        item = literal(raw)
        return Formula("and", (item,)) if item else None
    if len(joins) > 5:
        return
    ops = {"or" if m["link"] == "또는" else "and" for m in joins}
    if len(ops) != 1 or (authority and "or" in ops):
        return
    parts = []
    pos = 0
    for m in joins:
        stem = m["suffix"] or ""
        if stem.endswith("하"):
            stem = stem[:-1] + "한"
        elif stem.endswith("되"):
            stem = stem[:-1] + "된"
        parts.append(s[pos : m.start()] + stem + "다")
        pos = m.end()
    parts.append(s[pos:])
    if any(not p or p.startswith(("그", "이를", "또한", "그러한")) for p in parts):
        return
    leaves = tuple(literal(p) for p in parts)
    if not all(leaves):
        return
    # Do not project an implicit condition or a dangling subject onto a
    # following clause. Both clauses must state their scope and topic.
    if len({x.guards for x in leaves}) != 1 or any(
        not re.search(r"[가-힣]{2,}(?:은|는|이|가)", x.body) for x in leaves
    ):
        return
    if len({next(x.keys()) for x in leaves}) != len(leaves):
        return
    return Formula(ops.pop(), leaves)
