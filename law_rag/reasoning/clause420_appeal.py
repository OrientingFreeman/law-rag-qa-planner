"""418. Scoped mixed-verdict review. Do not infer disposition from appeal success."""

from dataclasses import dataclass
import re
from .dep384_logic import Formula
from .match366_frame import surface
from .clause420_scope import analyze
from .ratio396_spans import clauses
from .bridge328_index import current

GROUP = r"형법제37조전단의경합범"
DEFINITION = "판결이확정되지아니한수개의죄"
PART = r"(?:유죄|무죄)"
START = re.compile(
    GROUP
    + r"(?:\("
    + DEFINITION
    + r"\))?에대하여항소심이일부(?:는)?유죄,일부(?:는)?무죄의판결을"
)
BOTH = re.compile(
    r"그판결에대하여(?:피고인(?:과|및)검사|검사(?:와|및)피고인)(?:모두|쌍방이)상고(?:를제기)?"
)
SUCCESS = re.compile(
    r"(?:유죄부분에대한피고인의상고는이유없고,?)?무죄부분에대한검사의상고만이유있는"
)
SINGLE = re.compile(r"대법원은(" + PART + r")부분만(?:을)?파기(?:하면된다|하여야한다)")
JOINT = re.compile(
    r"대법원은(유죄|무죄)부분(?:도|을)(무죄|유죄)부분과함께파기하여야한다"
)
TITLE = re.compile(
    GROUP
    + r"에대하여일부유죄,일부무죄를선고한항소심판결에대하여쌍방이상고를제기하였으나,?무죄부분에대한검사의상고만이유있는경우,그파기범위\(=유·무죄부분전부\)"
)
RULE = re.compile(
    r"수개의범죄사실에대하여항소심이일부는유죄,일부는무죄의판결을하고,?"
    r"그판결에대하여피고인및검사쌍방이상고를제기하였으나,?"
    r"유죄부분에대한피고인의상고는이유없고,?무죄부분에대한검사의상고만이유있는경우,"
    r"항소심이유죄로인정한죄와무죄로인정한죄가"
    + GROUP
    + r"관계에있다면항소심판결의유죄부분도무죄부분과함께파기되어야한다"
)


@dataclass(frozen=True)
class Disposition:
    portion: str
    reverse: bool


def read(raw):
    parts = analyze(raw)
    if tuple(p.clause.relation for p in parts) != ("and", "contrast", "if", "result"):
        return
    first, both, outcome, last = (p.clause for p in parts)
    s = first.body.replace("「형법」", "형법")
    if not (
        START.fullmatch(s)
        and first.marker.rstrip(",") == "하고"
        and BOTH.fullmatch(both.body)
        and both.marker.rstrip(",") == "하였으나"
        and SUCCESS.fullmatch(outcome.body)
        and outcome.marker.rstrip(",") in ("경우", "경우에는")
    ):
        return
    if m := SINGLE.fullmatch(last.body):
        wanted = {m[1]}
    elif (m := JOINT.fullmatch(last.body)) and m[1] != m[2]:
        wanted = set(m.groups())
    else:
        return
    return Formula(
        "and",
        tuple(Disposition(x, x in wanted) for x in ("유죄", "무죄")),
        "appeal_scope",
    )


def anchor(index, fields, doc, units):
    if not {"criminal.37.0", "cpa.383.0", "cpa.391.0"} <= {u["id"] for u in units}:
        return
    edition = current(index.laws, "criminal", index.book.day)
    if not edition or not surface(
        edition.rows.get("37.0", {}).get("text", "")
    ).startswith(DEFINITION + "또는"):
        return
    if not TITLE.fullmatch(surface(fields["issue"].raw)):
        return
    note = surface(fields["summary"].raw)
    if not RULE.fullmatch(note):
        return
    exact = [p for p in clauses(doc) if p.kind == "principle" and p.text == note]
    if len(exact) == 1:
        return exact[0], tuple(Disposition(x, True) for x in ("유죄", "무죄"))
