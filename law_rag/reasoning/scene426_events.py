"""422. Diagnostic relations only. A fragment cannot attest to an entire claim."""

from dataclasses import dataclass
import re
from .scene426_people import canonical
from .match366_frame import surface

P = r"(\{person\d+\})"
C = r"(\{court\d+\}(?:지방법원항소부|고등법원))"
# Each pattern binds source and target in that order, except where reversed.
LINKS = (
    ("received_from", P + "[이가]" + P + "(?:으로|로)부터[가-힣]{1,8}[을를]받", False),
    ("joint_with", P + "[과와]공동정범", False),
    ("reports_about", P + "(?:으로|로)부터" + P + "의범행에대한진술", False),
    (
        "calls",
        P + "에게그로부터압수한[가-힣]{2,12}[을를]제공하여" + P + "[과와]통화",
        False,
    ),
    ("induces", P + "[이가]" + P + "의범의를유발", False),
    ("arrests", r"(수사기관|경찰관)[이가](?:이를근거로)?" + P + "[을를]체포", False),
    ("in_parallel", C + "[과와]" + C + "에각각계속", False),
    ("owner_event", P + "[이가]" + P + "의[가-힣]{1,12}에참석", False),
    ("confesses", r"(피고인)" + P + "[이가][가-힣·]{1,28}자백", True),
)


@dataclass(frozen=True)
class Link:
    relation: str
    source: str
    target: str


def relations(text):
    s = surface(canonical(text))
    out = []
    for kind, pattern, reverse in LINKS:
        for m in re.finditer(pattern, s):
            a, b = m.groups() if m.lastindex == 2 else ("implicit", m[1])
            out.append(Link(kind, b, a) if reverse else Link(kind, a, b))
    return tuple(out)


def consistency(links):
    if not links:
        return "unmapped"
    if any(x.source == x.target for x in links):
        return "same_participant"
    for first, second in (
        ("reports_about", "calls"),
        ("induces", "arrests"),
        ("received_from", "joint_with"),
    ):
        a = [x for x in links if x.relation == first]
        b = [x for x in links if x.relation == second]
        if a and b:
            if len(a) != 1 or len(b) != 1:
                return "ambiguous"
            if a[0].target != b[0].target or (
                first == "reports_about" and a[0].source != b[0].source
            ):
                return "changed_participant"
    return "mapped"
