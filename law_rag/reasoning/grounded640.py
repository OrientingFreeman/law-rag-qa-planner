"""Source-bound propositions for the optional 631–640 reader."""

from dataclasses import dataclass
import re
from .auto570 import digest
from .meaning606 import ARTICLE, TIME
from .meaning_atom import terminal
from .rule_logic import Rule, Clause, Term


@dataclass(frozen=True)
class Part:
    start: int
    end: int
    sign: bool | None
    concept: str = ""

    def quote(self, text):
        if (
            type(self.start) is not int
            or type(self.end) is not int
            or not 0 <= self.start < self.end <= len(text)
        ):
            raise ValueError("unbound offsets")
        if self.sign is not None and type(self.sign) is not bool:
            raise ValueError("unknown polarity")
        value = text[self.start : self.end]
        if not value.strip():
            raise ValueError("blank span")
        return value


@dataclass(frozen=True)
class Reading:
    source: str
    guards: tuple[Part, ...]
    effects: tuple[Part, ...]
    issues: tuple[str, ...] = ()

    def verify(self, text):
        if self.source != digest(text):
            raise ValueError("source changed")
        for group in self.guards, self.effects:
            if len(group) != len(set(group)):
                raise ValueError("duplicate span")
            for x in group:
                x.quote(text)
        return self

    @property
    def complete(self):
        return bool(
            self.guards
            and self.effects
            and not self.issues
            and all(x.sign is not None for x in self.guards + self.effects)
        )


# Keep offsets in the original text even when a publisher inserts extra spaces.

_BOUNDARY = re.compile(
    r"경우(?!에해당|의|를|로|와|이(?!는|를|경우)|인지)(?:에는|에도|에|라면)?|(?:하|되|있|없|받|졌|였|했|었|았다|었다|였다|한다|된다)(?:다면|으면|면)|더라도|(?:한|된|는)이상|단계에서는|때에는|때에도|것이라면|것이라도"
)
_PRED = re.compile(
    r"치유|위배|할수|될수|수는?없|야한다|(?:효력이|증거능력이|필요가|이유가|의무가)(?:있|없)|무효|유효|위법|적법|허용|인정|해당|부족|하여야|해야|못한다|않는다|아니다|위반|효력이발생"
)
_CITATION = re.compile(r"\([^()]{0,200}(?:판결|결정|참조)[^()]{0,24}\)")
_BREAK = re.compile(r"(?:다|이다)[.](?=\s|$)|\n+")
_NEG = re.compile(r"없|않|아니|못|무효|부족|위법")
_DIVIDE = re.compile(
    r"고서|(?:하|되|있|없|였|했|받|었|았)고|(?:하|되|있|없|였|했|받|었|았)으며|[，,]"
)


def _compact(text):
    positions = [i for i, c in enumerate(text) if not c.isspace()]
    return "".join(text[i] for i in positions), positions


def _parts(text, start, end):
    p = start
    for stop in [m.end() for m in _DIVIDE.finditer(text, start, end)] + [end]:
        a = p
        p = stop
        while a < stop and text[a] in " ,，\t\n":
            a += 1
        while stop > a and text[stop - 1] in "，, .\t\n":
            stop -= 1
        if a < stop:
            value = text[a:stop]
            neg = list(_NEG.finditer(value))
            yield Part(a, stop, None if len(neg) > 1 else not neg)


def _clause(text, start, end, *, topics=False):
    s, pos = _compact(text[start:end])
    cuts = [
        m for m in _BOUNDARY.finditer(s) if m.start() >= 3 and _PRED.search(s, m.end())
    ]
    issues = ()
    if not cuts and topics:
        cuts = [
            m
            for m in re.finditer(r"(?:은|는|에대하여는)(?=\s)", text[start:end])
            if m.start() > 3 and _PRED.search(_compact(text[start + m.end() : end])[0])
        ]
        pos = range(end - start)
        issues = ("topic_only",)
    if not cuts:
        return
    cut = start + pos[cuts[-1].end() - 1] + 1
    guards = tuple(_parts(text, start, cut))
    effects = tuple(_parts(text, cut, end))
    if guards and effects:
        return Reading(digest(text), guards, effects, issues).verify(text)


