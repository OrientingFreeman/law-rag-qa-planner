"""286. Feed case findings into the existing single-claim conflict and proof gates."""

from .cases286_identity import identity
from .cases286_evidence import evidence
from .cases286_scope import scope
from .rules280_apply import Application
from .integrated274_proof import validate


class Cases(Application):
    def review(self, q):
        if q.day != self.book.day or not q.text.strip():
            raise ValueError("invalid dated claim")
        reader = identity if q.goal else evidence if q.context else scope
        paths, info = reader(self.book, q)
        for p in paths:
            if p["request"] != q.key:
                raise ValueError("incorrect case")
            validate(q, p)
        return paths, dict(info, reader=reader.__name__)

    def decide(self, q, core, extra):
        paths, info = self.review(q)
        if paths:
            groups = core["paths"]
            stop = core["stop"]
            # Discharge only the old comparison placeholder and only if the
            # source-bound comparison is the sole path for this task.
            if (
                stop == "identity"
                and core["detail"].get("stop") == "identity"
                and q.goal
                and info["reader"] == "identity"
                and not q.hold
                and groups == {"application": []}
                and not extra["paths"]
            ):
                stop = ""
            core = dict(
                core, stop=stop, paths=dict(groups, application=[*groups["application"], *paths])
            )
        check, log = super().decide(q, core, extra)
        if info["stop"] in ("unproved_scope", "ambiguous_use") and log["stop"] == "unresolved":
            log["diagnosis"] = info["stop"]
        return check, dict(log, case_review=info)
