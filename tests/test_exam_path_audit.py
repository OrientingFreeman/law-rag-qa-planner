import json
from pathlib import Path
import re
from types import SimpleNamespace

import pytest

from tools import audit_exam_paths as audit
from tools.audit_exam_search import fuse

ROOT = Path(__file__).resolve().parents[1]


def read(name):
    return json.loads((ROOT / "evaluation/datasets" / name).read_bytes())


def test_no_stages_skipped_or_double_counted():
    index = (ROOT / "docs/EXAM_STAGE_INDEX.md").read_text()
    stages = []
    for a, b in re.findall(r"^\|\[(\d+)(?:–(\d+))?\]", index, re.M):
        stages.extend(range(int(a), int(b or a) + 1))
    assert stages == list(range(1, 631))
    for file in re.findall(r"\((EXAM_\w+\.md)\)", index):
        assert (ROOT / "docs" / file).is_file()


def test_independent_changes():
    a, b, u = ({"state": s} for s in ["TRUE", "FALSE", "UNKNOWN"])
    assert audit.delta(
        dict(enumerate([a, b, u, u, b])), dict(enumerate([b, u, a, u, b]))
    ) == {"flipped": 1, "lost": 1, "gained": 1, "unresolved": 1, "kept": 1}
    with pytest.raises(ValueError, match="population"):
        audit.delta({1: u}, {2: u})


def test_reject_partial_and_duplicate():
    c = dict(state="UNKNOWN", claim="a", query="b", review=False, proofs=[])
    row = dict(answer=1, checks=[c])
    with pytest.raises(ValueError, match="partial"):
        audit.flatten({2019: ([row], {})})
    row.update(answer=None, checks=[c, c])
    with pytest.raises(ValueError, match="duplicate"):
        audit.flatten({2019: ([row], {})})


def test_exhaustive_remains_dated(monkeypatch):
    day = audit.base.DAYS[2019]
    old = lambda q: []
    reader = SimpleNamespace(
        rank=old,
        active=lambda r, d: r.day <= d,
        rules={
            "x": [SimpleNamespace(day=day, key="x")],
            "y": [SimpleNamespace(day="2099", key="y")],
        },
    )
    monkeypatch.setattr(audit, "infer", lambda g, r: r.rank(SimpleNamespace(day=day)))
    results, counts = audit.exhaustive(reader, [(2019, None, [])])
    assert results[2019] == ["x"] and counts[2019] == dict(documents=1, rules=1)
    assert reader.rank is old


def test_proof_accounting():
    a = read("exam_audit_paths.json")
    baseline = read("exam_auto630.json")
    assert a["baseline"] == baseline["seal"]
    assert sum(a["rules"]["expires"].values()) == a["rules"]["total"]
    assert len(a["observed"]) == 67 and len(a["unobserved"]) == 425
    assert not a["observed"].keys() & set(a["unobserved"])
    assert a["observed"]["exam_commentary"] == ["requested"]
    for k in ("exam_live", "doctrine_topics", "ground262_notes", "exam_llm_model"):
        assert k in a["unobserved"]
    assert sum(a["methods"].values()) == 39
    assert sum(a["court_stops_on_unresolved"].values()) == 204
    for name, annual in a["scores"].items():
        assert set(annual) == {"2014", "2019", "2020"}
        assert sum(a["changes_to_combined"][name].values()) == 243
        for y, (confirmed, agree, submitted, correct) in annual.items():
            assert 0 <= agree <= confirmed
            assert 0 <= correct <= submitted <= 20
            if name in baseline["paths"]:
                s = baseline["paths"][name][y]
                assert [confirmed, agree, submitted, correct] == [
                    s["confirmed"],
                    s["agreement"]["correct"],
                    s["answered"],
                    s["correct"],
                ]
    assert a["removing_cutoff"] == {"kept": 1, "unresolved": 242}


def test_rank_fusion():
    assert fuse(["a", "b"], ["b", "c"])[0] == "b"
    assert fuse(["a"], ["b"]) == fuse(["b"], ["a"]) == ["a", "b"]
    assert len(fuse(list(range(20)), list(range(10, 30)))) == 20


def test_paired_search():
    report = read("exam_audit_search.json")
    baseline = read("exam_auto630.json")
    assert report["arms"]["reference"]["scores"] == baseline["paths"]["direct"]
    for arm in report["arms"].values():
        assert arm["retrieval"]["references"] == 26
        assert sum(arm["changes"].values()) == 243
        assert sum(s["questions"] for s in arm["scores"].values()) == 60
        assert set(arm["scores"]) == {"2014", "2019", "2020"}
