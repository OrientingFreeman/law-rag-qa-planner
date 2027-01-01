"""421. Local entity bindings, never shared across propositions."""

from dataclasses import dataclass
import re

PERSON = r"[甲乙丙丁戊己庚辛壬癸]"
LABEL = re.compile(
    rf"(?P<person>{PERSON})|(?<![A-Z])(?P<court>[A-Z])(?=\s*(?:지방법원|고등법원|가정법원))"
)
PARTICLE = re.compile(
    r"\s*(으로부터|로부터|에게서|에게|한테|으로|까지|부터|[과와이가을를은는의도])"
)


@dataclass(frozen=True)
class Mention:
    source: str
    start: int
    end: int
    kind: str
    identity: str
    particle: str


def mentions(text, context=""):
    """One namespace per kind per call. Context is attributed, never spliced."""
    names = {"person": {}, "court": {}}
    out = []
    for field, raw in (("context", context), ("text", text)):
        for m in LABEL.finditer(raw):
            kind = m.lastgroup
            table = names[kind]
            identity = table.setdefault(m[0], kind + str(len(table)))
            suffix = PARTICLE.match(raw, m.end())
            out.append(
                Mention(
                    field,
                    m.start(),
                    m.end(),
                    kind,
                    identity,
                    suffix[1] if suffix else "",
                )
            )
    return tuple(out)


def canonical(raw):
    chunks = []
    pos = 0
    for m in mentions(raw):
        chunks.extend((raw[pos : m.start], "{" + m.identity + "}"))
        pos = m.end
    return "".join(chunks) + raw[pos:]