def extract_law(text):
    """Each sentence is a candidate. Do not pick the sentence using a claim."""
    visible = _CITATION.sub(lambda m: " " * len(m[0]), text)
    start = 0
    for stop in [m.end() for m in _BREAK.finditer(visible)] + [len(text)]:
        end = stop
        while end > start and visible[end - 1] in ". \t\n":
            end -= 1
        if end > start:
            row = _clause(text, start, end)
            if row:
                yield row
        start = stop


def extract_claim(text):
    """A topic is not a sufficient condition. Surface it only for review."""
    if len(list(_BREAK.finditer(text.strip()))) > 1:
        return
    row = _clause(text, 0, len(text), topics=True)
    if row:
        yield row


@dataclass(frozen=True)
class Alignment:
    target: Part
    evidence: Part | None
    similarity: float
    ambiguous: bool = False


def form(part, text):
    return "".join(part.quote(text).split()).rstrip(".,")


def similarity(left, right):
    if left == right:
        return 1.0

    def grams(s):
        return {s[i : i + 2] for i in range(len(s) - 1)}

    a, b = grams(left), grams(right)
    return 2 * len(a & b) / max(1, len(a) + len(b))


def align(targets, source, options, other):
    """Rank evidence snippets, retaining ties and missing links explicitly."""
    for target in targets:
        scored = [
            (similarity(form(target, source), form(item, other)), item)
            for item in options
        ]
        top = max((v for v, _ in scored), default=0)
        best = [x for v, x in scored if v == top and v > 0]
        yield Alignment(target, best[0] if len(best) == 1 else None, top, len(best) > 1)


def links(claim, q, law, s):
    claim.verify(q)
    law.verify(s)
    # Test all legal preconditions against facts and all claimed effects against law.
    return (
        tuple(align(law.guards, s, claim.guards, q)),
        tuple(align(claim.effects, q, law.effects, s)),
    )


# These features may veto a link, never establish equivalence.
_PARTIES = re.compile(
    r"사법경찰관|경찰관|검사|피고인|피의자|변호인|피해자|고소인|증인|감정인|대리인|법정대리인|아버지|어머니|부모|부친|모친"
)
_SCOPE = re.compile(
    r"경우에만|때에만|한하여|다만|제외|불구하고|거나|또는|아니면|원칙|예외|한정|반드시|경우에한해"
)
_NESTED = re.compile(
    r"(?:아니|않|못|없).*(?:아니|않|못|없)|잘못|부정할|볼수없|아닌|없이는|지장.*없|지않은채"
)
_MODAL = re.compile(r"할수|될수|하여야|해야|의무|필요|허용|금지")


def barriers(a, b):
    reasons = []
    for name, pattern in (
        ("role", _PARTIES),
        ("time", TIME),
        ("article", ARTICLE),
        ("scope", _SCOPE),
        ("modality", _MODAL),
    ):
        if pattern.findall(a) != pattern.findall(b):
            reasons.append(name)
    if _NESTED.search(a) or _NESTED.search(b):
        reasons.append("nested")
    return tuple(reasons)


def review(link, x, y):
    if link.evidence is None:
        return ("tie" if link.ambiguous else "missing",)
    return barriers(form(link.target, x), form(link.evidence, y))


def inspect_links(model, rows):
    """Model evidence is a review hint. It cannot remove a veto or assert truth."""
    jobs = []
    for link, x, y in rows:
        if link.evidence is None:
            raise ValueError("unlinked span")
        a, b = link.target.quote(x), link.evidence.quote(y)
        jobs.extend(((a, b), (b, a)))
    predictions = model.predict(jobs)
    if len(predictions) != len(jobs):
        raise ValueError("missing model response")
    for left, right in zip(predictions[::2], predictions[1::2]):
        if left.get("hold") or right.get("hold"):
            yield "unknown"
        elif left["label"] == right["label"] and left["label"] in (
            "entailment",
            "contradiction",
        ):
            yield left["label"]
        else:
            yield "unknown"


@dataclass(frozen=True)
class Check:
    value: bool | None
    reason: str


def _key(p, text, manual, effect):
    if manual:
        return ("concept", p.concept), p.sign
    surface = form(p, text)
    if effect:
        a = terminal(surface)
        if a:
            return (a.family, a.stem), a.positive
    return ("literal", surface), p.sign


