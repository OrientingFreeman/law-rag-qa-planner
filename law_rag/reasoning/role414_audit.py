"""409. Measure new readings against all previous abstentions, after inference."""

from collections import Counter
import re
from .dep384_audit import blockers
from .gen408_audit import record as baseline, summarize as prior
from .match366_frame import surface

MARKS = {
    "passive": r"되었|되어야|된경우|행하여진|제기된|제출된|에의하여",
    "nominal": r"명시|진술|신청|고지|청구|제출|기재|결정|인정|공소제기",
    "classification": r"에해당|위법한|효력이|동일하",
    "necessary": r"위하여는|요구된다|필요[가는]",
    "condition": r"때에|경우|더라도|라면|다면",
}


def record(q, previous, old, final, group, result, hits, screens, controls):
    if old["group"] != group or old["pending"] != (
        previous["state"] not in ("TRUE", "FALSE")
    ):
        raise ValueError("previous group drift")
    row = baseline(
        q,
        previous,
        dict(old, checks=old["screens"]),
        final,
        group,
        result,
        hits,
        screens,
        controls,
    )
    if old["manifest"] != row["manifest"]:
        raise ValueError("different search")
    f = result[1]
    return dict(
        row,
        prior=old["state"],
        broad="nominal_or_passive" in blockers(q.text),
        markers=sorted(k for k, v in MARKS.items() if re.search(v, surface(q.text))),
        reading=f.kind if f else None,
    )


def summarize(rows):
    out = prior(rows)
    target = [r for r in rows if r["target"]]
    unparsed = [r for r in target if r["prior"] == "unsupported"]
    return dict(
        out,
        markers=Counter(m for r in unparsed for m in r["markers"]),
        broad=sum(r["broad"] for r in unparsed),
        recovered=Counter(r["reading"] for r in unparsed if r["reading"]),
        matched=Counter(
            r["reading"] for r in target if r["reading"] and not r["pending"]
        ),
        remaining_prior=Counter(r["prior"] for r in target if r["pending"]),
    )
