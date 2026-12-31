"""Compare only the terminal force of the same action under identical scope."""

import re
from dataclasses import dataclass

from .logic_scope import scoped
from .logic_tree import clean

FORMS = {
    "permission": ("할수있다", "하는것이허용된다", "할수없는것은아니다"),
    "prohibition": ("할수없다", "하는것이허용되지않는다", "하여서는아니된다"),
    "duty": ("하여야한다", "해야한다", "할의무가있다", "할의무가없는것은아니다"),
    "no_duty": ("할의무가없다", "할필요가없다", "해야하는것은아니다", "하여야하는것은아니다"),
}
FORCE = {
    "permission": ("permission", True),
    "prohibition": ("permission", False),
    "duty": ("duty", True),
    "no_duty": ("duty", False),
}
ENDINGS = sorted(((e, k) for k, v in FORMS.items() for e in v), key=lambda x: -len(x[0]))


@dataclass(frozen=True)
class Modal:
    family: str
    positive: bool
    stem: str
    guards: tuple
    exceptions: tuple

    def compare(self, other):
        if not other or (self.family, self.stem, self.guards, self.exceptions) != (
            other.family,
            other.stem,
            other.guards,
            other.exceptions,
        ):
            return
        if self.positive == other.positive:
            return True
        # An opposite conclusion under an exception, a necessary condition, or
        # only one branch of a compound can't refute the entire rule here.
        if not self.exceptions and all(x[0] == "if" for x in self.guards):
            return False


def modal(text):
    s = clean(text)
    # No generalization over an unparsed coordination or a narrower quantifier.
    if re.search(
        r"하거나|거나|[.](?!다만)|[‘’“”]|반드시|한해서|항상|아니면|아니할|하지않|하고,|수있고|수없고|해야하고|에도불구|미만|예외없이|일부만|또는|전조|각호|전항|준용|더라도|없으나|있으나",
        s,
    ):
        return
    tree = scoped(s)
    if not tree:
        return
    guards = []
    node = tree.base
    while node.op in ("if", "only_if", "even_if"):
        guards.append((node.op, node.text, node.parts[0]))
        node = node.parts[1]
    if node.op not in ("not", "atom"):
        return
    base = s.partition(".")[0]
    for end, key in ENDINGS:
        if base.endswith(end):
            stem = base[: -len(end)]
            if not stem or stem.endswith(("아니", "않", "못", "말아", "아니하", "제외")):
                return
            return Modal(*FORCE[key], stem, tuple(guards), tree.exceptions)
