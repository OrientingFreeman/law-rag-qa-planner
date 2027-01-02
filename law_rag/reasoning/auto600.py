"""595–599. Attach isolated court evidence to the live decision interface."""

from .auto594 import Reader as Scoped
from .integrated274_proof import validate
from .exam_live import digest


class Reader(Scoped):
    stage = 600

    def verify(self, q, proof):
        validate(q, proof)
        if (
            proof.get("request") != q.key
            or proof.get("method") != f"auto{self.stage}"
            or len(proof["trace"]) != 1
        ):
            raise ValueError("foreign or detached decision")
        t = proof["trace"][0]
        d = self.docs.get(t["id"])
        if not d or digest(d) != t["document"]:
            raise ValueError("changed source")
        rules = [
            r for r in self.extract_rules(d) if r.trace() == t and self.active(r, q.day)
        ]
        if len(rules) != 1 or self.relation(q.text, rules[0]) is not proof["truth"]:
            raise ValueError("unsupported conclusion")


class Integrated:
    """Preserve holds. Independent contradiction blocks projection, never breaks ties."""

    def __init__(self, primary, court, *, authority=None):
        self.primary = primary
        self.court = court
        self.authority = authority

    def decide(self, q, primary, extra):
        old, log = self.primary.decide(q, primary, extra)
        if old.get("query", q.key) != q.key:
            raise ValueError("changed original request")
        if (
            q.hold
            or (
                q.context
                and not getattr(self.court, "supports_context", lambda _: False)(q)
            )
            or q.goal
            or q.topic
            or old["review"]
            or old["state"] == "CONFLICT"
            or log["stop"] not in {"unresolved", "proved"}
        ):
            return old, log
        for proof in old["proofs"]:
            validate(q, proof)
            if proof.get("request", q.key) != q.key:
                raise ValueError("changed proof scope")
        fresh, _ = self.court.decide(q)
        if fresh["query"] != q.key:
            raise ValueError("different proposition")
        if not fresh["proofs"]:
            return old, log
        for proof in fresh["proofs"]:
            self.court.verify(q, proof)
            if self.authority is not None and not self.authority(
                proof["trace"][0]["id"]
            ):
                return old, dict(log, court_hold="source_review")
        votes = {p["truth"] for p in fresh["proofs"] + old["proofs"]}
        if old["state"] in {"TRUE", "FALSE"}:
            votes.add(old["state"] == "TRUE")
        if len(votes) > 1:
            return dict(
                old,
                state="CONFLICT",
                review=True,
                proofs=old["proofs"] + fresh["proofs"],
            ), dict(log, stop="conflict")
        if (
            fresh["review"]
            or fresh["state"] not in {"TRUE", "FALSE"}
            or old["state"] != "UNKNOWN"
            or old["proofs"]
            or log["stop"] != "unresolved"
        ):
            return old, log
        if votes != {fresh["state"] == "TRUE"}:
            raise ValueError("invalid court verdict")
        return dict(old, state=fresh["state"], proofs=fresh["proofs"]), dict(
            log, stop="proved", court=digest(fresh["proofs"])
        )
