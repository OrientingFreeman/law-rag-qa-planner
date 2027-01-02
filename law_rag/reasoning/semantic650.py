"""Candidate retrieval and inference from Korean judicial reasons. No answer fields."""

from dataclasses import dataclass
from .rule_logic import Term, Rule, Clause
from . import grounded640
from .grounded640 import _PARTIES
from .meaning606 import ARTICLE
from functools import lru_cache
import re

from .auto570 import REASONS, OTHER, terms, compact, digest
from .meaning_atom import terminal


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    text: str
    document: str = ""

    def verify(self, body):
        if self.document and self.document != digest(body):
            raise ValueError("wrong document")
        if not (
            0 <= self.start < self.end <= len(body)
            and body[self.start : self.end] == self.text
        ):
            raise ValueError("changed source or offsets")
        return self


def passages(body):
    marker = REASONS.search(body)
    if not marker:
        return
    tail = body[marker.end() :]
    stop = re.search(r"【|대법관\s|재판장\s*대법관", tail)
    for match in re.finditer(
        r"[^\n]+?(?:다\.(?=\s|$)|(?=\n|$))", tail[: stop.start() if stop else None]
    ):
        t = match[0].strip()
        if not 12 <= len(t) <= 650 or not t.endswith("다.") or OTHER.search(t):
            continue
        start = marker.end() + match.start() + len(match[0]) - len(match[0].lstrip())
        yield Span(start, start + len(t), t, digest(body)).verify(body)


def dice(a, b):
    return 2 * len(a & b) / max(1, len(a) + len(b))


def lexical(q, bank):
    words = terms(q)
    return [dice(words, terms(p.text)) for p in bank]


def vote(text):
    a = terminal(text)
    return a.positive if a else None


@dataclass(frozen=True)
class Issue:
    family: str
    statement: str
    sign: bool


# Map questions to affirmative propositions, retaining their original scope.
_ENDINGS = (
    ("permission", "수있는지", "수있다"),
    ("permission", "수없는지", "수없다"),
    ("duty", "야하는지", "야한다"),
    ("membership", "해당하는지", "해당한다"),
    ("membership", "해당되는지", "해당된다"),
    ("recognition", "인정되는지", "인정된다"),
    ("application", "적용되는지", "적용된다"),
    ("allowed", "허용되는지", "허용된다"),
    ("lawfulness", "위법한지", "위법하다"),
    ("lawfulness", "적법한지", "적법하다"),
    ("breach", "위배되는지", "위배된다"),
    ("breach", "위반하는지", "위반한다"),
    ("impact", "미치는지", "미친다"),
    ("definition", "것인지", "것이다"),
)


def issue(q):
    if q.strip().endswith("다."):
        atom = terminal(q)
        if atom:
            family = {"lawful": "lawfulness", "violation": "breach"}.get(
                atom.family, atom.family
            )
            if family in _EFFECTS:
                return Issue(family, q, atom.positive)
        return None
    q = q.strip().rstrip("?.")
    simple = compact(q)
    for family, end, suffix in _ENDINGS:
        if simple.endswith(end):
            stem = q
            for _ in end:
                stem = stem.rstrip()[:-1]
            if not stem.strip():
                return
            return Issue(
                family,
                stem + suffix.replace("수있", "수 있").replace("수없", "수 없") + ".",
                end not in ("수없는지", "위법한지"),
            )
    return None


class Morphology:
    def __init__(self):
        from kiwipiepy import Kiwi

        self.kiwi = Kiwi(num_workers=1)
        self.features = lru_cache(maxsize=8192)(self._features)

    def _features(self, text):
        return tuple(
            (t.form, t.tag, t.start, t.start + t.len) for t in self.kiwi.tokenize(text)
        )

    def words(self, text):
        return {
            w
            for w, tag, _, _ in self.features(text)
            if tag in ("NNG", "NNP", "VV", "VA", "SN", "XR", "SL")
            and w
            not in (
                "경우",
                "것",
                "관련",
                "사건",
                "관하",
                "대하",
                "하",
                "있",
                "없",
                "되",
            )
        }


