"""301. Reversible, bounded paraphrases. Never use similarity to license a proof."""

import re
from .auto298_frame import parse
from .auto298_text import normalize
from .exam_claims import ROLES

# Same legal operation, same modal force. No implication from permission to duty.
FORMS = (
    ("하는것이허용되지않는다", "하는것은허용되지않는다"),
    ("하는것이허용된다", "하는것은허용된다"),
    ("하도록할의무가있다", "하도록해야한다"),
    ("하여야만한다", "해야한다"),
    ("해야만한다", "해야한다"),
    ("할의무는없다", "할의무가없다"),
    ("하지않아도된다", "할의무가없다"),
    ("하지않으면안된다", "해야한다"),
    ("할필요는없다", "할필요가없다"),
    ("할수있다고보아야한다", "할수있다"),
    ("할수없다고보아야한다", "할수없다"),
    ("적용되는것이다", "적용된다"),
    ("인정되는것이다", "인정된다"),
    ("하는것이필요하다", "할필요가있다"),
    ("하는것은필요하다", "할필요가있다"),
    ("인정할수는없다", "인정할수없다"),
    ("인정되지않는다고보아야한다", "인정되지않는다"),
    ("에해당하는것이다", "에해당한다"),
    ("효력은없다", "효력이없다"),
    ("증거능력은없다", "증거능력이없다"),
    ("증거능력은있다", "증거능력이있다"),
    ("하여야할의무가있다", "해야한다"),
)
# Voice inversion only for a single named actor, a single noun and a transitive action.
ACTION = r"제출|작성|발부|송달|교부|선임|신청|통지|제기|선고|지정"
VOICE = re.compile(
    rf"([가-힣]{{2,20}})(?:이|가|은|는)({ROLES})에의하여({ACTION})(될수있다|될수없다|되어야한다)"
)
VOICE_END = {"될수있다": "할수있다", "될수없다": "할수없다", "되어야한다": "해야한다"}


def particle(word, closed, open_):
    return closed if (ord(word[-1]) - 0xAC00) % 28 else open_


def canonical(text):
    s = normalize(text)
    if m := VOICE.fullmatch(s):
        obj, actor, act, end = m.groups()
        if not re.search(
            r"경우|때|만|거나|또는|아니|않|항상|반드시|그리고|제외|(?:^|[을를])각", obj
        ):
            s = (
                actor
                + particle(actor, "은", "는")
                + obj
                + particle(obj, "을", "를")
                + act
                + VOICE_END[end]
            )
    s = (
        re.sub(
            rf"^({ROLES})(?:이|가)(?!외|하|되|같|라|고|나|아닌)(?=[가-힣])",
            lambda m: m[1] + particle(m[1], "은", "는"),
            s,
        )
        if not re.search(r"경우|때|다면|아니면|한정|만이|거나|다만|하더라도", s)
        else s
    )
    for source, target in FORMS:
        if s.endswith(source):
            s = s[: -len(source)] + target
            break
    return s


def read(text):
    return parse(canonical(text))
