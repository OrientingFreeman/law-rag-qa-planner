"""Source-bound propositions for the optional 631–640 reader."""

from dataclasses import dataclass
from .auto570 import digest


@dataclass(frozen=True)
class Part:
    start: int
    end: int
    sign: bool | None
    concept: str = ""

    def quote(self, text):
        if (
            type(self.start) is not int
            or type(self.end) is not int
            or not 0 <= self.start < self.end <= len(text)
        ):
            raise ValueError("unbound offsets")
        if self.sign is not None and type(self.sign) is not bool:
            raise ValueError("unknown polarity")
        value = text[self.start : self.end]
        if not value.strip():
            raise ValueError("blank span")
        return value


@dataclass(frozen=True)
class Reading:
    source: str
    guards: tuple[Part, ...]
    effects: tuple[Part, ...]
    issues: tuple[str, ...] = ()

    def verify(self, text):
        if self.source != digest(text):
            raise ValueError("source changed")
        for group in self.guards, self.effects:
            if len(group) != len(set(group)):
                raise ValueError("duplicate span")
            for x in group:
                x.quote(text)
        return self

    @property
    def complete(self):
        return bool(
            self.guards
            and self.effects
            and not self.issues
            and all(x.sign is not None for x in self.guards + self.effects)
        )


# Keep offsets in the original text even when a publisher inserts extra spaces.
import re

_BOUNDARY = re.compile(
    r"경우(?:에는|에도|에|라면)?(?!의|를|로|와|이|인지)|(?:하|되|있|없|받|졌|였|했|한|졌었|되었|않았|었다|였다|한다|된다|다면)(?:다면|으면|면)|더라도|(?:한|된|는)이상|단계에서는|때에는|때에도|것이라면|경우라면"
)
_PRED = re.compile(
    r"(?:할수|될수|효력이|증거능력이|필요가|이유가|의무가)(?:있|없)|무효|유효|위법|적법|허용|인정|해당|부족|하여야|해야|못한다|않는다|아니다|위반|효력이발생"
)
_CITATION = re.compile(r"\([^()]{0,200}(?:판결|결정|참조)[^()]{0,24}\)")
_BREAK = re.compile(r"(?:다|이다)[.](?=\s|$)|\n+")
_NEG = re.compile(r"없|않|아니|못|무효|부족|위법")
_DIVIDE = re.compile(
    r"고서|(?:하|되|있|없|였|했|받|었|았)고|(?:하|되|있|없|였|했|받|었|았)으며|[，,]"
)


def _compact(text):
    positions = [i for i, c in enumerate(text) if not c.isspace()]
    return "".join(text[i] for i in positions), positions


def _parts(text, start, end):
    p = start
    for stop in [m.end() for m in _DIVIDE.finditer(text, start, end)] + [end]:
        a = p
        p = stop
        while a < stop and text[a] in " ,，\t\n":
            a += 1
        while stop > a and text[stop - 1] in "，, .\t\n":
            stop -= 1
        if a < stop:
            value = text[a:stop]
            neg = list(_NEG.finditer(value))
            yield Part(a, stop, None if len(neg) > 1 else not neg)


def _clause(text, start, end):
    s, pos = _compact(text[start:end])
    cuts = [
        m for m in _BOUNDARY.finditer(s) if m.start() >= 3 and _PRED.search(s, m.end())
    ]
    if not cuts:
        return
    cut = start + pos[cuts[-1].end() - 1] + 1
    guards = tuple(_parts(text, start, cut))
    effects = tuple(_parts(text, cut, end))
    if guards and effects:
        return Reading(digest(text), guards, effects).verify(text)


def extract_law(text):
    """Each sentence is a candidate. Do not pick the sentence using a claim."""
    visible = _CITATION.sub(lambda m: " " * len(m[0]), text)
    start = 0
    for stop in [m.end() for m in _BREAK.finditer(visible)] + [len(text)]:
        end = stop
        while end > start and visible[end - 1] in ". \t\n":
            end -= 1
        if end > start:
            row = _clause(text, start, end)
            if row:
                yield row
        start = stop
