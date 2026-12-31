"""261. Directional matching and fact application with complete scope consumption."""

from collections import defaultdict
import re
from .exam_live import digest
from .meaning_norm import proof
from .semantics256_normal import normalize
from .meaning_clauses import clauses
from .semantics256_alignment import align, term

# These patterns describe the grammatical roles. Fill all legal nouns at run time.
BASIS = re.compile(
    r"(.+?권리)는주로(.+?이익)을보호하기(?:위하여|위해)인정된기본권이지만"
    r"(?:동시에)?(.+?)에도근거가(있다|없다)"
)
STRUCTURE = re.compile(
    r"(.+?법)은(?:그해석상)?(.+?)기본적으로([가-힣]+주의)(?:소송)?구조를"
    r"취하고(?:있고([가-힣]+주의)를가미한것으로이해된다|있다|있는것으로이해된다)"
)
ROLE = re.compile(r"형사소송구조상(.+?)[은는]당사자가아닌제3자의지위에있(?:고|으며)")
ACCESS = re.compile(
    r"(.+?)의증언에(?:대하여|대해)([가-힣]+)[은는]([가-힣]{2,14}권)을보장받고있으므로"
)
EFFECT = re.compile(
    r"(.+?)의증인적격을인정(?:하더라도|해도)(.+?원칙)에(반한다|반하지않는다|반하지아니한다)"
)
SYSTEM = {"당사자주의", "직권주의"}


def principle(s, r):
    if r.kind == "basis" and (m := BASIS.fullmatch(s)):
        if m[1] == r.subject and (m[2],) == r.conditions and m[3] == r.effect:
            return m[4] == "있다"
    if r.kind == "primary" and (m := STRUCTURE.fullmatch(s)):
        if (
            m[1] != r.subject
            or (m[2],) != r.conditions
            or m[3] not in SYSTEM
            or r.effect not in SYSTEM
        ):
            return
        # The primary axis is exclusive. A primary holding cannot independently
        # establish any secondary element. Only refute an explicit inversion.
        if m[4]:
            if m[4] == r.effect and m[3] != r.effect:
                return False
            return
        return m[3] == r.effect
    if r.kind == "witness" and (a := ROLE.match(s)):
        b = ACCESS.match(s, a.end())
        c = b and EFFECT.fullmatch(s, b.end())
        if (
            c
            and a[1] == b[1] == r.subject
            and c[1] in (r.subject, r.conditions[0])
            and (b[2], b[3]) == r.conditions[1:]
            and c[2] == r.effect
        ):
            return c[3] != "반한다"


FACTS = (
    ("된때에는", "되었다"),
    ("없는때에는", "없다"),
    ("있는때에는", "있다"),
    ("인때에는", "이다"),
    ("한때에는", "하였다"),
    ("한경우에는", "하였다"),
)


def fact(guard):
    if re.search("또는|거나|다만|한하여|경우에만|없는한|[“‘「]", guard):
        return
    for suffix, end in FACTS:
        if guard.endswith(suffix) and len(guard) > len(suffix) + 2:
            return guard[: -len(suffix)] + end


def scenario(r):
    if not r.conditions or r.kind not in ("statute", "item", "holding"):
        return
    facts = tuple(map(fact, r.conditions))
    if not all(facts) or len(set(facts)) != len(facts):
        return
    # Never instantiate isolated parts of a compound rule or an unresolved reference.
    if re.search(r"전항|전조|각호|다만|한하여|[.]|또는|거나|제\d+조|이사건|위와같", r.effect):
        return
    return facts


def sentences(value):
    protected = [span for clause in clauses(value) for span in clause.embedded]
    start = 0
    for m in re.finditer(r"(?<=다)[.。]", value):
        if not any(a.start <= m.start() < a.end for a in protected):
            yield value[start : m.start()]
            start = m.end()
    yield value[start:]


class Apply:
    def __init__(self, graph):
        self.graph = graph
        self.index = defaultdict(list)
        self.principles = []
        for key, r in graph.rules.items():
            if (r.kind, r.subject) in graph.blocked:
                continue
            if r.kind in ("basis", "primary", "witness"):
                self.principles.append(key)
                continue
            text = "".join(r.conditions) + r.effect
            self.index[((), self.stem(text))].append((key, text))
            if facts := scenario(r):
                self.index[(facts, self.stem(r.effect))].append((key, r.effect))

    @staticmethod
    def stem(text):
        value = normalize(text).value
        a = term(value)
        return a.stem if a else value

    def review(self, text):
        value = normalize(text).value
        parts = list(sentences(value))
        facts = tuple(parts[:-1])
        effect = parts[-1].removeprefix("이경우") if facts else value
        if not effect:
            return []
        paths = []

        def add(key, truth, mode, comparison=None):
            r = self.graph.validate(key)
            if truth is None:
                return
            paths.append(
                proof(
                    text,
                    "graph_" + r.kind,
                    truth,
                    list(r.authority),
                    node=key,
                    mode=mode,
                    conditions=[digest(g) for g in r.conditions],
                    facts=[digest(f) for f in facts],
                    effect=digest(r.effect),
                    comparison=comparison,
                )
            )

        for key, base in self.index.get((facts, self.stem(effect)), ()):
            match = align(base, effect)
            truth = {"entailment": True, "contradiction": False}.get(match.relation)
            if base == effect:
                truth = True
            add(key, truth, "facts" if facts else "whole", match.trace())
        if not facts:
            for key in self.principles:
                add(
                    key,
                    principle(re.sub(r"(?<!\d),|,(?!\d)", "", value), self.graph.rules[key]),
                    "principle",
                )
        if len({p["truth"] for p in paths}) > 1:
            return []
        return sorted(paths, key=digest)
