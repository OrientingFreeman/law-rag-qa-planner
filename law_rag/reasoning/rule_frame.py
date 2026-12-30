"""Private linguistic frames. Only fingerprints leave the evaluation process."""

from dataclasses import asdict, dataclass
import re

from .exam_elements import elements, GUARD, EXCEPT, NEG
from .exam_live import digest
from .exam_modality import predicate, standard
from .rebuttal_search import terminal

BOUNDARY = re.compile(GUARD.pattern + r"|경우에|때에|라면|경우만|때만|한해서")
NEGATIVE = re.compile("아니|않|없|못하|불가능|금지")


@dataclass(frozen=True)
class Proposition:
    subject: tuple
    object: tuple
    action: tuple
    requirement: tuple
    exception: tuple
    time: tuple
    modality: str
    effect: str
    authority: tuple
    polarity: bool | None
    source_hash: str
    scope: str

    def fingerprint(self):
        return digest(asdict(self))


def frame(text, source=None):
    if not text.strip() or source is not None and source.text != text:
        raise ValueError("empty or detached proposition")
    e = elements(text)
    s = standard(text)
    parts = list(EXCEPT.finditer(s))
    main = s[: parts[0].start()].rstrip(".") if parts else s
    start = 0
    guards = []
    for m in BOUNDARY.finditer(main):
        clause = main[start : m.end()]
        guards.append((clause, bool(NEG.search(clause)), m[0]))
        start = m.end()
    exceptions = tuple(
        s[m.start() : n] for m, n in zip(parts, [p.start() for p in parts[1:]] + [len(s)])
    )
    effect = main[start:]
    p = predicate(effect)
    _, end, _ = terminal(effect)
    polarity = p.mode in {"의무", "허용"} if p.mode else (not NEGATIVE.search(end) if end else None)
    origin = (digest(source.trace()),) if source else ()
    return Proposition(
        e.actors,
        e.objects,
        e.actions,
        tuple(guards),
        exceptions,
        e.timing + e.quantities,
        p.mode,
        effect,
        origin + e.references,
        polarity,
        digest(text),
        s,
    )
