"""Conservative sentence pairs. No change of party, quantified scope or exception by deletion."""

import re
from .exam_modality import standard, predicate, PARTICLE
from .exam_readings import reading
from .exam_entailment import symbolic, implications, YES, NO
from .exam_refutation import assess, RISK
from .exam_claims import components
from .exam_scope import branches, scoped_exception

# Only whole terminal inflections are interchangeable.
REWRITE = (
    ("하지않으면안된다", "해야한다"),
    ("할의무가없는것은아니다", "해야한다"),
    ("할수없는것은아니다", "할수있다"),
    ("하지못하는것은아니다", "할수있다"),
    ("해당하지않는것은아니다", "해당한다"),
    ("인정되지아니한다", "인정되지않는다"),
    ("하는것이허용되지않는다", "할수없다"),
    ("하는것은허용되지않는다", "할수없다"),
    ("하는것이허용된다", "할수있다"),
    ("하는것은허용된다", "할수있다"),
    ("하지않아도된다", "할의무가없다"),
    ("할의무를부담한다", "해야한다"),
    ("할의무가있다", "해야한다"),
    ("하여야한다", "해야한다"),
)
POLARITY = (
    ("된다", "되지않는다"),
    ("해당한다", "해당하지않는다"),
    ("유효하다", "무효이다"),
    ("효력이있다", "효력이없다"),
    ("필요하다", "필요하지않다"),
    ("인정한다", "인정하지않는다"),
)
QUANTIFIER = re.compile("모든|모두|전부|일부|항상|언제나|예외없이|반드시|적어도|않을수|아니할수")
AMBIG = re.compile("라고|다고|여부|주장|다만|그러나|또는|거나|[“”‘’?!]|경우에만|때에만|반드시")
EMBED = re.compile("아니라|아닌|아니고|아닐|아니면|곧|바로")


def canonical(text):
    body = standard(text)
    m = PARTICLE.match(text.strip())
    if m and not EMBED.match(body[len(m[1]) + 1 :]) and not AMBIG.search(body):
        body = m[1] + ":" + body[len(m[1]) + 1 :]
    for before, after in REWRITE:
        if body.endswith(before):
            root = body[: -len(before)]
            if root and not root.endswith(("아니", "않", "말아", "못", "아니할", "않을")):
                body = root + after
            break
    return body


def relation(source, claim):
    if not source.strip() or not claim.strip():
        return None
    if implications(source) or implications(claim):
        verdict, _ = symbolic(source, claim)
        return {YES: True, NO: False}.get(verdict)
    if rs := branches(source):
        return scoped_exception(rs, claim)
    raw = standard(source), standard(claim)
    if min(map(len, raw)) < 6 or any(RISK.search(x) for x in raw):
        return None
    if raw[0] == raw[1]:
        return True
    if any("." in x for x in raw):
        a, b = components(source), components(claim)
        if len(a) == len(b) > 1:
            values = [relation(p, q) for p, q in zip(a, b, strict=True)]
            if False in values:
                return False
            if all(values):
                return True
        return None
    a, b = canonical(source), canonical(claim)
    if a == b:
        return True
    if QUANTIFIER.search(a) or QUANTIFIER.search(b):
        return None
    if reading(source) == reading(claim):
        return True
    if not (AMBIG.search(a) or AMBIG.search(b)):
        for yes, no in POLARITY:
            for x, y in ((a, b), (b, a)):
                if x.endswith(yes) and y.endswith(no) and x[: -len(yes)] == y[: -len(no)]:
                    root = x[: -len(yes)]
                    if len(root) >= 4 and not root.endswith(
                        ("안", "못", "아니", "않아도", "어야", "여야", "해야", "않으면")
                    ):
                        return False
    left, right = predicate(a), predicate(b)
    if left.mode and right.mode and (v := left.compare(right)) is not None:
        return v
    return assess(source, claim).value
