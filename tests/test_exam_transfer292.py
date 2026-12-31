from dataclasses import replace
import pytest

from law_rag.reasoning.integrated274_core import Query
from law_rag.reasoning.integrated274_proof import validate
from law_rag.reasoning.exam_live import digest
from law_rag.reasoning.meaning_norm import proof
from law_rag.reasoning.transfer292_audit import Ablation, family
from law_rag.reasoning.transfer292_engine import Transfer
from law_rag.reasoning.transfer292_purpose import consensus
from law_rag.reasoning.transfer292_stage import note
from tools.probes_transfer292 import examples
from tools.run_transfer292 import NAMES


class Book:
    day = "2019-08-17"
    missing = None

    def law(self, key, pattern, *, since=None):
        if key != self.missing:
            return dict(
                id="cpa." + key, hash=digest([key, pattern, since]), day=self.day
            )


@pytest.fixture
def reader(monkeypatch):
    def source(book, spec):
        if spec.holding != book.missing:
            return dict(
                id=spec.key,
                day=book.day,
                hash=digest(spec.holding),
                predicate=spec.holding,
            )

    for module in ("intent", "purpose", "rights"):
        monkeypatch.setattr(f"law_rag.reasoning.transfer292_{module}.source", source)
    return Transfer(Book())


@pytest.mark.parametrize("group,text,context,expected", list(examples()))
def test_probes(reader, group, text, context, expected):
    q = Query(text, reader.book.day, context)
    paths, _ = reader.review(q)
    assert len(paths) == int(expected is not None)
    if paths:
        p = paths[0]
        assert p["truth"] is expected and p["request"] == q.key
        validate(q, p)
        with pytest.raises(ValueError):
            validate(replace(q, text=text + " 다만 예외가 있다."), p)


def test_operator_masks_are_pre_merge_and_nonmutating(reader):
    q = Query("원문", reader.book.day)
    t = [reader.book.law("223.0", "pattern")]
    same = proof(q.text, "same_text", True, t)
    special = proof(q.text, "semantic_example", True, t)
    packet = {"paths": {"primary": [same, special]}, "stop": "review"}
    masked = Ablation(reader.book, ["specialized"]).mask(q, packet)
    assert masked == {"paths": {"primary": [same]}, "stop": "review"}
    assert len(packet["paths"]["primary"]) == 2
    assert family(dict(same, ids=["p312"])) == "precedent"
    with pytest.raises(ValueError):
        family(dict(same, method="unknown"))
    with pytest.raises(ValueError):
        Ablation(reader.book, ["unknown"])
    assert len(set(NAMES)) == len(NAMES) == 17


def test_no_inference_from_partial_jurisdiction(reader):
    q = Query("간이공판절차는 제1심 단독판사에 대하여만 인정된다.", reader.book.day)
    p = reader.review(q)[0][0]
    assert not p["truth"] and note() in p["trace"]
    assert len(p["derivation"]["trace"]) == 4
    assert not Transfer(reader.book, allow_note=False).review(q)[0]
    for missing in ["370.0", "399.0", "286-2.0"]:
        reader.book.missing = missing
        assert not reader.review(q)[0]
    reader.book.day = "2013-01-01"
    reader.book.missing = None
    assert not reader.review(replace(q, day=reader.book.day))[0]


def test_no_shared_conclusion_from_different_leaves(reader):
    q = Query("주장", reader.book.day)
    unit = [reader.book.law("313.1", "test")]
    a = {"creator": (False, unit), "reliability": (True, unit)}
    b = {"creator": (True, unit), "reliability": (False, unit)}
    for alternative in [
        b,
        {"creator": (False, unit)},
        {"creator": (False, unit), "reliability": (True, [])},
    ]:
        assert not consensus(q, {"act": a, "truth": alternative}, ("A", "B"))[0]


def test_capacity_does_not_borrow_withdrawal(reader):
    q = Query(
        "반의사불벌죄에서 의사능력이 있는 미성년 피해자는 단독으로 처벌희망 의사표시를 할 수 없고 법정대리인의 동의가 있어야 한다.",
        reader.book.day,
    )
    p = reader.review(q)[0][0]
    assert not p["truth"] and p["basis"] == "complaint_as_witness"
    assert set(p["derivation"]["trace"]) == {"can_act_alone", "guardian_consent"}
    assert not any(t.get("predicate") == "independent_withdrawal" for t in p["trace"])
    for key in [
        "request_in_complaint",
        "factual_capacity",
        "personal_capacity",
        "223.0",
        "237.1",
    ]:
        reader.book.missing = key
        assert not reader.review(q)[0]
    reader.book.missing = None
    for changed in (
        replace(q, text=q.text + " 단, 예외가 있다."),
        replace(q, hold="relative"),
        replace(q, topic="other"),
    ):
        assert not reader.review(changed)[0]
    with pytest.raises(ValueError):
        reader.review(replace(q, day="2018-01-01"))


def test_waiver_alone_does_not_elect(reader):
    t = next(t for g, t, c, v in examples() if g == "cure" and v)
    q = Query(t.replace("국민참여재판을 원하지 않는다고 하면서 ", ""), reader.book.day)
    paths, info = reader.review(q)
    assert not paths and info["missing"] == {"election": ["opt_out"]}
    reader.book.missing = "prior_notice"
    assert not reader.review(replace(q, text=t))[0]


def test_unregistered_output_fails_before_keys(tmp_path, monkeypatch):
    from tools import score_transfer292 as s

    monkeypatch.setattr(s, "LOCK", tmp_path / "malformed")
    s.LOCK.write_text("{}")
    (tmp_path / "lock292").write_text('{"version": 292}')
    with pytest.raises(ValueError, match="unregistered"):
        s.validate(tmp_path)


def test_prior_proof_cannot_override_ambiguous_use(reader):
    from law_rag.reasoning.integrated274_routes import plan

    t, c = next(
        (t, c)
        for g, t, c, v in examples()
        if g == "use" and v is None and "丙" not in t
    )
    q = Query(t, reader.book.day, c)
    tentative = proof(q.text, "same_text", True, [reader.book.law("313.1", "test")])
    tentative["query"] = digest([q.text, q.context])
    core = dict(paths={"application": [tentative]}, stop="", detail={})
    extra = dict(paths={}, detail=dict(routes=plan(q), blocked=[]))
    check, log = reader.decide(q, core, extra)
    assert log["diagnosis"] == "ambiguous_use"
    assert check["state"] == "UNKNOWN" and check["review"]


def test_eligible_proof_does_not_suppress_conflict(reader):
    from law_rag.reasoning.integrated274_routes import plan

    q = Query("간이공판절차는 항소심에서 인정된다.", reader.book.day)
    other = proof(q.text, "same_text", True, [reader.book.law("370.0", "test")])
    core = dict(paths={"primary": [other], "application": []}, stop="", detail={})
    extra = dict(
        paths={k: [] for k in plan(q) if k not in core["paths"]},
        detail=dict(routes=plan(q), blocked=[]),
    )
    check, log = reader.decide(q, core, extra)
    assert log["stop"] == "conflict" and check["state"] == "CONFLICT"
