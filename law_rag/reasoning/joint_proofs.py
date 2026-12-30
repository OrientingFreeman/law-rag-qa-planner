"""One claim, several independent engines. Never count duplicated retrieval as votes."""

from .exam_independent import truth, update
from .exam_live import digest


def combine(check, *additional):
    """All input checks are for the same label and the same original proposition."""
    if not check.get("claim"):
        raise ValueError("missing proposition")
    paths = {}
    methods = {}
    review = False
    conflict = False
    for c in (check, *additional):
        if c["claim"] != check["claim"] or c["label"] != check["label"]:
            raise ValueError("detached proposition")
        review |= bool(c.get("review"))
        conflict |= c["state"] == "CONFLICT"
        if truth(c) is not None and not c["proofs"]:
            raise ValueError("missing proof")
        for p in c["proofs"]:
            ids = p["ids"]
            if (
                type(p["truth"]) is not bool
                or truth(c) is not None
                and p["truth"] != truth(c)
                or len(ids) != len(p["hashes"])
                or not all(p["hashes"])
                or ids != [t["id"] for t in p["trace"]]
                or not ids
                and not (p["method"] == "explicit_clock" and len(set(p["facts"])) == 2)
            ):
                raise ValueError("invalid proof path")
            # Keep alternative derivations, including their original attestations,
            # but count a common supporting source only once.
            key = digest([p["truth"], ids, p["hashes"], p.get("facts", []), p.get("atoms", [])])
            paths.setdefault(key, p)
            methods.setdefault(key, {})[digest(p)] = p["method"]
    result = update(dict(check, proofs=list(paths.values()), derivations=methods))
    if conflict:
        result["state"] = "CONFLICT"
    result["review"] = review or result["state"] == "CONFLICT"
    if result["review"] and result["state"] != "CONFLICT":
        result["state"] = "UNKNOWN"
    return result


def integrate(a, b, extra=()):
    if not extra:
        return combine(a, b)
    return combine(a, b, dict(claim=a["claim"], label=a["label"], state="UNKNOWN", proofs=extra))
