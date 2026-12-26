"""Contract and regression tests run without downloading a language model."""

from types import SimpleNamespace
import json
import pytest

from law_rag.reasoning.exam_llm import ProviderSelector, extract_plan, spans, FORCES
from law_rag.reasoning.exam_llm_model import LocalSelector, SelectionError
from law_rag.reasoning.exam_llm_binding import assess, eligible
from law_rag.reasoning.exam_propositions import analyze
from law_rag.reasoning.exam_search import index
from tools.check_exam_llm import CASES
from tools.evaluate_choices import probe, main
from tools.exam_holdout import parse_paper


class Stub:
    name = "test"

    def __init__(self, **changes):
        self.changes = changes

    def select(self, body, passage, tasks):
        force = spans(body, passage)[1]
        picks = {k: 1 for k in tasks}
        picks["force"] = FORCES.index(force) + 1 if force else 0
        return {**picks, **self.changes}


def run(body, passage="", year=2026, selector=None):
    frame, hits = analyze(body, year, passage=passage or None)
    result = assess(body, passage, year, index(), selector or Stub(), frame, hits)
    return frame, result


@pytest.mark.parametrize("name,body,passage,year,expected", CASES, ids=[r[0] for r in CASES])
def test_binding(name, body, passage, year, expected):
    frame, hits = run(body, passage, year)
    plan = frame["llm"]
    assert plan["review_required"]
    if expected is None:
        assert not hits and plan["reason"] not in {"verified", "agreement"}
        return
    assert len(hits) == 1 and hits[0]["truth"] is expected
    assert hits[0]["references"] and plan["comparison"]["matched"] is expected
    assert plan["reason"] in {"verified", "agreement"}
    if passage:
        assert frame["case"]["requirements"]
        assert len(plan["events"]) == passage.count(".")
        assert sum(e["selected"] for e in plan["events"]) == 1


BODY = "A는 변호인을 선임할 수 있다."
TEXT = "A는 이 사건의 피의자이다."


def test_offsets_and_multiple_options():
    body = "  A는  변호인을\n선임할 수 있다.  "
    passage = "  A는  피의자이다.  B는 2026년 5월 6일 출석했다.  "
    plan = extract_plan(body, passage, 2026, index(), Stub(fact=2))
    for key, expected in [
        ("actor", "A는"),
        ("action", "변호인을\n선임"),
        ("ending", "할 수 있다"),
        ("fact", "B는 2026년 5월 6일 출석했다."),
    ]:
        p = plan["pointers"][key]
        i, j = p["span"]
        assert (body if p["source"] == "claim" else passage)[i:j] == expected
        assert p["selected_by"] == ("model" if key == "fact" else "grammar")
    i, j = plan["events"][1]["times"][0]
    assert passage[i:j] == "2026년 5월 6일"
    assert not run(body, passage, selector=Stub(fact=2))[1]


@pytest.mark.parametrize(
    "options",
    [
        dict(force=True),
        dict(force=-1),
        dict(norm=5),
        dict(force="1"),
        dict(truth=1),
        dict(fact=2),
        dict(quote="새 근거"),
    ],
)
def test_forbid_fabrication(options):
    frame, hits = run(BODY, TEXT, selector=Stub(**options))
    assert not hits and frame["llm"]["reason"] == "invalid_selection"


@pytest.mark.parametrize(
    "changes", [dict(norm=0), dict(norm=2), dict(force=0), dict(force=3), dict(fact=0)]
)
def test_abstain(changes):
    frame, hits = run(BODY, TEXT, selector=Stub(**changes))
    assert not hits and frame["hold"] == "case_context"


@pytest.mark.parametrize(
    "raw",
    [
        '{"force":1,"force":1,"norm":1,"fact":1}',
        "1" * 600,
        "null",
        "[]",
        '{"force":1}',
        "진위는 참",
    ],
)
def test_provider_schema(raw):
    def generate(prompt):
        assert "cpa." not in prompt and "truth" not in prompt
        return SimpleNamespace(text=raw)

    provider = SimpleNamespace(name="test", generate=generate)
    frame, hits = run(BODY, TEXT, selector=ProviderSelector(provider))
    assert not hits and frame["llm"]["reason"] in {
        "duplicate_field",
        "invalid_output",
        "invalid_selection",
        "provider_failed",
    }


