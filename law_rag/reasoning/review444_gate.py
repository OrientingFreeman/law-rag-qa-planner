"""439. Reconsider an empty syntax hold, never an adverse or ambiguous finding."""

from .exam_live import digest
from .joint_atoms import split
from .trial268_review import Scene, children, clean
from .integrated274_proof import validate
from .effect438_index import Reader as Statutory


def eligibility(idx, q, primary, extra, check, log):
    if (
        q.hold
        or q.context
        or q.topic
        or q.goal
        or q.day != idx.book.day
        or primary["stop"] != "review"
        or log["stop"] != "review"
        or check["state"] != "UNKNOWN"
        or not check["review"]
        or len(check["proofs"]) != 1
    ):
        return "held"
    if (
        primary["paths"] != {"primary": [], "application": []}
        or any(extra["paths"].values())
        or extra["detail"].get("blocked") != []
        or extra["detail"].get("missing") != []
    ):
        return "other_evidence"
    detail = primary["detail"]
    first = detail.get("initial", {})
    app = detail.get("application", {})
    if (
        set(detail) != {"initial", "application"}
        or first
        != dict(
            query=digest([q.text, "", q.day]),
            routes={"retrieved": 0},
            candidates=first.get("candidates"),
            methods=[],
            conclusion=None,
            stop="compound",
            evidence=digest([]),
        )
        or type(first.get("candidates")) is not int
        or first["candidates"] < 0
        or app.get("stop") != "compound"
        or app.get("children") != [0, 0]
    ):
        return "not_empty_compound"
    group = split(q.text)
    parts = children(clean(q.text))
    if (
        not group
        or not parts
        or group.op != "and"
        or parts[0] != "and"
        or len(group.parts) != 2
    ):
        return "layout"
    try:
        scene = Scene(q.text).audit()
    except ValueError:
        return "scene"
    if (
        scene["ambiguous"]
        or scene["changed"]
        or scene["facts"]
        or app
        != dict(
            stop="compound", children=[0, 0], raw=digest([q.text, "", ""]), scene=scene
        )
    ):
        return "scene"
    state, f, rows, p = Statutory(idx).evaluate(q)
    if (
        state != "proved"
        or f.kind != "stay"
        or len(rows) != 2
        or any(r[0] != "bound" or r[3] != ("statutory",) for r in rows)
        or p != check["proofs"][0]
        or len(p["derivation"]["trace"]) != 2
    ):
        return "unbound"
    validate(q, p)
    return "complete_compound"


def reconsider(engine, q, primary, extra, decide):
    check, log = decide(q, primary, extra)
    if engine.arm not in ("full", "augmented") or primary["stop"] != "review":
        return check, log
    status = eligibility(engine.registry, q, primary, extra, check, log)
    if status == "complete_compound":
        # Re-enter the entire conflict and scope pipeline. Never assign truth here.
        new, audit = decide(q, dict(primary, stop=""), extra)
        if (
            audit["stop"] == "proved"
            and new["state"] in ("TRUE", "FALSE")
            and not new["review"]
            and new["proofs"] == check["proofs"]
        ):
            return new, dict(
                audit, previous=digest([primary, extra, check]), clearance=status
            )
        status = "secondary_veto"
    return check, dict(log, clearance=status)
