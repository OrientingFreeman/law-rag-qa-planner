"""Search the contrary proposition even when the first pass appears to resolve it."""

from collections import defaultdict
import re
from .exam_contradictions import decision
from .exam_modality import predicate, standard
from .exam_scope import branches, scoped_exception
from .exam_independent import proof
from .exam_multisearch import merge

EXCEPTION = re.compile("다만|불구하고|예외|아니한경우|특별한사정|제외|[.]단|한하여")
OPPOSITES = (
    ("인정된다", "인정되지않는다"),
    ("해당한다", "해당하지않는다"),
    ("유효하다", "무효이다"),
    ("있다", "없다"),
)


def reverse_query(text):
    p = predicate(text)
    if p.mode:
        return p.reverse()
    for pair in OPPOSITES:
        for x, y in (pair, pair[::-1]):
            if p.body.endswith(x):
                return p.body[: -len(x)] + y
    return p.body + "반대"


class Adversarial:
    def __init__(self, index, units):
        self.index = index
        self.units = units
        self.exceptions = {k for k, t in index.forms.items() if EXCEPTION.search(t)}
        self.by_action = defaultdict(list)
        self.provisos = {}
        for k, u in units.items():
            if u.items:
                continue
            self.by_action[predicate(u.text).body].append(k)
            if k not in self.exceptions:
                continue
            text = re.sub(r"(?<=\.)\s*단\s*[,，]\s*", " 다만, ", u.text)
            if rules := branches(text):
                self.provisos[k] = rules
                self.by_action[rules[0].effect.root].append(k)

    def search(self, claim):
        opposite = reverse_query(claim)
        channels = self.index.channels(claim)
        channels["opposite"] = self.index.rank(opposite, 6)
        channels["exception"] = self.index.rank(standard(claim), 5, self.exceptions)
        root = predicate(claim).body
        direct = self.by_action.get(root, [])
        # Preserve every exact effect, regardless of the lexical cap.
        channels["direct"] = direct
        hits = merge(channels, 16)
        seen = {r["id"] for r in hits}
        for name in ("opposite", "exception", "direct"):
            for k in channels[name]:
                if k not in seen:
                    hits.append(dict(id=k, channels=[name]))
                    seen.add(k)
        return hits

    def prove(self, claim, hits):
        paths = []
        for h in hits:
            k = h["id"]
            u = self.units.get(k)
            if not u:
                continue
            if p := decision(u, claim):
                paths.append(p)
            if k in self.provisos:
                v = scoped_exception(self.provisos[k], claim)
                if type(v) is bool:
                    paths.append(proof("explicit_proviso", v, [u]))
        return paths
