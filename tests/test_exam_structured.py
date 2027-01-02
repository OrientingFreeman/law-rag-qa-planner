"""Offline boundaries for the 17-claim experiment."""

from dataclasses import replace
import pytest

from tools.structured_exam_probe import Frame, annotations, bind, digest, jobs
from tools.score_structured_exam import judge, controls, diagnose


def test_private_annotations_only(tmp_path):
    (tmp_path / "exam_structured_rules.json").write_text("{}")
    with pytest.raises(ValueError, match="changed annotations"):
        annotations(tmp_path, "rules")
    (tmp_path / ".git").mkdir()
    with pytest.raises(ValueError, match="outside git"):
        annotations(tmp_path, "rules")


def test_validate_coordinates_and_digest():
    text = "신청 후 허가"
    row = dict(digest=digest(text), guards=[["+신청", 0, 2]], effects=[["+가능", 5, 7]])
    assert bind(text, row, ()).effects == ("+허가",)
    assert bind(text, row).effects == ("+가능",)
    for change in (
        dict(digest=""),
        dict(guards=[]),
        dict(guards=[["+A", 0, 1], ["-A", 1, 2]]),
        dict(effects=[["+효과", 3, 90]]),
        dict(gold=True),
    ):
        with pytest.raises(ValueError):
            bind(text, {**row, **change})


def test_partial_facts_do_not_refute():
    law = Frame(("+법원신청", "-철회"), ("+허가", "-재신청"))
    assert judge(law, [law]) is True
    claim = replace(law, effects=("-허가", "-재신청"))
    assert judge(claim, [law]) is False
    assert judge(claim, [replace(law, effects=("+허가",))]) is None
    for change in (("+법원신청",), ("+법원신청", "+철회"), ("+검사신청", "-철회")):
        assert judge(replace(claim, guards=change), [law]) is None
    assert judge(claim, [claim, law]) is None
    assert judge(replace(claim, effects=("+무관",)), [law]) is None
    assert diagnose(claim, law) == "same"
    assert set(controls(claim, law, [])) >= {
        "drop_effect",
        "delete",
        "conflict",
        "reverse_effect",
    }


def test_known_extra_facts_and_two_sources():
    a = Frame(("+시작",), ("-취소",))
    b = Frame(("-철회",), ("+신청",))
    c = Frame(a.guards + b.guards, a.effects + b.effects)
    assert judge(c, [b, a]) is True
    assert judge(c, [a, b], strict=True) is None
    assert judge(c, [a]) is None
    assert judge(a, [a], strict=True) is True
    assert diagnose(replace(c, effects=a.effects), a) == "extra_facts"


def test_blind_prompt():
    law = Frame(("-출석",), ("-유효",))
    c = replace(law, effects=("+유효",))
    pair = jobs({"secret": (c, law)})["secret"]
    assert "secret" not in pair["direct"]
    assert pair["swapped"].replace("A 거짓 B 참", "A 참 B 거짓") == pair["direct"]
    assert law.render() != c.render()


def test_frozen_structured_results():
    import json
    from tools.direct_exam_probe import DATA
    from tools.structured_exam_probe import PINS

    r = json.loads((DATA / "exam_structured_results.json").read_bytes())
    assert r["annotations"] == PINS
    assert r["n"] == 17 and r["true"] == 10
    for score in r["scores"].values():
        assert score["correct"] + score["incorrect"] + score["abstained"] == 17
        assert score["correct"] == score["true_correct"] + score["false_correct"]
    assert r["scores"]["structured"] == r["scores"]["pool"]
    assert r["scores"]["structured"]["correct"] == 11
    assert r["scores"]["structured"]["incorrect"] == 0
    assert r["controls"]["negate"] == r["controls"]["delete"] == 37
    assert r["controls"]["conflict"] == r["controls"]["drop_effect"] == 16
    assert r["qwen_flips"] == 14


def test_posthoc_is_separate():
    import json
    from tools.direct_exam_probe import DATA

    r = json.loads((DATA / "exam_structured_results.json").read_bytes())
    extra = json.loads((DATA / "exam_structured_posthoc.json").read_bytes())
    assert extra["seal"] != r["seal"]
    assert extra["logic"] == r["scores"]["structured"]
    assert extra["klue"] == r["scores"]["klue"]
    assert extra["hypothetical"]["incorrect"] == extra["klue_on_holds"]["incorrect"]
    assert sum(extra["controls"]["missing"].values()) == 37
    assert sum(extra["controls"]["opposite"].values()) == 37
    assert sum(extra["controls"]["other_law"].values()) == 17
