"""272. One signed proof graph per isolated proposition. No weights or cross-claim edges."""

from datetime import date
from .exam_live import digest
from .compound_tree import Node, Formula
from .compound_signed import Support, decide
from .semantics256_normal import normalize
from .integrated274_routes import plan


def node(data):
    return Node(data["op"], tuple(node(p) for p in data["parts"]), data["text"])


def verify_derivation(q, p):
    d = p.get("derivation")
    if d is None:
        return
    if d["truth"] is not p["truth"]:
        raise ValueError("changed derivation")
    if "formula" in d:
        tree = p["tree"]
        formula = Formula(
            node(tree["result"]), node(tree["guard"]) if tree["guard"] else None, tree["direction"]
        )
        scope = digest([q.text, q.day, p["method"]])
        slots = [Support(k, r["value"], tuple(r["evidence"]), scope) for k, r in d["trace"].items()]
        if {s for x in slots for s in x.evidence} != {digest(t) for t in p["trace"]} or decide(
            formula, scope, slots
        ) != d:
            raise ValueError("incomplete compound")
    elif (
        d["query"] != digest([normalize(q.text).value, ""])
        or d["trace"] != p["trace"]
        or d["ids"] != p["ids"]
        or d["hashes"] != p["hashes"]
    ):
        raise ValueError("unbound normalization")


def check_steps(steps, refs):
    # Some older methods record just human-readable stage names. Their full proof
    # stays an atomic node. New typed chains must be topologically ordered.
    if not steps or not isinstance(steps[0], dict):
        return []
    outputs = {s["output"][0] for s in steps}
    known = {}
    leaves = {}
    for s in steps:
        k, v = s["output"]
        if (
            k in known
            or type(v) != bool
            or not s["input"]
            or not s["sources"]
            or not set(s["sources"]) <= refs
        ):
            raise ValueError("detached inference")
        for key, value in s["input"]:
            if type(value) != bool or (key in outputs and known.get(key) is not value):
                raise ValueError("cycle or missing premise")
            if key not in outputs and leaves.setdefault(key, value) is not value:
                raise ValueError("contradictory premise")
        known[k] = v
    return steps


def validate(q, p):
    if type(p.get("truth")) != bool or not p.get("method"):
        raise ValueError("invalid verdict")
    if "query" in p and p["query"] not in (digest(q.text), digest([q.text, q.context])):
        raise ValueError("different proposition")
    if "claim_hash" in p and p["claim_hash"] != digest(q.text):
        raise ValueError("different text")
    if not p["ids"] and not (p["method"] == "explicit_clock" and len(set(p["facts"])) == 2):
        raise ValueError("unsourced verdict")
    refs = {}
    for key, h, t in zip(p["ids"], p["hashes"], p["trace"], strict=True):
        if (
            not key
            or not h
            or t["id"] != key
            or t.get("hash", h) != h
            or date.fromisoformat(t["day"]) > date.fromisoformat(q.day)
        ):
            raise ValueError("broken source binding")
        if "document" in t and not t["document"]:
            raise ValueError("missing authority")
        refs[digest([key, h, t["day"]])] = dict(id=key, hash=h, day=t["day"])
    verify_derivation(q, p)
    steps = check_steps(p.get("steps", []), set(map(digest, p["trace"])))
    return refs, steps


def resolve(q, core, extra):
    expected = plan(q)
    if tuple(extra["detail"]["routes"]) != expected or core["paths"].keys() & extra["paths"].keys():
        raise ValueError("incompatible routes")
    groups = {**core["paths"], **extra["paths"]}
    # For shared facts the primary reader also runs the context-bound event
    # and recording adapters. These belong to the application channel.
    if q.context and expected == ("application",) and not q.goal:
        groups["application"] = [*groups.pop("primary", ()), *groups.get("application", ())]
    if set(groups) != set(expected):
        raise ValueError("unexpected route")
    nodes = {}
    edges = {}
    results = {}
    for route, paths in sorted(groups.items()):
        for p in paths:
            sources, steps = validate(q, p)
            nodes.update(sources)
            # The same authority may be reached along several independent routes.
            # Retain the provenance of each route without manufacturing votes.
            k = digest([q.key, p["truth"], sorted(sources), p.get("facts", [])])
            edge = edges.setdefault(
                k, dict(claim=q.key, inputs=sorted(sources), sign=p["truth"], routes={})
            )
            edge["routes"][digest(p)] = dict(channel=route, method=p["method"], steps=steps)
            if k not in results or digest(p) < digest(results[k]):
                results[k] = p
    proofs = [results[k] for k in sorted(results)]
    signs = {p["truth"] for p in proofs}
    stop = q.hold or core["stop"]
    veto = set(extra["detail"]["blocked"])
    if veto == {"history"} and groups.get("enactment"):
        veto.clear()
    if veto:
        stop = "counter_review"
    if len(signs) > 1:
        stop = "conflict"
    if not stop:
        stop = "proved" if signs else "unresolved"
    state = "UNKNOWN"
    if stop == "proved" and not proofs:
        raise ValueError("empty conclusion")
    if stop == "proved":
        state = "TRUE" if proofs[0]["truth"] else "FALSE"
    elif stop == "conflict":
        state = "CONFLICT"
    check = dict(state=state, proofs=proofs, review=stop not in ("proved", "unresolved"))
    audit = dict(
        query=q.key,
        routes={name: len(v) for name, v in groups.items()},
        stop=stop,
        nodes=nodes,
        edges=edges,
        search=extra["detail"],
        initial=core["detail"],
    )
    return check, audit


class Integrated:
    """Interactive single-claim API. Cache source indexes, never verdicts."""

    def __init__(self, core, routes):
        if core.day != routes.day:
            raise ValueError("different cutoffs")
        self.core = core
        self.routes = routes

    def decide(self, q):
        primary = self.core.search(q)
        paths, report = self.routes.search(q)
        return resolve(q, primary, dict(paths=paths, detail=report))
