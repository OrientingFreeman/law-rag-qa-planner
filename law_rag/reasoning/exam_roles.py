"""One-way instantiation of a single unambiguous named party."""

import re
from .exam_clock import PERSON
from .exam_claims import ROLES
from .exam_fact_bindings import SENTENCE
from .exam_auto import normal
from .exam_live import digest

DECLARE = re.compile(rf"({PERSON})(?:은|는)({ROLES})이다")
POSITION = re.compile(rf"({ROLES})({PERSON})(?=은|는|이|가|에게|의|을|를)")
NAME = re.compile(PERSON)


def assignments(passage):
    roles = {}
    for clause in SENTENCE.split(passage.strip()):
        text = normal(clause)
        if m := DECLARE.fullmatch(text):
            roles.setdefault(m[1], set()).add(m[2])
        elif not re.search(r"이라면|인경우|주장|다고|여부|[‘“]|아니|자칭|가정|사칭", text):
            for role, name in POSITION.findall(text):
                roles.setdefault(name, set()).add(role)
    return roles


def instantiate(passage, claim):
    """Do not erase identities from multiparty claims or introduce a new role from a choice."""
    roles = assignments(passage)
    names = set(NAME.findall(claim))
    if len(names) != 1:
        return None
    name = next(iter(names))
    known = roles.get(name, set())
    if len(known) != 1:
        return None
    role = next(iter(known))
    if any(role in v for k, v in roles.items() if k != name):
        return None
    if re.search(
        r"공동|공범|다른|각자|본인|쌍방|대리하여|(?:전|종전|과거의)" + role, normal(claim)
    ):
        return None
    # Require a subject occurrence, not a quoted name or a party as an object.
    m = re.fullmatch(rf"(?:{role}\s*)?{name}(은|는|이|가)\s+(.+)", claim.strip())
    if not m or NAME.search(m[2]):
        return None
    has_final = (ord(role[-1]) - 0xAC00) % 28 != 0
    particle = ("은" if has_final else "는") if m[1] in "은는" else ("이" if has_final else "가")
    return role + particle + " " + m[2], digest([passage, name, role])
