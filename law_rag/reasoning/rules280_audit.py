"""275. Track the first unproved obligation without treating search counts as proof."""

from dataclasses import dataclass, field


@dataclass
class Audit:
    query: str
    topic: str
    events: list = field(default_factory=list)

    def test(self, phase, ok, **details):
        if self.events and not self.events[-1]["ok"]:
            raise ValueError("cannot skip a failed check")
        self.events.append(dict(phase=phase, ok=bool(ok), **details))
        return bool(ok)

    def report(self):
        if not self.events:
            raise ValueError("no observations")
        last = self.events[-1]
        return dict(
            query=self.query,
            topic=self.topic,
            checks=self.events,
            first_failure=None if last["ok"] else last["phase"],
        )


def diagnosis(log, audit):
    if log["query"] != audit["query"]:
        raise ValueError("unrelated diagnostics")
    if log["stop"] != "unresolved":
        return log["stop"]
    initial = log["initial"]
    stop = initial.get("application", {}).get("stop")
    if stop in ("binding", "compound", "parse", "conditions"):
        return stop
    failure = audit["first_failure"]
    if failure == "discovery" and not initial.get("initial", {}).get("candidates"):
        return "no_candidates"
    return failure or "undetermined"
