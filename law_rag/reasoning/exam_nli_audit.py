"""Contrast sets for directional semantics, separate from answering unseen exams."""

from collections import Counter
from .exam_articles import STATUTES
from .exam_entailment import YES, NO, UNKNOWN, LABELS, symbolic, adjudicate
from .exam_nli_model import LegalHead

# Premises here are assumptions for reading comprehension; not a new law source.
# Each row has one entailment, one contradiction and one unknown unless noted.
CASES = [
    (
        "permission",
        "법원은 피고인을 소환할 수 있다.",
        "법원은 피고인을 소환하는 것이 허용된다.",
        "법원은 피고인을 소환하는 것이 금지된다.",
        "법원은 피고인을 소환해야 한다.",
    ),
    (
        "duty",
        "재판장은 공판기일을 정해야 한다.",
        "재판장은 공판기일을 정할 의무를 부담한다.",
        "재판장은 공판기일을 정할 의무가 없다.",
        "재판장은 공판기일을 변경해야 한다.",
    ),
    (
        "negation",
        "피고인은 재판장의 허가 없이 퇴정할 수 없다.",
        "피고인은 재판장의 허가 없이 퇴정해서는 안 된다.",
        "피고인은 재판장의 허가 없이 퇴정할 수 있다.",
        "피고인은 재판장의 허가 없이 진술할 수 없다.",
    ),
    (
        "negation",
        "검사는 자료를 제출할 의무가 없다.",
        "검사는 자료를 제출하지 않아도 된다.",
        "검사는 자료를 제출해야 한다.",
        "검사는 자료를 제출할 수 없다.",
    ),
    (
        "scope",
        "법원은 신청이 있으면 심문할 수 있다.",
        "법원은 신청이 있으면 심문할 수 없는 것은 아니다.",
        "법원은 신청이 있으면 심문하지 못한다.",
        "법원은 언제나 심문할 수 있다.",
    ),
    (
        "actor",
        "검사, 피고인 또는 변호인은 증인신문에 참여할 수 있다.",
        "변호인은 증인신문에 참여할 수 있다.",
        "검사는 증인신문에 참여할 수 없다.",
        "피의자는 증인신문에 참여할 수 있다.",
    ),
    (
        "actor",
        "피고인은 증인신문에 참여할 수 있다.",
        "증인신문에 피고인은 참여할 수 있다.",
        "피고인은 증인신문에 참여해서는 안 된다.",
        "검사, 피고인 또는 변호인은 증인신문에 참여할 수 있다.",
    ),
    (
        "role",
        "법원은 피고인에게 결과를 통지해야 한다.",
        "법원은 피고인에게 결과를 통지하여야 한다.",
        "법원은 피고인에게 결과를 통지할 필요가 없다.",
        "피고인은 법원에게 결과를 통지해야 한다.",
    ),
    (
        "scope",
        "판사는 원칙적으로 기록을 검토할 수 있다.",
        "판사는 원칙적으로 기록을 검토하는 것이 허용된다.",
        "판사는 원칙적으로 기록을 검토할 수 없다.",
        "판사는 예외 없이 기록을 검토할 수 있다.",
    ),
    (
        "deadline",
        "검사는 7일 이내에 자료를 송부해야 한다.",
        "검사는 일주일 이내에 자료를 송부할 의무가 있다.",
        "검사는 7일 이내에 자료를 송부할 의무는 없다.",
        "검사는 3일 이내에 자료를 송부해야 한다.",
    ),
    (
        "force",
        "법원은 변호인을 선정할 의무가 있다.",
        "법원은 변호인을 선정할 수 있다.",
        "법원은 변호인을 선정해서는 안 된다.",
        "법원은 변호인을 해임할 수 있다.",
    ),
    (
        "force",
        "법원은 기록을 공개해서는 안 된다.",
        "법원은 기록을 공개할 수 없다.",
        "법원은 기록을 공개할 의무가 있다.",
        "법원은 기록을 보존할 의무가 있다.",
    ),
    (
        "condition",
        "법원은 필요하다고 인정한 경우 신문할 수 있다.",
        "법원은 필요하다고 인정한 경우 신문하는 것이 허용된다.",
        "법원은 필요하다고 인정한 경우 신문하지 못한다.",
        "법원은 신문할 수 있다.",
    ),
    (
        "negation",
        "변호인은 증거를 신청하지 못하는 것은 아니다.",
        "변호인은 증거를 신청할 수 있다.",
        "변호인은 증거를 신청하지 못한다.",
        "변호인은 증거를 신청해야 한다.",
    ),
    (
        "role",
        "피고인은 변호인을 선임할 수 있다.",
        "변호인을 피고인은 선임할 수 있다.",
        "피고인은 변호인을 선임할 수 없는 것이다.",
        "피고인은 변호인을 선임할 의무가 없다.",
    ),
]
DIRECTION = [
    ("동의는 공개의 필요조건이다.", "공개가 있으면 동의가 있다.", "동의가 있으면 공개가 있다."),
    ("신청은 개시의 충분조건이다.", "개시가 없으면 신청이 없다.", "개시가 있으면 신청이 있다."),
    ("허가는 열람의 필요조건이다.", "허가가 없으면 열람이 없다.", "허가는 열람의 충분조건이다."),
    (
        "승낙이 있어야만 효력이 있다.",
        "승낙은 효력의 필요조건이다.",
        "승낙은 효력의 필요충분조건이다.",
    ),
    (
        "승인은 집행의 필요충분조건이다.",
        "승인은 집행의 충분조건이다.",
        "승인은 보존의 필요조건이다.",
    ),
    ("항고가 있으면 심리가 있다.", "심리가 없으면 항고가 없다.", "항고가 없으면 심리가 없다."),
]


