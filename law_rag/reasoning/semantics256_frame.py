"""251. Immutable, source-addressed legal proposition. Unknown slots stay empty."""

from dataclasses import asdict, dataclass
import re
from .exam_live import digest
from .extract_schema import Span, span
from .meaning_frame import parse
from .meaning_clauses import Clause

SLOTS = {
    "subject": "actor",
    "object": "object",
    "action": "action",
    "requirement": "limit",
    "condition": "conditions",
    "exception": "exception",
    "temporal": "time",
    "authority": "authority",
    "procedure": "procedure",
    "negation": "negation",
}


@dataclass(frozen=True)
class Frame:
    source: str
    clauses: tuple[Clause, ...]
    fields: dict[str, tuple[Span, ...]]
    modality: str | None
    polarity: bool | None

    def trace(self):
        return asdict(self)

    def verify(self, text):
        if self != frame(text):
            raise ValueError("detached semantic frame")
        return digest(self.trace())


def frame(text):
    base = parse(text)
    fields = {k: base.axes[v] for k, v in SLOTS.items()}
    fields["requirement"] += tuple(u.location for u in base.units if u.link == "necessary")
    fields["exception"] += tuple(u.location for u in base.units if u.link == "exception")
    # Preserve the complete operative clause even when the modality is not recognized.
    fields["effect"] = (base.units[-1].location,)
    fields["modality"] = (base.atom.ending,) if base.atom else ()
    fields["polarity"] = fields["modality"]
    fields["temporal"] += tuple(
        span(text, *m.span()) for m in re.finditer(r"\d+\s*(?:시간|주일|분)|이내|경과한", text)
    )
    return Frame(
        base.source,
        base.units,
        fields,
        base.atom.family if base.atom else None,
        base.atom.positive if base.atom else None,
    )
