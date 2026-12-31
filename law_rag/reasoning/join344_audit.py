"""340. Compare source sets after inference. Never route a baseline ID to a producer."""

from .link334_audit import sources
from .exam_live import digest


def gaps(row, check, primary, wide, linked, catalog):
    if row["claim"] != check["claim"] or row["rank"] != digest(primary):
        raise ValueError("changed claim or search order")
    if not row["audit"] or row["audit"]["state"] != "partial":
        return None
    targets = set(sources(check))
    missing = targets - set(primary)
    if not missing or targets == missing:
        raise ValueError("not a partial match")
    kinds = {"court" if k.startswith("p") else "law" for k in missing}
    result = dict(
        kind="_".join(sorted(kinds)),
        missing=len(missing),
        outside=len(targets - set(catalog)),
        reference=digest(sorted(targets)),
    )
    if len(wide) != len(linked) or len(wide) > 24:
        raise ValueError("unequal candidate budgets")
    for name, keys in (("wide", wide), ("linked", linked)):
        if (
            tuple(keys[:12]) != tuple(primary)
            or len(set(keys)) != len(keys)
            or not set(keys) <= catalog
        ):
            raise ValueError("unstable candidates")
        result[name] = len(missing.intersection(keys))
    return result
