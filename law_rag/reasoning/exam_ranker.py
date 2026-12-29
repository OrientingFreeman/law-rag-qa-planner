"""Historical contrastive answer ranking. Scores are never legal truth judgments."""

from collections import Counter, defaultdict
from math import exp, log, sqrt
import re
from .exam_evaluation import digest
from .exam_auto import normal


def polarity(stem):
    s = normal(stem.partition("?")[0])
    m = re.search("(옳지않은|옳은|적절하지않은|적절한|타당한|타당하지않은|틀린|맞는)것은$", s)
    if not m:
        return None
    return m[1] in {"옳은", "적절한", "타당한", "맞는"}


def tokens(text):
    s = normal(text)
    for n in (2, 3, 4):
        for i in range(len(s) - n + 1):
            yield s[i : i + n]
    for n in (2, 3, 5, 8):
        yield "$" + s[-n:]
    for m in re.finditer(
        r"하지않|아니|않는다|반드시|경우에도|항상|언제나|예외없이|오로지|무조건|전혀|할수없다|해야한다|허용된다|원칙적으로|특별한사정|다만|불구하고|한하여|적어도|임의로|\d+(?:년|일|개월|시간)",
        s,
    ):
        yield "!" + m[0]


def unit(v):
    n = sqrt(sum(x * x for x in v.values())) or 1
    return {k: x / n for k, x in v.items()}


def dot(a, b):
    return sum(v * b.get(k, 0.0) for k, v in a.items())


class Ranker:
    """Learn a shared preference for a true claim from within-question pairs."""

    def __init__(self, examples):
        if not examples:
            raise ValueError("no historical contrasts")
        self.corpus = digest(examples)
        self.n = len(examples)
        self.df = Counter()
        self.postings = defaultdict(list)
        self.signs = []
        for arms, labels in examples:
            if (
                len(arms) != 4
                or len(labels) != 4
                or any(type(t) != bool for t in labels)
                or sum(labels) not in (1, 3)
            ):
                raise ValueError("expected unambiguous single-key history")
            for claim in arms:
                self.df.update(sorted(set(tokens(claim))))
        pairs = []
        for arms, labels in examples:
            vectors = [self.vector(x) for x in arms]
            for i, (v, y) in enumerate(zip(vectors, labels, strict=True)):
                for k, w in v.items():
                    self.postings[k].append((len(self.signs), w))
                self.signs.append(1 if y else -1)
                if y:
                    for j, other in enumerate(labels):
                        if not other:
                            delta = Counter(v)
                            delta.subtract(vectors[j])
                            pairs.append(delta)
        self.weights = defaultdict(float)
        for epoch in range(8):
            for d in pairs:
                rate = 0.6 / (1 + epoch * 0.3) / (1 + exp(min(40, dot(d, self.weights))))
                for k, x in d.items():
                    self.weights[k] += rate * x

    def vector(self, claim):
        return unit(
            {
                k: (2.5 if k.startswith(("!", "$")) else 1)
                * log(1 + 4 * self.n / self.df[k]) ** 0.5
                for k in sorted(set(tokens(claim)))
                if self.df[k]
            }
        )

    def score(self, claim):
        v = self.vector(claim)
        scores = defaultdict(float)
        for k, x in v.items():
            for i, w in self.postings[k]:
                scores[i] += x * w
        nearest = sorted(((x, self.signs[i]) for i, x in scores.items()), reverse=True)[:8]
        mass = sum(x**3 for x, y in nearest)
        vote = sum(y * x**3 for x, y in nearest) / (mass + 0.01)
        top = nearest[0][0] if nearest else 0
        return round(dot(v, self.weights) + 3 * vote * top, 8)

    def estimate(self, row, record):
        positive = polarity(row[0])
        if (
            record["choice"] is not None
            or record["conflict"]
            or positive is None
            or row[0].partition("?")[2].strip()
            or len(row) != 5
        ):
            return None
        available = [
            (self.score(text) * (1 if positive else -1), i)
            for i, (text, t) in enumerate(zip(row[1:], record["truths"], strict=True), 1)
            if t is None
        ]
        if len(available) < 2:
            return None
        available.sort(reverse=True)
        gap = available[0][0] - available[1][0]
        if gap <= 1e-6:
            return None
        return dict(candidate=available[0][1], margin=round(gap, 8))