def examples():
    for group, p, e, c, u in CASES:
        for claim, label in ((e, YES), (c, NO), (u, UNKNOWN)):
            yield group, (p, claim), label
    for p, e, u in DIRECTION:
        yield "direction", (p, e), YES
        yield "direction", (p, u), UNKNOWN


def training_pairs():
    """Generate synthetic modality/role pairs; never read the exam or test fixture."""
    # Reserve entire articles used by the authored contrast sets.
    for key, b in sorted(STATUTES.items()):
        article = int(b.article.split("-")[0])
        if article >= 181 or article in {30, 33, 68, 163} or not b.actor or len(b.action) > 46:
            continue
        stem = " ".join(x for x in (b.actor, b.condition, b.action) if x)
        if b.mode == "의무":
            a, e, c = "하여야 한다", "할 의무가 있다", "할 필요가 없다"
        elif b.mode == "허용":
            a, e, c = "할 수 있다", "하는 것이 허용된다", "해서는 안 된다"
        else:
            a, e, c = "할 수 없다", "하지 못한다", "할 수 있다"
        yield (stem + a, stem + e), YES
        yield (stem + a, stem + c), NO
        yield (stem + a, "참고인은 " + stem[len(b.actor) :].strip() + a), UNKNOWN
        if b.mode == "허용":
            yield (stem + a, stem + "해야 한다"), UNKNOWN


def audit(model=None):
    cases = list(examples())
    pairs = [p for _, p, _ in cases]
    rules = [symbolic(*p)[0] for p in pairs]
    runs = {"rules": rules}
    train = list(training_pairs())
    if set(pairs) & {p for p, _ in train}:
        raise ValueError("duplicate training pair")
    if model is not None:
        base = model.predict(pairs)
        tuned = LegalHead(model, train).adjust(pairs, base)
        for name, outputs in (("klue", base), ("legal_head", tuned)):
            runs[name] = [s["label"] for s in outputs]
            runs["checked_" + name] = [
                adjudicate(r, s)[0] for r, s in zip(rules, outputs, strict=True)
            ]
    results = {}
    for name, predictions in runs.items():
        confusion = {k: Counter() for k in LABELS}
        misses = Counter()
        decisive = correct = 0
        for (group, _, expected), predicted in zip(cases, predictions, strict=True):
            confusion[expected][predicted or "hold"] += 1
            if predicted != expected:
                misses[group] += 1
            if predicted in (YES, NO):
                decisive += 1
                correct += predicted == expected
        results[name] = dict(
            matched=len(cases) - sum(misses.values()),
            confusion=confusion,
            errors_by_group=misses,
            decisive=decisive,
            correct_decisive=correct,
        )
    return dict(
        authored_pairs=len(cases), synthetic_training_pairs=len(train) if model else 0, runs=results
    )
