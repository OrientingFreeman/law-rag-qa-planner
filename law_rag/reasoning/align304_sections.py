"""299. Recover section coordinates without inventing a correspondence by position."""

from dataclasses import dataclass
import re

from .exam_live import digest

LETTERS = "가나다라마바사아자차카타파하"
HEADER = re.compile(r"^\s*(?:【\s*판\s*결\s*요\s*지\s*】|판결요지\s*[:：])\s*")
MARK = re.compile(
    r"[\[［]\s*(\d+)\s*[\]］]|(?<!\S)([가나다라마바사아자차카타파하])[.]\s+|(?m:^[ \t]*(\d{1,2})[.)]\s+)"
)
BROKEN = re.compile(r"(?:[\[［]\s*\d+|(?<!\S)\d+[\]］])")


@dataclass(frozen=True)
class Item:
    number: int
    start: int
    end: int
    raw: str

    @property
    def stamp(self):
        return (self.number, self.start, self.end, digest(self.raw))


@dataclass(frozen=True)
class Layout:
    state: str
    items: tuple[Item, ...] = ()


def restore(text):
    header = HEADER.match(text)
    start = header.end() if header else 0
    if not text[start:].strip():
        return Layout("missing")
    marks = list(MARK.finditer(text, start))
    if marks:
        if (
            text[start : marks[0].start()].strip()
            or len({m.lastindex for m in marks}) != 1
        ):
            return Layout("ambiguous")
        cuts = [
            (
                LETTERS.index(m[2]) + 1 if m[2] else int(m[1] or m[3]),
                m.end(),
                marks[i + 1].start() if i + 1 < len(marks) else len(text),
            )
            for i, m in enumerate(marks)
        ]
        # Gaps can be missing text. Never silently renumber them.
        if [n for n, _, _ in cuts] != list(range(1, len(cuts) + 1)):
            return Layout("numbering")
    else:
        cuts = [(0, start, len(text))]
    result = []
    for n, a, b in cuts:
        raw = text[a:b]
        if BROKEN.search(raw) or not raw.strip():
            return Layout("broken")
        left = a + len(raw) - len(raw.lstrip())
        right = a + len(raw.rstrip())
        result.append(Item(n, left, right, text[left:right]))
    return Layout(
        "recovered" if header or (marks and marks[0].lastindex != 1) else "plain",
        tuple(result),
    )


def references_for(raw, number):
    """Prevent unnumbered multi-item references from sliding onto the wrong rule."""
    layout = restore(raw)
    if not layout.items:
        return ""
    if len(layout.items) == 1 and not layout.items[0].number:
        return layout.items[0].raw
    return next((x.raw for x in layout.items if x.number == number), "")
