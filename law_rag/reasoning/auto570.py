"""565–570. Extract auditable, dated rules without reading a question or a key."""

from collections import defaultdict, Counter
from dataclasses import dataclass
from datetime import date
import re
from .exam_live import digest
from .integrated274_proof import validate

REASONS = re.compile(r"【\s*이\s*유\s*】")
OTHER = re.compile(r"(?:반대|별개|보충|소수)\s*의견")
SCOPE = re.compile(
    r"(?:경우(?:에는|에|라면)?|때(?:에는|에)?|한하여|한다면|하다면|라면|있으면|없으면)(?=[,\s])"
)
EXCEPTION = re.compile(
    r"다만|예외|특별한\s*사정|달리\s*볼|제외|한하지|그러나|원칙적|불구하고"
)
FACT = re.compile(
    r"이\s*사건|기록에|원심|위\s*(?:사실|피고인)|사안에서|사례|공소외|甲|乙|가공의|상고이유"
)


def compact(text):
    return re.sub(r"\s+", "", text).removesuffix(".")


def terms(text):
    s = compact(text)
    return {s[i : i + 3] for i in range(len(s) - 2)}


@dataclass(frozen=True)
class Rule:
    key: str
    day: str
    document: str
    start: int
    text: str
    condition: str
    effect: str
    barriers: tuple

    def trace(self):
        return dict(
            id=self.key,
            day=self.day,
            document=self.document,
            span=[self.start, self.start + len(self.text)],
            hash=digest(self.text),
            interpretation=False,
        )


def extract(doc, normalize=compact):
    """Only reason sentences corroborated in the summary. Preserve source offsets."""
    body = doc["body"]
    head = REASONS.search(body)
    if not head or not doc["summary"]:
        return
    date.fromisoformat(doc["day"])
    pin = digest(doc)
    end = OTHER.search(body, head.end())
    split = bool(end or OTHER.search(doc["summary"]))
    summary = normalize(doc["summary"])
    # Don't treat a following proviso as an independent rule, or lose it by
    # splitting at the preceding full stop.
    for line in re.compile(r"[^\n]+").finditer(
        body, head.end(), end.start() if end else len(body)
    ):
        paragraph = line[0]
        guarded = EXCEPTION.search(paragraph) or re.match(
            r"\s*(?:다만|그러나)", body[line.end() :]
        )
        for piece in re.finditer(r".+?다\.(?=\s|$)", paragraph):
            text = re.sub(r"^\s*(?:(?:\d+|[가-하])\.|\(\d+\))\s*", "", piece[0]).strip()
            if len(text) < 16 or normalize(text) not in summary:
                continue
            pos = line.start() + piece.end() - len(text)
            if body[pos : pos + len(text)] != text:
                raise ValueError("offset mismatch")
            cut = SCOPE.search(text)
            i = cut.end() if cut else 0
            barriers = tuple(
                name
                for name, value in (
                    ("opinion", split),
                    ("exception", guarded),
                    ("facts", FACT.search(text)),
                    (
                        "dependent",
                        re.match(
                            r"(?:따라서|그러므로|이러한|그러한|이는|한편|또한|그런데|위와|이와|그\s)",
                            text,
                        ),
                    ),
                    (
                        "embedded",
                        re.search(r"[“”「」『』]|종전\s*판례|판례를\s*변경", text),
                    ),
                )
                if value
            )
            yield Rule(
                doc["key"],
                doc["day"],
                pin,
                pos,
                text,
                text[:i],
                text[i:].lstrip(" ,"),
                barriers,
            )


class Reader:
    """Lexical baseline. Retrieval can propose sources, never cast votes."""

    stage = 570
    normalize = staticmethod(compact)

    def extract_rules(self, doc):
        return extract(doc, self.normalize)

    def __init__(self, docs):
        self.docs = {}
        self.postings = defaultdict(list)
        self.rules = {}
        self.counts = Counter()
        for d in docs:
            k = d["key"]
            if k in self.docs:
                raise ValueError("duplicate source")
            self.docs[k] = d
            self.rules[k] = tuple(self.extract_rules(d))
            for rule in self.rules[k]:
                self.counts["sentences"] += 1
                self.counts["conditions"] += bool(rule.condition)
                self.counts.update(rule.barriers or ("eligible",))
            for word in terms(self.surface(d["summary"])):
                self.postings[word].append(k)

    def surface(self, text):
        return compact(text)

    def rank(self, q):
        counts = Counter()
        for word in sorted(terms(self.surface(q.text))):
            counts.update(self.postings.get(word, ()))
        return sorted(
            (k for k in counts if self.docs[k]["day"] <= q.day),
            key=lambda k: (-counts[k], k),
        )[:20]

    def relation(self, text, rule):
        if compact(text) == compact(rule.text):
            return True

    def candidates(self, q, hits):
        return (r for k in hits for r in self.rules[k] if not r.barriers)

    def decide(self, q):
        date.fromisoformat(q.day)
        return self.evaluate_hits(q, self.rank(q))

    def evaluate_hits(self, q, hits):
        blocked = bool(q.hold or q.context or q.goal or q.topic)
        rules = list(self.candidates(q, hits))
        votes = {}
        if not blocked:
            for r in rules:
                result = self.relation(q.text, r)
                if result is not None:
                    votes.setdefault(result, r)
        state = "UNKNOWN"
        proofs = []
        for truth, r in votes.items():
            if r not in tuple(self.extract_rules(self.docs[r.key])):
                raise ValueError("unbound source")
            t = r.trace()
            p = dict(
                truth=truth,
                ids=[r.key],
                hashes=[t["hash"]],
                trace=[t],
                method=f"auto{self.stage}",
                query=digest(q.text),
                request=q.key,
            )
            validate(q, p)
            proofs.append(p)
        if len(votes) > 1:
            state = "CONFLICT"
        elif votes:
            state = "TRUE" if True in votes else "FALSE"
        stop = (
            "scope"
            if blocked
            else (
                "no_rule"
                if not rules
                else (
                    "unaligned"
                    if not votes
                    else "conflict" if len(votes) > 1 else "proved"
                )
            )
        )
        return dict(
            state=state,
            review=blocked or len(votes) > 1,
            stop=stop,
            proofs=proofs,
            query=q.key,
        ), dict(hits=hits, eligible=sorted({r.key for r in rules}))
