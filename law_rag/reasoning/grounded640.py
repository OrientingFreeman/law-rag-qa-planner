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
