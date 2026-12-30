"""Counterbalance the four answer tokens without creating an evidence path."""

from .model_isolation import request, LABELS
from .exam_live import digest, probabilities
from .exam_judge_trials import pick

# Every meaning appears once under each token. Row two swaps both pairs.
ORDERS = ((0, 1, 2, 3), (1, 0, 3, 2), (2, 3, 0, 1), (3, 2, 1, 0))
WORDS = ("참", "거짓", "조건 누락", "근거 부족")


def legend(order):
    return " ".join(k + " " + WORDS[v] for k, v in zip("ABCD", order, strict=True))


def variants(tag, claim, body, context=""):
    job = request(tag, "C", claim, context, body, [digest(body)])
    old = legend(ORDERS[0])
    if job["prompt"].count(old) != 1:
        raise ValueError("ambiguous label sequence")
    for i, order in enumerate(ORDERS):
        yield dict(job, arm=str(i), prompt=job["prompt"].replace(old, legend(order), 1))


def decode(logits):
    if len(logits) != len(ORDERS):
        raise ValueError("missing counterbalance")
    votes = []
    means = [0.0] * 4
    for order, raw in zip(ORDERS, logits, strict=True):
        probabilities(raw)
        best = pick(raw)
        votes.append(LABELS[order[best]] if best is not None else "tie")
        for slot, value in enumerate(raw):
            means[order[slot]] += value / len(ORDERS)
    winner = pick(means)
    pooled = LABELS[winner] if winner is not None else "tie"
    stable = votes[0] if len(set(votes)) == 1 and votes[0] != "tie" else "unstable"
    return dict(votes=votes, pooled=pooled, stable=stable)


def probes():
    # Synthetic contrasts, explicitly separate from exam grading.
    for i, base in enumerate(("검사는 기록을 송부", "법원은 서류를 접수")):
        premise = base + "할 수 있다."
        for kind, claim, source in (
            ("positive", premise, premise),
            ("paraphrase", base + "하는 것이 허용된다.", premise),
            ("negative", base + "할 수 없다.", premise),
            ("conditional", premise, base + "하려면 신청이 있어야 한다."),
            ("insufficient", premise, "증인은 지정된 날짜에 출석하였다."),
        ):
            yield f"probe-{i}-{kind}", claim, source