def concept_ranker(morph):
    def rank(q, bank):
        key = morph.words(q)
        return [dice(key, morph.words(p.text)) for p in bank]

    return rank


def retrieval(items, bank, model, morph):
    """All sentence scores are computed without ownership or label information."""
    import numpy as np
    from sklearn.feature_extraction.text import TfidfVectorizer

    texts = [q for q, _ in items] + [p.text for p in bank]
    n = len(items)

    # Fit IDF only on evidence, never on evaluation questions.
    def tfidf(terms):
        matrix = (
            TfidfVectorizer(analyzer=terms, sublinear_tf=True)
            .fit(texts[n:])
            .transform(texts)
        )
        return (matrix[:n] @ matrix[n:].T).toarray()

    char = tfidf(lambda text: sorted(terms(text)))
    word = tfidf(lambda text: sorted(morph.words(text)))
    vectors = np.stack(list(model.encode(texts))).astype("float64")
    if not np.isfinite(vectors).all() or len(vectors) != len(texts):
        raise ValueError("invalid encoder output")
    vectors /= np.maximum(np.linalg.norm(vectors, axis=1, keepdims=True), 1e-10)
    dense = vectors[:n] @ vectors[n:].T
    return {
        "char_idf": char,
        "terms_idf": word,
        "dense": dense,
        "fusion": (char + word + dense) / 3,
    }


@dataclass(frozen=True)
class Roles:
    agents: frozenset
    actions: frozenset
    objects: frozenset


def roles(tokens):
    agents, actions, objects = set(), set(), set()
    for (word, tag, _, _), (w, t, _, _) in zip(tokens, tokens[1:]):
        if tag in ("NNG", "NNP"):
            if t == "JKS" or (t == "JX" and w in ("은", "는")):
                agents.add(word)
            if t == "JKO":
                objects.add(word)
            if t in ("XSV", "XSA"):
                actions.add(word)
        if tag == "VV" and word not in {"하", "되", "있", "없", "관하", "대하"}:
            actions.add(word)
    return Roles(frozenset(agents), frozenset(actions), frozenset(objects))


def role_score(a, b):
    def feature(left, right):
        if not left or not right:
            return 0
        return 1 if left <= right else 0 if left & right else -1

    return (
        0.03 * feature(a.agents, b.agents)
        + 0.05 * feature(a.actions, b.actions)
        + 0.03 * feature(a.objects, b.objects)
    )


def adjust(items, bank, base, morph):
    evidence = [roles(morph.features(p.text)) for p in bank]
    out = base.copy()
    for i, (q, _) in enumerate(items):
        query = roles(morph.features(q))
        for j, b in enumerate(evidence):
            out[i, j] += role_score(query, b)
    return out


# Restrict to the main clause. Quoted grounds and rejected arguments are not holdings.
_EFFECTS = {
    "permission": (r"수(?:가|는)?있", r"수(?:가|는)?없"),
    "duty": (r"(?:야한다|야할것|의무가있)", r"의무가없|야하는것은아니"),
    "lawfulness": (r"적법하|위법하지아니", r"위법하|적법하지아니"),
    "membership": (r"해당(?:한|하|된|되)", r"해당(?:하|되)지|해당하지는"),
    "breach": (r"위배된|위반한", r"위배되지|위반하지"),
    "allowed": (r"허용된", r"허용되지|허용할수없"),
    "application": (r"적용된|적용이있", r"적용되지|적용이없|적용할수없"),
    "recognition": (r"인정된", r"인정되지|인정할수없"),
    "impact": (r"미친|미치게된", r"미치지"),
}
REPORT = re.compile(r"상고이유|소론|주장|논지|원심은|판시한바|반대의견|[“”]")


