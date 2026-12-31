"""292. Add the four readers without accessing the surrounding options."""

from .transfer292_audit import Ablation
from .transfer292_intent import intent
from .transfer292_purpose import purpose
from .transfer292_rights import rights
from .transfer292_stage import stage


class Transfer(Ablation):
    def __init__(self, book, excluded=(), *, allow_note=True):
        super().__init__(book, excluded)
        self.allow_note = allow_note

    def review(self, q):
        if q.day != self.book.day or not q.text.strip():
            raise ValueError("invalid dated assertion")
        if q.goal:
            return super().review(q)
        text = "".join(q.text.split())
        if q.context:
            reader = purpose
        elif "국민참여재판" in text or text.startswith("상소의"):
            reader = rights
        elif "간이공판절차" in text or "증거로할수있었던" in text:
            reader = stage
        else:
            reader = intent
        opts = dict(allow_note=self.allow_note) if reader is stage else {}
        paths, info = reader(self.book, q, **opts)
        return self.keep(q, paths), dict(info, reader=reader.__name__)

    def decide(self, q, core, extra):
        check, log = super().decide(q, core, extra)
        reason = log["case_review"]["stop"]
        # A less specific route must not settle an ambiguity that the
        # source-bound reader explicitly identified. Preserve conflicts.
        if (
            reason
            in {
                "ambiguous_use",
                "missing_condition",
                "missing_election",
                "incomplete_cure",
                "unproved_scope",
                "different_act_or_deadline",
            }
            and log["stop"] == "proved"
        ):
            check = dict(check, state="UNKNOWN", review=True)
            log = dict(log, stop="incomplete_application", diagnosis=reason)
        if log["stop"] == "unresolved" and reason not in ("scope", "parse", "proved"):
            log["diagnosis"] = reason
        return check, log
