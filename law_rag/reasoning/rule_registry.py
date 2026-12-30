"""Regenerate from primary evidence, challenge, quarantine conflicts, then freeze."""

from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from itertools import combinations, product
import re

from .exam_doctrine import DANGER, FACT, BACK
from .exam_entailment import relation, YES, NO
from .exam_live import digest
from .exam_modality import PARTICLE, standard
from .exam_guard_proof import merge
from .rebuttal import path
from .rebuttal_alignment import BLOCK
from .rule_frame import frame
from .rule_logic import parse, PROVISO, Rule

# Preserve the noun and the entire relative clause. Only the optional subject
# particle before '있는 자' can vary, with an explicit locative or alternative.
LOCATION = re.compile(r"((?:에|또는)\s+)([가-힣]{2,10}?)([이가]?)\s+있는\s+자(?=[를에게는가])")
UNSAFE = re.compile(
    r"아니할수|않을수|경우에따라|예외|특별한사정|전단|후단|제\d+항|그러하다|다음과|인용하여|그밖|종전"
)
MAX_ATOMS = 6


def canonical(text):
    def place(m):
        particle = "이" if (ord(m[2][-1]) - 0xAC00) % 28 else "가"
        return m[1] + m[2] + particle + " 있는 자" if m[3] in ("", particle) else m[0]

    s = LOCATION.sub(place, text.strip())
    m = PARTICLE.match(s)
    if m and not re.match(r"\s*(?:아니|아닌|아닐|바로|아니고|아니면)", s[m.end() :]):
        final = (ord(m[1][-1]) - 0xAC00) % 28
        if m[0][-1] in ("은이" if final else "는가"):
            s = m[1] + ("은" if final else "는") + s[m.end() :]
    return s


def compile_text(text):
    if len(standard(text)) < 10:
        raise ValueError("short")
    for i, part in enumerate(PROVISO.split(text.strip().rstrip("."))):
        s = standard(part)
        if i:
            s = re.sub(r"(?<=에는)그러하지(?:아니하다|않다)$", "", s)
        if any(p.search(s) for p in (DANGER, FACT, BACK, BLOCK, UNSAFE)):
            raise ValueError("dependent")
    rule = parse(canonical(text))
    if len(rule.action) < 5 or len(rule.atoms()) > MAX_ATOMS:
        raise ValueError("scope")
    return rule


def assignments(atoms):
    for values in product((False, True), repeat=len(atoms)):
        yield dict(zip(atoms, values))


def challenge(rule):
    """Require a reachable witness for every level and test missing guard information."""
    atoms = rule.atoms()
    seen = set()
    cases = []
    for facts in assignments(atoms):
        expected = None
        for i, c in enumerate(rule.levels):
            met = not c.condition or c.condition.evaluate(facts)
            if c.necessary:
                if not met and c.mode == "허용":
                    expected = "금지"
                    seen.add(i)
                break
            if not met:
                break
            expected = c.mode
        else:
            i = len(rule.levels)
        if expected and not rule.levels[0].necessary:
            seen.add(i - 1)
        actual = rule.apply(facts)
        if actual != expected:
            raise ValueError("wrong effect")
        cases.append((facts, actual))
    if len(seen) != len(rule.levels):
        raise ValueError("unreachable")
    for facts, value in cases:
        for atom in atoms:
            partial = {k: v for k, v in facts.items() if k != atom}
            result = rule.apply(partial)
            if result is not None and result != value:
                raise ValueError("missing guard")
    return digest(cases)


def collision(left, right):
    if left.action != right.action:
        return None
    atoms = sorted(set(left.atoms() + right.atoms()))
    for facts in assignments(atoms):
        a, b = left.apply(facts), right.apply(facts)
        if a and b and relation(a, b) == NO:
            return digest([facts, a, b])


@dataclass(frozen=True)
class Candidate:
    key: str
    origin: str
    slots: str
    rule: Rule
    controls: str

    def fingerprint(self):
        return digest(asdict(self))


def generate(graph, k):
    if not graph.authorized(k):
        raise ValueError("authority")
    u = graph.units[k]
    rule = compile_text(u.text)
    return Candidate(
        k,
        digest([u.trace(), graph.anchors.get(k), graph.links.get(k)]),
        frame(u.text, u).fingerprint(),
        rule,
        challenge(rule),
    )


def compare_rule(a, b):
    # Require the same complete antecedents, direction and nesting. A single
    # contradictory branch cannot settle a compound proposition.
    if a.action != b.action or len(a.levels) != len(b.levels):
        return None
    answers = set()
    for x, y in zip(a.levels, b.levels):
        if (x.condition, x.necessary) != (y.condition, y.necessary):
            return None
        if x.necessary or len(a.levels) > 1:
            if x.mode != y.mode:
                return None
        answers.add(relation(x.mode, y.mode))
    return True if answers == {YES} else False if answers == {NO} else None


class Registry:
    def __init__(self, graph):
        self.graph = graph
        self.rejected = {}
        self.conflicts = []
        groups = defaultdict(list)
        for k in sorted(graph.units):
            try:
                c = generate(graph, k)
            except ValueError as exc:
                self.rejected[k] = str(exc)
                continue
            groups[c.rule.action].append(c)
        self.active = {}
        self.by_action = defaultdict(list)
        for action, group in groups.items():
            for a, b in combinations(group, 2):
                witness = collision(a.rule, b.rule)
                if witness:
                    self.conflicts.append((a.key, b.key, witness))
                    self.rejected[a.key] = self.rejected[b.key] = "conflict"
            for c in group:
                if c.key not in self.rejected:
                    self.verify(c)
                    self.active[c.key] = c
                    self.by_action[action].append(c)

    def verify(self, c):
        if c.key in self.rejected or generate(self.graph, c.key) != c:
            raise ValueError("unverified candidate")

    def snapshot(self):
        """Private payload. Replay regenerates every entry from pinned originals."""
        return dict(
            as_of=self.graph.day,
            authority=self.graph.fingerprint(),
            rules={k: asdict(c) for k, c in self.active.items()},
            conflicts=self.conflicts,
            rejected=self.rejected,
        )

    def summary(self):
        return dict(
            registered=len(self.active),
            sources=Counter(self.graph.units[k].kind for k in self.active),
            rejected=Counter(self.rejected.values()),
            collisions=len(self.conflicts),
            conditional=sum(bool(c.rule.atoms()) for c in self.active.values()),
            controls=sum(2 ** len(c.rule.atoms()) for c in self.active.values()),
            manifest=digest(self.snapshot()),
        )

    def proofs(self, text):
        try:
            query = compile_text(text)
        except ValueError:
            return []
        paths = []
        for c in self.by_action.get(query.action, ()):
            self.verify(c)
            value = compare_rule(c.rule, query)
            if value is not None:
                p = path(self.graph.units[c.key], "verified_rule186", value)
                paths.append(dict(p, rule=c.fingerprint(), claim=frame(text).fingerprint()))
        return paths

    def extend(self, text, check, audit):
        if digest(text) != audit["text_hash"] or check["claim"] != audit["claim_id"]:
            raise ValueError("detached claim")
        if audit["blocked"] or audit["proposal"]:
            return check
        return merge(check, self.proofs(text))
