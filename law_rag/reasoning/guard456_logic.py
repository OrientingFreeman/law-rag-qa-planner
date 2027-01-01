"""452. Compare intact conditions, including the direction of a time boundary."""

import re
from dataclasses import dataclass
from .guard456_frame import frame, conditions, JOINED, ALTERNATIVES
from .effect438_forms import formula
from .match366_frame import surface


@dataclass(frozen=True)
class Leaf:
    guards: tuple
    action: str
    body: str
    positive: bool
    query: str


ENDINGS = {
    "duty": ("하여야한다", "할필요가없다"),
    "permission": ("할수있다", "할수없다"),
    "scope": ("미친다", "미치지않는다"),
    "class": ("해당한다", "해당하지않는다"),
    "allowed": ("허용된다", "허용되지않는다"),
    "recognition": ("인정된다", "인정되지않는다"),
    "cure": ("치유된다", "치유되지않는다"),
    "validity": ("효력이있다", "효력이없다"),
    "status": ("위법하다", "위법하지않다"),
}
UNSAFE = re.compile(
    r"[.();甲乙丙丁A-Z「」]|사례|사항중|뿐만|라하여|이상으로|경우에따라|다만|반드시|원칙|불구|단서|제외|예외|한정|추정|간주|(?:^|,)단,|제\d+조"
)
CUT = re.compile(
    r"(?P<that>그)?(?P<source>[가-힣]{2,25}의(?:발령|선고|확정|송달)시)를기준으로하여그전의(?P<subject>[가-힣]{2,16})에대하여는(?P<first>[가-힣]{2,16})을(?:하여야하고|하고),?그이후의(?P=subject)에대(?:하여서|해서)만(?P<second>[가-힣0-9]{2,30})(?:하여야한다|해야한다|하여야할것이다)"
)


def temporal(f):
    if f.path != ("ordinary",):
        return
    m = CUT.fullmatch(f.tail)
    if not m:
        return
    if m["source"].split("의")[0] not in f.parts[0].clause.body:
        return
    if m["first"] not in ("면소의판결", "면소판결") or m["second"] not in (
        "일개의범죄로처벌",
        "1개의범죄로처벌",
    ):
        return
    premise = conditions(f)
    core = m["source"] + "|" + m["subject"]
    return formula(
        "temporal",
        Leaf(premise, "prior_dismissal", core, True, f.reconstructed),
        Leaf(premise, "later_only_single", core, True, f.reconstructed),
    )


def read(raw):
    f = frame(raw)
    if not f or UNSAFE.search(f.reconstructed) or "exception" in f.path:
        return
    if pair := temporal(f):
        return pair
    s = f.tail
    # A failed time partition is not a single concluding duty.
    if re.search(r"기준으로|그전의|그이후의|(?:을|를)하고|해서만|하여서만", s):
        return
    if (
        JOINED.search(s)
        or ALTERNATIVES.search(s)
        or re.search(
            "고,|으며|또한|(?:지고|있고|없고|하며|이고|한후|지만|아니라)|(?:할수|하여야|해야).+할수|에만|한하여|여부|판단하여|및|[만]을",
            s,
        )
    ):
        return
    # Do not erase a secondary assertion inside an apparent premise.
    if any(
        JOINED.search(p.clause.body) or "판결을하고" in p.clause.body
        for p in f.parts[:-1]
    ):
        return
    s = re.sub("해야한다$", "하여야한다", s)
    s = re.sub("지아니한다$", "지않는다", s)
    s = re.sub("할수는없다$", "할수없다", s)
    for action, pair in ENDINGS.items():
        for sign, ending in zip((True, False), pair):
            if not s.endswith(ending):
                continue
            body = s[: -len(ending)]
            if len(body) < 2 or re.search(
                "경우|더라도|이유로|하여야|할수|하지않|아니하|또는|때에는|아닌", body
            ):
                return
            return formula(
                "ordered", Leaf(conditions(f), action, body, sign, f.reconstructed)
            )


def compare(x, y):
    if x.action != y.action or x.body != y.body:
        return "different_effect", None
    if x.guards != y.guards:
        return "different_guard", None
    if x.positive != y.positive and any(g[0] != "ordinary" for g in x.guards):
        return "restriction", None
    return "same_conditions", x.positive == y.positive
