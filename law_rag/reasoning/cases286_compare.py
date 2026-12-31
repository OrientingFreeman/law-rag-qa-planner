"""282. Contrast the two alleged events without a similarity score or a verdict."""

from dataclasses import dataclass, asdict
import re
from .cases286_events import Event, event, clean
from .exam_live import digest


@dataclass(frozen=True)
class Comparison:
    before: Event
    after: Event
    mode: str
    changed: tuple
    timing: str

    def trace(self):
        return dict(
            pair=digest(asdict(self)),
            mode=self.mode,
            changed=self.changed,
            timing=self.timing,
            actions=(self.before.action, self.after.action),
            interests=(self.before.object, self.after.object),
        )


def compare(text):
    quoted = re.fullmatch(r"‘([^‘’]+)’라는([^‘’]+)‘([^‘’]+)’라는([^‘’]+)", clean(text))
    if not quoted:
        return
    left, middle, right, end = quoted.groups()
    a, b = event(left), event(right)
    if not a or not b or a.actor != b.actor:
        return
    if middle == "공소사실을" and end == "내용으로변경한경우":
        mode = "replace"
    elif middle.rstrip(",") in (
        "공소사실로기소하였다가",
        "배임죄의공소사실로기소하였다가",
        "마약류관리에관한법률위반(향정)의공소사실로기소하였다가",
    ) and end in ("공소사실을예비적으로추가한경우", "사기죄의공소사실을예비적으로추가한경우", "사기범죄사실을예비적으로추가한경우"):
        if (
            middle.startswith("배임")
            and a.action != "encumber"
            or middle.startswith("마약")
            and a.action != "deliver"
            or end.startswith("사기")
            and b.action != "deceive"
        ):
            return
        mode = "alternative"
    else:
        return
    x, y = a.facts, b.facts
    if x.times == y.times:
        timing = "same_window"
    elif x.times[0] == y.times[0]:
        timing = "shared_start"
    elif max(x.times[0], y.times[0]) <= min(x.times[-1], y.times[-1]):
        timing = "overlap"
    else:
        timing = "separate"
    changes = [
        k
        for k in ("other", "action", "target", "object", "purpose")
        if getattr(a, k) != getattr(b, k)
    ]
    changes.extend(k for k in ("times", "amounts", "places") if getattr(x, k) != getattr(y, k))
    return Comparison(a, b, mode, tuple(changes), timing)
