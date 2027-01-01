"""373. Diagnose structural markers without assigning a truth value."""

import re
from collections import Counter
from .logic_tree import split_outer
from .match366_frame import surface

GUARD = re.compile(
    r"경우에한하여|경우에만|경우에도|경우라도|경우에는|경우에|경우는|경우|때에만|때에는|때에도|때에|때|더라도|다면|않는한"
)
JOIN = re.compile(
    r"이면서도|이지만|하지만|하여야하며|해야하며|할수있으며|할수없으며|있으나|없으나|있지만|없지만|필요는없고|수도있고|하여야하고|할수있고|할수없고|그리고"
)
OTHER = re.compile(r"또는|거나|및|뿐만아니라|모두|,")
PERSON = re.compile(r"[甲乙丙丁戊己庚辛壬癸]|[A-Z]지방법원|[A-Z]고등법원")
REF = re.compile(
    r"그를|그에게|이를|그러한|그사유|그경우|그진술|그신청|그효력|위결정|이에대한"
)
QUALIFIER = re.compile(
    r"만을|에만|한하여|예외|다만|에도불구하고|오로지|없는한|않는한|서만"
)


def classify(raw):
    s = surface(raw)
    try:
        counts = {
            k: len(split_outer(s, rx))
            for k, rx in (
                ("conditions", GUARD),
                ("joins", JOIN),
                ("coordination", OTHER),
                ("references", REF),
                ("restriction", QUALIFIER),
                ("participants", PERSON),
            )
        }
    except ValueError:
        return "unbalanced", {}
    # A primary bucket is for counting only. Preserve all overlapping markers.
    if counts["participants"]:
        kind = "scenario"
    elif counts["conditions"] > 1 or counts["restriction"]:
        kind = "nested_or_restricted"
    elif counts["joins"]:
        kind = "compound"
    elif counts["conditions"]:
        kind = "conditional"
    elif counts["coordination"]:
        kind = "coordination"
    elif counts["references"]:
        kind = "reference"
    else:
        kind = "other"
    return kind, counts


def stats(rows):
    cohort = [r for r in rows if r["target"]]
    if len(set(r["claim"] for r in rows)) != len(rows):
        raise ValueError("overlapping claim identifiers")
    return dict(
        claims=len(rows),
        target=len(cohort),
        groups=Counter(r["group"] for r in cohort),
        markers=Counter(k for r in cohort for k, n in r["markers"].items() if n),
        states=Counter(r["state"] for r in cohort),
        operators=Counter(r["operator"] for r in cohort if r["operator"]),
        atoms=sum(r["atoms"] for r in cohort),
        grounded=sum(r["grounded"] for r in cohort),
        controls=Counter(k for r in rows for k in r["controls"]),
    )
