"""Lossless scope in rule matching. Keep modality separate from the governed action."""

import re
from dataclasses import dataclass
from .exam_claims import ROLES
from .exam_entailment import ENDINGS, relation, YES, NO
from .exam_authorities import ENDINGS as CORE
from .exam_auto import normal

FORMS = {
    "허용": ("하는것이허용된다", "하는것은허용된다"),
    "금지": ("하는것이허용되지않는다", "하는것은허용되지않는다", "하면안된다"),
    "의무": ("할의무가있다", "해야만한다", "하지않으면안된다"),
    "의무없음": ("할필요가없다", "하지않아도된다", "할의무는없다", "해야하는것은아니다"),
}
SUFFIXES = sorted(
    ((x, m) for m in FORMS for x in set(CORE[m] + ENDINGS[m] + FORMS[m])),
    key=lambda p: (-len(p[0]), p),
)
OUTPUT = {"허용": "할수있다", "금지": "할수없다", "의무": "해야한다", "의무없음": "할의무가없다"}
OPPOSE = {"허용": "금지", "금지": "허용", "의무": "의무없음", "의무없음": "의무"}
PARTICLE = re.compile(rf"^({ROLES})(?:은|는|이|가)(?=\s)")
LIMIT = re.compile(
    "무조건|항상|언제나|예외없이|원칙적으로|특별한사정|예외적으로|오직|한하여|경우에만|불구하고|다만|제외|반드시"
)


@dataclass(frozen=True)
class Predicate:
    body: str
    mode: str

    @property
    def key(self):
        return self.body + OUTPUT.get(self.mode, "")

    def compare(self, other):
        if self.body != other.body:
            return None
        if self.mode == other.mode:
            return True
        if not self.mode or not other.mode:
            return None
        return {YES: True, NO: False}.get(relation(self.mode, other.mode))

    def reverse(self):
        if self.mode:
            return self.body + OUTPUT[OPPOSE[self.mode]]


def standard(text):
    s = normal(text.replace("․", "·").strip())
    s = re.sub(r"^「형사소송법」상(?=[가-힣])", "", s)
    s = re.sub(r"(?<=인)때에는", "경우에는", s)
    s = re.sub(r"(?<=하지)아니한(?=경우|때)", "않은", s)
    s = s.replace("하지아니한다", "하지않는다")
    return s


def predicate(text):
    s = standard(text)
    for end, mode in SUFFIXES:
        if s.endswith(end):
            body = s[: -len(end)]
            if len(body) >= 2 and not body.endswith(
                ("라고", "다고", "하지않", "아니", "않아도", "아니할수", "않을수")
            ):
                return Predicate(body, mode)
            break
    return Predicate(s, "")


def topical(text):
    """Only an independent initial actor, never a party inside a conditional."""
    s = standard(text)
    if not PARTICLE.match(text) or re.search(r"경우|때에|이라면|한하여|거나|아니면", s):
        return s
    return standard(PARTICLE.sub(r"\1:", text))


def readings(text):
    """Retry only canonical word endings and unambiguous subject particles.
    Never replace a conditional, an object, a role name or an embedded quotation.
    """
    body = text.strip().rstrip(".")
    modal = re.sub(r"하는\s*것(?:이|은)\s*허용되지\s*(?:아니한다|않는다)$", "할 수 없다", body)
    modal = re.sub(r"하는\s*것(?:이|은)\s*허용된다$", "할 수 있다", modal)
    if modal != body and predicate(body) != predicate(modal):
        return
    initial = PARTICLE.match(modal)
    if modal != body:
        yield modal + "."
    if not initial:
        return
    actor = initial[1]
    rest = modal[initial.end() :]
    # In a negative relative clause the particle is not a replaceable subject.
    if re.match(r"\s*(?:아닌|아니라|아닐|바로|아니고|아니면)", rest):
        return
    final = (ord(actor[-1]) - 0xAC00) % 28
    particle = initial[0][-1]
    alt = ("이" if final else "가") if particle in "은는" else ("은" if final else "는")
    yield actor + alt + rest + "."
