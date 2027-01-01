"""423. Exhaustive parsing for possibility questions. No defaults for identity."""

from dataclasses import dataclass
import re
from .scene426_people import PERSON, mentions
from .scene426_events import relations, consistency
from .dep384_logic import Formula
from .match366_frame import surface

FRAME = re.compile(
    rf"피고인(?P<who>{PERSON})[이가](?P<count>[가-힣·]{{2,40}})자백(?:하는때에|한경우에|하는경우에),?"
    r"(?P<offer>[가-힣0-9]{2,80})[이가]제출된경우(?:에는|는|에)?,?"
    r"피고인의(?:위|그)?자백에대한보강증거가될수(?P<mode>있|없)다"
)
PROPERTY = r"(?:위조신분증|위조여권|위조면허증|금반지|반지|목걸이|시계)"
COUNT = re.compile(
    rf"({PROPERTY})[을를](제시·?행사|편취|절취|행사|제시)(?:하였다고|한사실을|했다고)"
)
PHYSICAL = re.compile(rf"(그|위|해당)?({PROPERTY})")
PURCHASE = re.compile(
    rf"(피고인|제삼자|제3자)(?:으로|로)부터(그|위)?({PROPERTY})[을를]매입하였다는참고인의진술"
)


@dataclass(frozen=True)
class Offer:
    actor: str
    act: str
    item: str
    source: str
    identity: str
    possible: bool


def parse(text):
    m = FRAME.fullmatch(surface(text))
    if not m:
        return
    people = mentions(text)
    links = relations(text)
    if (
        len(people) != 1
        or consistency(links) != "mapped"
        or len(links) != 1
        or links[0].relation != "confesses"
        or links[0].source != "{" + people[0].identity + "}"
    ):
        return
    evidence = m["offer"]
    count = COUNT.fullmatch(m["count"])
    state = "unknown"
    source = "other"
    item = act = ""
    if count:
        item, act = count.groups()
        act = act.replace("·", "")
        physical = PHYSICAL.fullmatch(evidence)
        sale = PURCHASE.fullmatch(evidence)
        if physical:
            source = "object"
            state = identity(item, *physical.groups())
        elif sale:
            source = "buyer" if sale[1] == "피고인" else "other_seller"
            state = identity(item, sale[2], sale[3])
    elif evidence.endswith("전문진술"):
        source = "hearsay"
    elif evidence.endswith("진술조서"):
        source = "statement_record"
    leaf = Offer(people[0].identity, act, item, source, state, m["mode"] == "있")
    return Formula("and", (leaf,), "potential_corroboration")


def identity(item, pointer, offered):
    if item != offered:
        return "different_description"
    return "same" if pointer else "unresolved"


def barrier(f):
    (x,) = f.effects
    if x.source not in ("object", "buyer"):
        return x.source
    if x.identity != "same":
        return x.identity
    if x.source == "buyer":
        return "transaction_unverified"
    if x.act != "제시행사":
        return "different_act"
    return None
