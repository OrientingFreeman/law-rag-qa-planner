"""253. Compare complete directed propositions. No score thresholds or partial votes."""

from dataclasses import asdict, dataclass
import re

from .exam_live import digest
from .meaning_atom import terminal
from .exam_modality import predicate
from .exam_structure import terminal as grammatical
from .semantics256_normal import normalize

SIGNS = {
    "허용": ("permission", True),
    "금지": ("permission", False),
    "의무": ("duty", True),
    "의무없음": ("duty", False),
}
LIMIT = re.compile(
    r"경우에만|경우에는|때에는|제외|없는한|한하여|다만|있으면|없으면|하면|되면|한다면|인경우|하더라도"
)
UNSAFE = re.compile(r"또는|거나|다만|그리고|아니면|않을수|않아도|없지|아니할수|[.。](?!\d)")


@dataclass(frozen=True)
class Term:
    stem: str
    mode: str
    positive: bool


def term(value):
    # Prefer exact terminal atoms. Also accept previously registered modal forms
    # only if parsing did not silently change anything in the stem.
    a = terminal(value)
    if a:
        return Term(a.stem, a.family, a.positive)
    # Reuse the older modal grammar on the final slot only. Keep factual
    # capability and nested negatives out of deontic inference.
    stem, kind, sign = grammatical(value)
    if (
        kind in ("의무", "허용")
        and stem
        and not re.search("물리적|사실상|기술적|가능성|다고$|않$|아니$|못$", stem)
    ):
        return Term(stem, SIGNS[kind][0], sign == "+")
    p = predicate(value)
    if p.mode and value.startswith(p.body):
        return Term(p.body, *SIGNS[p.mode])


@dataclass(frozen=True)
class Alignment:
    premise: str
    assertion: str
    changes: tuple
    relation: str

    def trace(self):
        return asdict(self)


def align(premise, assertion):
    p, h = normalize(premise), normalize(assertion)
    a, b = term(p.value), term(h.value)

    def fields(n, t):
        return {k: tuple(x.read(t) for x in slots) for k, slots in n.original.fields.items()}

    left, right = fields(p, premise), fields(h, assertion)
    changed = [k for k in left if left[k] != right[k]]
    result = "neutral"
    if a and b:
        if a.stem != b.stem:
            changed.append("residual")
            # A missing qualification cannot invert or validate an assertion.
            if LIMIT.findall(a.stem) != LIMIT.findall(b.stem):
                result = "conditional"
        elif a.mode == b.mode:
            if a.positive == b.positive:
                result = "entailment"
            elif not UNSAFE.search(a.stem) and a.mode in {
                "permission",
                "duty",
                "membership",
                "admissible",
                "recognition",
                "application",
                "force",
                "valid",
                "violation",
            }:
                result = "contradiction"
    return Alignment(digest(asdict(p)), digest(asdict(h)), tuple(changed), result)


def resolve(relations):
    seen = set(relations)
    if seen - {"entailment", "contradiction", "conditional", "neutral", "conflict"}:
        raise ValueError("unknown inference")
    if "conflict" in seen or {"entailment", "contradiction"} <= seen:
        return "conflict"
    return next((r for r in ("entailment", "contradiction", "conditional") if r in seen), "neutral")