def polarity(family, text):
    s = compact(text)
    if family not in _EFFECTS or REPORT.search(s):
        return
    a, b = _EFFECTS[family]
    matches = list(re.finditer(f"(?P<negative>{b})|(?P<positive>{a})", s))
    if not matches:
        return
    m = matches[-1]
    suffix = s[m.end() :]
    if len(suffix) > 20 or re.search(
        "경우|때에|이상|다만|더라도|므로|반면|아닌|지만", suffix
    ):
        return
    sign = m.lastgroup == "positive"
    if re.search(r"(?:라고|다고|이라|한다는|다고는).{0,5}(?:볼|할)수없", suffix):
        return not sign
    if re.search(r"지않|아니|못|없|잘못|위법", suffix):
        return
    return sign


@dataclass(frozen=True)
class Proposal:
    span: Span
    value: bool
    family: str
    retrieval: float


def propose(q, scored):
    target = issue(q)
    if not target:
        return
    options = []
    for p, score in scored:
        v = polarity(target.family, p.text)
        if v is not None and score > 0:
            options.append(Proposal(p, v == target.sign, target.family, float(score)))
    if not options:
        return
    best = max(options, key=lambda p: p.retrieval)
    if any(
        x.value != best.value and x.retrieval >= best.retrieval * 0.8 for x in options
    ):
        return
    return best


def nli_jobs(q, scored):
    target = issue(q)
    if not target or not scored:
        return {}
    p = propose(q, scored)
    jobs = {"top": (scored[0][0].text, target.statement)}
    if p:
        jobs["typed"] = (p.span.text, target.statement)
    return jobs


def rating(result):
    if result.get("hold"):
        return None
    return {"entailment": True, "contradiction": False, "neutral": None}[
        result["label"]
    ]


def agree(proposal, model_value):
    if proposal and type(model_value) is bool and proposal.value is model_value:
        return model_value


_LIMIT = re.compile(r"다만|제외|한하여|예외|한해|불구하고|때에만|경우에만|아닌한")
_NUM = re.compile(r"제?\d+(?:일|시간|년|회|심|개월|월|조|항|호)")


def checks(q, p, body, morph):
    """Evidence trace and conservative vetoes. None of these proves entailment."""
    p.span.verify(body)
    if p.span not in passages(body):
        raise ValueError("not in reasons")
    x, y = compact(q), compact(p.span.text)
    target = issue(q)
    sign = polarity(p.family, p.span.text)
    if (
        not target
        or target.family != p.family
        or sign is None
        or (sign == target.sign) is not p.value
    ):
        raise ValueError("effect drift")
    words = morph.words(q)
    facts = morph.words(p.span.text)
    agents = roles(morph.features(q))
    evidence = roles(morph.features(p.span.text))
    tail = body[p.span.end :].lstrip()
    return {
        "terms": len(words) >= 3 and len(words & facts) >= 0.75 * len(words),
        "parties": set(_PARTIES.findall(x)) == set(_PARTIES.findall(y)),
        "articles": set(ARTICLE.findall(x)) == set(ARTICLE.findall(y)),
        "numbers": set(_NUM.findall(x)) == set(_NUM.findall(y)),
        "exception": not _LIMIT.search(x + y)
        and not re.match("다만|그러나|그런데", tail),
        "roles": agents.agents <= evidence.agents
        and agents.objects <= evidence.objects,
        "actions": agents.actions <= evidence.actions,
    }


def integrate(q, body, ranked, morph):
    """Inspect every aligned candidate. Return a review suggestion and a separate proof."""
    target = issue(q)
    if not target:
        return None, None
    votes = set()
    proofs = set()
    for span, score in ranked:
        p = propose(q, [(span, score)])
        if not p:
            continue
        flags = checks(q, p, body, morph)
        required = Term("and", tuple(Term("fact", (k,)) for k in flags))
        decision = Rule(p.family, (Clause(required, "+" if p.value else "-"),)).apply(
            flags
        )
        if decision is None:
            continue
        votes.add(decision == "+")
        certificate = grounded640.prove(target.statement, span.text)
        if certificate and grounded640.replay(certificate, target.statement, span.text):
            proofs.add(certificate.value)
    suggestion = next(iter(votes)) if len(votes) == 1 else None
    return suggestion, suggestion if proofs == votes else None
