"""Candidate retrieval and inference from Korean judicial reasons. No answer fields."""

from dataclasses import dataclass
import re

from .auto570 import REASONS, OTHER, terms, compact, digest
from .meaning_atom import terminal


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    text: str

    def verify(self, body):
        if not (
            0 <= self.start < self.end <= len(body)
            and body[self.start : self.end] == self.text
        ):
            raise ValueError("changed source or offsets")
        return self


def passages(body):
    marker = REASONS.search(body)
    if not marker:
        return
    tail = body[marker.end() :]
    stop = re.search(r"【|대법관\s|재판장\s*대법관", tail)
    for match in re.finditer(
        r"[^\n]+?(?:다\.(?=\s|$)|(?=\n|$))", tail[: stop.start() if stop else None]
    ):
        t = match[0].strip()
        if not 12 <= len(t) <= 650 or not t.endswith("다.") or OTHER.search(t):
            continue
        start = marker.end() + match.start() + len(match[0]) - len(match[0].lstrip())
        yield Span(start, start + len(t), t).verify(body)


def dice(a, b):
    return 2 * len(a & b) / max(1, len(a) + len(b))


def lexical(q, bank):
    words = terms(q)
    return [dice(words, terms(p.text)) for p in bank]


def vote(text):
    a = terminal(text)
    return a.positive if a else None
