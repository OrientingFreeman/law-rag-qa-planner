"""Paired, answer-free experiment. Only the separate scorer may open an answer key."""

from pathlib import Path
import argparse
from law_rag.reasoning.exam_live import WEIGHTS, LocalModel, digest
from law_rag.reasoning.exam_router import best
from tools.live_exam import run
from tools.live_results import validate as direct_scores
from tools.run_reasoning import CONTROL, Checkpoints, DATA, build, read, replay, save, validate

ARMS = ("direct", "rag", "rules", "integrated", "stage115")
CALIBRATION = DATA / "exam_reasoning_calibration.json"


def paper(folder, year):
    batch = read(folder / "batches" / str(year))
    day = validate(batch)
    if batch["year"] != year:
        raise ValueError("wrong paper")
    return batch, day


def corpus(folder, day):
    return build(
        *(folder / k for k in ("bank", "cases", "supplement", "extra", "new", "laws")), day
    )


def backend(folder):
    return Checkpoints(LocalModel(folder / WEIGHTS, CONTROL["threads"]), folder / "ck", CONTROL)


def controls(batch, engine, audit, direct, raw):
    year = batch["year"]
    registered = read(DATA / f"exam_reasoning_lock_{year}.json")
    calibration = read(CALIBRATION)
    if (
        engine.day != validate(batch)
        or digest(audit) != registered["audit"]
        or digest(calibration) != registered["calibration"]
        or direct["threads"] != CONTROL["threads"]
    ):
        raise ValueError("unregistered control")
    plain = direct_scores(batch, direct)
    prior = replay(batch, engine, audit, raw, calibration)
    return [
        dict(direct=best(a), rag=b["baseline_model"], stage115=b["choice"])
        for a, b in zip(plain, prior["records"], strict=True)
    ]


def freeze(report):
    records = report["records"]
    if not records:
        raise ValueError("empty run")
    return {k: v for k, v in report.items() if k != "records"} | dict(
        result=digest(report),
        questions=len(records),
        predictions={name: digest([r["arms"][name] for r in records]) for name in ARMS},
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("direct",))
    p.add_argument("folder", type=Path)
    p.add_argument("year", choices=(2019, 2020), type=int)
    a = p.parse_args()
    d = a.folder
    batch, day = paper(d, a.year)
    short = str(a.year % 100)
    if a.mode == "direct":
        save(d / ("direct" + short), run(batch, backend(d), CONTROL["threads"]))
        return


if __name__ == "__main__":
    main()
