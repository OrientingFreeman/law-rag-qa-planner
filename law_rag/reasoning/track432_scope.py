"""427. Only explicit trial types. Eligibility and exclusion are not trial types."""

from dataclasses import dataclass
import re

TRACKS = {
    "통상의재판": "ordinary",
    "통상재판": "ordinary",
    "통상형사재판": "ordinary",
    "통상의형사재판": "ordinary",
    "일반형사재판": "ordinary",
    "국민참여재판": "jury",
}
EVENTS = {
    "공판준비절차": "referral",
    "공판준비기일": "hearing",
    "공판준비기일의지정": "hearing",
}
T = "(?P<track>" + "|".join(TRACKS) + ")에서(?:는)?"
E = "(?P<event>" + "|".join(EVENTS) + ")[은는]"
PREFIX = tuple(re.compile(x) for x in (E + T, T + E, T))


@dataclass(frozen=True)
class Scope:
    track: str
    event: str


def split_scope(s, shared=None):
    for pattern in PREFIX:
        m = pattern.match(s)
        if not m:
            continue
        event = EVENTS.get(m.groupdict().get("event"), shared)
        if not event or (shared and shared != event):
            return
        return Scope(TRACKS[m["track"]], event), s[m.end() :]
