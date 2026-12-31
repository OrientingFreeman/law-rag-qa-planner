"""312. Turn a constrained reading into a source-bound candidate, never a conclusion."""

from dataclasses import dataclass, asdict
from .align304_logic import proposition
from .align304_context import attached
from .auto298_text import paragraphs
from .exam_live import digest
from .propose316_local import decode, prompt


@dataclass(frozen=True)
class Candidate:
    scope: int
    effect: int
    article: str
    source: str
    document: str
    span: tuple
    raw_hash: str
    fields: dict
    input_hash: str

    def trace(self):
        return asdict(self)


def expected(p):
    """An internal structural check. It is not an expert label."""
    if not p:
        return 0, 0
    scope = 3 if p.frame.limits or p.exceptions or p.tail else 2 if p.conditions else 1
    effect = (
        2
        if not p.frame.sign
        else (
            3
            if p.frame.effect in ("duty", "required", "necessary", "required_form")
            else 1
        )
    )
    return scope, effect


def parse_record(task, packet):
    if not isinstance(task, dict) or set(task) != {
        "kind",
        "text",
        "options",
        "titles",
        "prompt",
        "source",
    }:
        raise ValueError("unexpected fields")
    options = task["options"]
    if (
        not isinstance(options, list)
        or len(options) != 3
        or len(set(options)) != 3
        or task["kind"] not in ("implicit", "masked")
        or task["prompt"] != digest(prompt(task["text"], task["titles"]))
    ):
        raise ValueError("option or prompt mismatch")
    a, b, c = decode(task["text"], task["titles"], packet)
    return a, b, options[c - 1] if c else ""


def extract(doc, span, task, labels):
    """Use the complete sentence; never rephrase a rule using generated prose."""
    if task["kind"] != "implicit":
        raise ValueError("masked probes are evaluation-only")
    a, b = span
    text = doc["body"][a:b]
    if not 0 <= a < b <= len(doc["body"]) or text != task["text"]:
        raise ValueError("detached source")
    scope, effect, article = labels
    if (
        type(scope) != int
        or type(effect) != int
        or scope not in range(4)
        or effect not in range(4)
        or article not in ["", *task["options"]]
    ):
        raise ValueError("unlicensed output")
    rows = paragraphs(doc)
    for i, row in enumerate(rows):
        if (row.start, row.end) != (a, b):
            continue
        if row.kind != "principle" or attached(rows, i):
            return None
        p = proposition(text)
        if not p:
            return None
        fields = p.trace()
        fields.pop("polarity")
        return Candidate(
            scope,
            effect,
            article,
            task["source"],
            digest(doc),
            (a, b),
            digest(text),
            fields,
            digest(task),
        )
    return None
