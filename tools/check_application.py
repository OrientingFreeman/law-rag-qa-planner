"""Negative controls for stage 131 proofs. Run against the two development papers without keys."""

import argparse
from collections import Counter
from dataclasses import replace
from datetime import date, timedelta
from pathlib import Path
from types import SimpleNamespace
from law_rag.reasoning.exam_analogies import permitted, SOURCE_FILE
from law_rag.reasoning.exam_independent import truth
from law_rag.reasoning.exam_decisions import layout_for
from law_rag.reasoning.exam_roles import bound_facts
from law_rag.reasoning.exam_clock import stamps
from law_rag.reasoning.exam_application import common, Application
from law_rag.reasoning.exam_asof import AsOf, versions
from tools.run_application import YEARS, inputs, read


def challenge(folder, year):
    batch, engine, _, screened = inputs(folder, year)
    app = Application(AsOf(engine, versions(folder)))
    stats = Counter()
    registry = read(SOURCE_FILE)
    for k, u in app.holdings.licensed.items():
        earlier = SimpleNamespace(
            day=str(date.fromisoformat(u.day) - timedelta(days=1)), changed=set()
        )
        changed = SimpleNamespace(day=engine.day, changed={u.ref})
        if any(
            permitted(unit, registry[k], e)
            for unit, e in ((replace(u, text=u.text + " 변경"), engine), (u, earlier), (u, changed))
        ):
            raise ValueError("invalid authority permitted")
        stats["authority_checks"] += 3
    for row, s in zip(batch["rows"], screened["records"], strict=True):
        parsed = app.analyse(row, s)
        shared = common(row[0])
        for c, t in zip(parsed["checks"], layout_for(row).claims, strict=True):
            if truth(c) is None:
                continue
            for p in c["proofs"]:
                for i in range(len(p["ids"])):
                    hashes = p["hashes"].copy()
                    hashes[i] = "0" * 64
                    if app.asof.provenance(dict(p, hashes=hashes)) is not None:
                        raise ValueError("accepted a corrupted source")
                    stats["mutated_hash"] += 1
            # Demand abstention by the new paths. Do not assign a legal truth
            # value to the perturbed statement or run the model on it.
            for name, alt in (
                ("absolute", "예외 없이 언제나 " + t),
                ("other", "다른 경우에 한하여 " + t),
            ):
                if app.derive(shared, bound_facts(shared), stamps(shared), alt, True):
                    raise ValueError("unreviewed scope expansion")
                stats[name] += 1
    if len(stats) != 4:
        raise ValueError("empty control group")
    return dict(stats)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    for year in YEARS:
        print(year, challenge(args.folder, year))
