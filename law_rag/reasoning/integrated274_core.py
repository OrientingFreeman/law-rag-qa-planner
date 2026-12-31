"""269. Evidence channels behind a single, question-independent request boundary."""

from dataclasses import dataclass, asdict
import re

from .exam_live import digest
from .exam_decisions import category
from .exam_commentary import requested
from .exam_authority_review import SECONDARY
from .exam_case_transfer import allegations
from .trial268_review import Review, assignment


@dataclass(frozen=True)
class Query:
    text: str
    day: str
    context: str = ""
    topic: str = ""
    goal: str = ""
    hold: str = ""

    @property
    def key(self):
        return digest(asdict(self))

    @classmethod
    def parse(cls, stem, layout, data):
        # A stem can contain every labelled assertion after the question mark.
        head, _, tail = stem.partition("?")
        qualifier = re.match(r"^\s*(\(다툼이 (?:있는 경우|있으면) 판례에 의함\))", tail)
        task = head + (" " + qualifier[1] if qualifier else "")
        effective, goal = assignment(stem, layout)
        topic = category(head)
        reason = ""
        if not effective.patterns:
            reason = "unknown_task"
        elif re.search(r"(?<![가-힣])가장\s*(?:옳|적절|타당|올바|부적절|정확|틀린)", head):
            reason = "relative"
        elif set(requested(task)) & (SECONDARY | {"constitutional"}):
            reason = "authority"
        elif allegations(data["claim"]) and not goal:
            reason = "identity"
        return cls(data["claim"], data["day"], data["context"], topic, goal, reason)


class Core:
    def __init__(self, engine):
        self.engine = engine
        self.application = Review(engine.book, engine.graph.graph)
        self.day = engine.book.day

    def search(self, q):
        if q.day != self.day or not q.text.strip():
            raise ValueError("invalid dated assertion")
        if q.hold:
            return dict(paths={}, stop=q.hold, detail={})
        if q.topic:
            if q.context or q.goal:
                return dict(paths={}, stop="composite_scope", detail={})
            paths, _ = self.engine.general.derive(q.text, topic=q.topic)
            return dict(paths={"category": paths}, stop="", detail=dict(topic=digest(q.topic)))
        paths, report = self.application.review(q.text, q.context, q.goal)
        if q.goal:
            return dict(
                paths={"application": paths},
                stop=report["stop"] if not paths else "",
                detail=report,
            )
        c, log = self.engine.decide(q.text, q.context)
        if c["claim"] != digest([q.text, q.context, q.day]):
            raise ValueError("query changed")
        blocked = c.get("review") or c["state"] == "CONFLICT" or report["stop"] == "conflict"
        return dict(
            paths={"primary": c["proofs"], "application": paths},
            stop="review" if blocked else "",
            detail=dict(initial=log, application=report),
        )