def accounted(row, text):
    # No omitted sentences, neglected provisos or embedded quotations.
    if re.search(r'[“”‘’「」"?!]|(?:주장|소론|원심은|반대의견|별개의견)', text):
        return False
    covered = [False] * len(text)
    for x in row.guards + row.effects:
        for i in range(x.start, x.end):
            if covered[i]:
                return False
            covered[i] = True
    return all(ok or c.isspace() or c in "，,." for c, ok in zip(text, covered))


def compare(c, q, l, s):
    c.verify(q)
    l.verify(s)
    if not c.complete or not l.complete:
        return Check(None, "incomplete")
    annotated = all(x.concept for x in c.guards + c.effects + l.guards + l.effects)
    if not annotated and any(_SCOPE.search("".join(t.split())) for t in (q, s)):
        return Check(None, "scope")

    def index(parts, text, effect=False):
        return dict(_key(x, text, annotated, effect) for x in parts)

    facts = index(c.guards, q)
    needs = index(l.guards, s)
    if len(facts) != len(c.guards) or len(needs) != len(l.guards):
        return Check(None, "duplicate_guard")
    if not annotated and facts.keys() != needs.keys():
        return Check(None, "guard_identity")
    terms = []
    for fact, sign in needs.items():
        node = Term("fact", (fact,))
        terms.append(node if sign else Term("not", (node,)))
    condition = Term("and", tuple(terms))
    actual = index(l.effects, s, True)
    claimed = index(c.effects, q, True)
    if len(actual) != len(l.effects) or len(claimed) != len(c.effects):
        return Check(None, "duplicate_effect")
    if not claimed.keys() <= actual.keys():
        return Check(None, "effect_identity")
    results = []
    for key, sign in claimed.items():
        rule = Rule(str(key), (Clause(condition, "+" if actual[key] else "-"),))
        mode = rule.apply(facts)
        if mode is None:
            return Check(None, "guard_unmet")
        results.append((mode == "+") == sign)
    for row, text in ((c, q), (l, s)):
        if not any(p.concept for p in row.guards + row.effects):
            if not accounted(row, text):
                return Check(None, "uncovered")
            if _NESTED.search("".join(text.split())):
                return Check(None, "nested")
            if len(row.effects) != 1 or not terminal(form(row.effects[0], text)):
                return Check(None, "unresolved_effect")
    return Check(all(results), "matched")


def decide(q, s, *, claim=None, law=None):
    claims = [claim] if claim else list(extract_claim(q))
    laws = [law] if law else list(extract_law(s))
    if not claims:
        return Check(None, "claim_missing")
    if not laws:
        return Check(None, "law_missing")
    if len(claims) != 1 or len(laws) != 1:
        return Check(None, "ambiguous")
    return compare(claims[0], q, laws[0], s)


@dataclass(frozen=True)
class Certificate:
    claim: Reading
    law: Reading
    value: bool


def prove(q, s):
    check = decide(q, s)
    if check.value is None:
        return None
    return Certificate(next(extract_claim(q)), next(extract_law(s)), check.value)


def replay(certificate, q, s):
    if certificate is None or type(certificate.value) is not bool:
        return False
    return certificate == prove(q, s)


def search(q, sources):
    """Return the certificates only if eligible sources agree on a complete claim."""
    proofs = []
    for s in dict.fromkeys(sources):
        proof = prove(q, s)
        if proof:
            if not replay(proof, q, s):
                raise ValueError("proof drift")
            proofs.append(proof)
    if len({p.value for p in proofs}) != 1:
        return ()
    return tuple(proofs)


@dataclass(frozen=True)
class Anchor:
    claim: Part
    law: Part


def anchors(q, s):
    """Locate common substrings before segmentation, independent of any gold spans.

    Shared wording can be part of a denial. Never promote these to signed facts.
    """
    from difflib import SequenceMatcher

    a, left = _compact(q)
    b, right = _compact(s)
    if not a or not b or len(a) * len(b) > 2_000_000:
        return
    for i, j, size in SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        if size < 4 or not re.search("[가-힣]{2}", a[i : i + size]):
            continue
        yield Anchor(
            Part(left[i], left[i + size - 1] + 1, None),
            Part(right[j], right[j + size - 1] + 1, None),
        )


def review_pairs(q, s):
    """UI-independent source locations. Keep review separate from certificates."""
    return {
        "claim": digest(q),
        "law": digest(s),
        "anchors": tuple(anchors(q, s)),
        "status": decide(q, s),
    }