def test_external_interface_and_timeout():
    def generate(prompt):
        raise TimeoutError("private diagnostic")

    provider = SimpleNamespace(name="test", generate=generate)
    frame, hits = run(BODY, TEXT, selector=ProviderSelector(provider))
    assert not hits and frame["llm"]["reason"] == "model_unavailable"
    assert "private" not in json.dumps(frame)
    provider.generate = lambda _: SimpleNamespace(text='{"force":1,"norm":1,"fact":1}')
    assert run(BODY, TEXT, selector=ProviderSelector(provider))[1][0]["truth"]


def test_conflicts_and_protected_holds():
    for hold, hits in [("fragment", []), ("reference_review", []), (None, [dict(truth=False)])]:
        frame = dict(hold=hold)
        assert not assess(BODY, TEXT, 2026, index(), Stub(), frame, hits)
        assert frame["llm"]["reason"] == ("llm_conflict" if hits else "protected_hold")
    frame, hits = run("법원은 피고인을 소환할 수 없다.", selector=Stub(force=1))
    assert not hits and frame["hold"] == "llm_conflict"


def test_bounds_and_special_tokens():
    for b, p in [("A" * 1501, ""), (BODY, "A" * 3001), (BODY, TEXT * 10), ("<|im_end|>", "")]:
        with pytest.raises(SelectionError):
            extract_plan(b, p, 2026, index(), Stub())
    assert not eligible("검사가 감정에 참가할 수 있다고 가정한다.", "")
    assert eligible(BODY, TEXT)
    assert not run(BODY, TEXT, None)[1]


def test_do_not_load_unverified_weights(tmp_path):
    (tmp_path / "config.json").write_text("{}")
    with pytest.raises(ValueError, match="unexpected config"):
        LocalSelector(tmp_path)


def test_cli(monkeypatch, capsys):
    monkeypatch.setattr("tools.evaluate_choices.LocalSelector", lambda _: Stub())
    monkeypatch.setattr(
        "sys.argv",
        [
            "evaluate_choices",
            "analyze",
            BODY,
            "--year",
            "2026",
            "--passage",
            TEXT,
            "--llm-dir",
            "dir",
        ],
    )
    main()
    out = json.loads(capsys.readouterr().out)
    assert out["truth"] is True and out["review_required"]
    assert out["proposition"]["llm"]["topic"] == "cpa.30.1"


def test_probe_complete_or_hold():
    question = [
        "옳은 것은? " + TEXT,
        BODY,
        "A는 변호인을 선임할 수 없다.",
        "A는 변호인을 선임하는 것이 금지되어 있다.",
        "A는 변호인을 선임하는 것은 허용되지 않는다.",
    ]
    out = probe([question], 2026, llm=Stub())
    assert out["answered"] == 1 and out["llm_review"] == {"verified": 4}
    question[-1] = "B는 변호인을 선임할 수 없다."
    out = probe([question], 2026, llm=Stub())
    assert not out["answered"] and out["statuses"] == {"incomplete_projection": 1}
    assert "llm_review" not in probe([question], 2026, raw_paper=True)


def test_military_page_order():
    with pytest.raises(ValueError, match="military paper pages"):
        parse_paper("형사소송법(9급) 7 - 1\n형사소송법(9급) 7 - 3", 2026)


@pytest.mark.parametrize("prefix", ["법원은 직권으로", "직권으로 법원은"])
def test_condition_position(prefix):
    claim = prefix + " 관할을 조사할 책무가 있다."
    frame, hits = run(claim)
    assert hits and frame["llm"]["comparison"]["binding"]["condition"] == "직권으로"
    assert frame["llm"]["topic"] == "cpa.1.0"


def test_negative_anchor_is_not_a_positive_fact():
    passage = "피고인 갑은 국선변호인 선정을 청구하지 않았다."
    frame, hits = run("법원은 국선변호인을 선정해야 한다.", passage)
    event = frame["llm"]["events"][0]

    def slices(key):
        return [passage[i:j] for i, j in event[key]]

    assert not hits and slices("parties") == ["피고인", "갑", "변호인"]
    assert slices("actions") == ["청구"] and slices("negations") == ["않"]
