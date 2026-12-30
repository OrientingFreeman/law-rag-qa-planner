import pytest
from law_rag.reasoning.inference_audit import inspect, summarize
from law_rag.reasoning.exam_live import digest


def test_195_diagnosis_is_exhaustive_without_answers():
    s = "신청이 있는 경우에는 법원은 기록을 송부해야 한다."
    a = dict(claim_id="x", text_hash=digest(s), blocked=False, proposal=None, candidates=[])
    c = dict(claim="x", state="UNKNOWN", proofs=[])
    d = dict(claim=s, context="")
    r = inspect("x", d, c, a, None)
    assert r["reason"] == "retrieval" and "truth" not in r and s not in str(r)
    a["candidates"] = [dict(id="k", eligible=True, differences=["condition", "effect"])]
    assert inspect("x", d, c, a, None)["reason"] == "scope"
    assert inspect("x", d, c, dict(a, blocked=True), None)["held"]
    with pytest.raises(ValueError):
        inspect("x", dict(d, claim=s + "!"), c, a, None)
    with pytest.raises(ValueError):
        summarize([r, r], 2)
    assert summarize([r], 1)["total"] == 1


from law_rag.reasoning.inference_concepts import Concepts
from law_rag.reasoning.rebuttal_search import Passage


def statute(text, key="cpa.1.0", day="2014-01-01"):
    return Passage(key, text, "edition", key.split(".")[1], day, "statute", "binding")


def test_196_dated_links_are_not_proof():
    units = [statute("증거의 증명력은 법관의 자유판단에 의한다.", "cpa.308.0")]
    assert not Concepts(units, "2012-01-01").search("증거능력")
    (link,) = Concepts(units, "2020-01-01").search("증거능력")
    assert link["relation"] == "distinct" and link["binding"] and "truth" not in link
    assert not Concepts([statute("다른 조문", "cpa.308.0")], "2020-01-01").search("증거능력")


from law_rag.reasoning.inference_language import literal, prerequisite


def test_197_voice_polarity_and_scope():
    active = literal("검사는 서류를 제출할 수 없다.")
    assert active == literal("서류는 검사에 의해 제출될 수 없다.")
    assert active.opposite() == literal("검사가 서류를 제출할 수 없는 것은 아니다.")
    assert active.compare(literal("검사가 서류를 제출할 필요가 없다.")) is None
    assert active != literal("법원은 서류를 제출할 수 없다.")
    assert literal("법원이 기록을 송부하지 않으면 안 된다.") == literal(
        "기록은 법원에 의하여 송부되어야 한다."
    )
    assert not literal("신청이 있는 경우에만 법원은 기록을 송부해야 한다.")
    assert prerequisite("법원이기록을송부한") == literal("기록은 법원에 의하여 송부되었다.")


from dataclasses import replace
from itertools import product
from law_rag.reasoning.inference_rules import compile_rule, parse


def test_198_conditions_are_directional_and_qualified():
    r = "신청이 있고 동의가 있는 경우에는 법원은 기록을 송부할 수 있다."
    u = statute(r)
    a = compile_rule(u, "2019-01-01")
    assert len(a.branches[0].premises) == 2
    assert a.verify(u, "2019-01-01") == u.trace()
    assert parse(r.replace("경우에는", "경우에만"))[0].direction == "necessary"
    assert not compile_rule(u, "2010-01-01")
    with pytest.raises(ValueError):
        a.verify(replace(u, text=r + " 다만, 예외가 있다."), "2019-01-01")
    assert not parse(r + " 다만 특별한 사정이 있으면 그러하지 아니하다.")
    assert not parse(r.replace("동의가 있는", "신청이 없는"))


from law_rag.reasoning.inference_facts import Facts


def test_199_entities_and_event_boundaries():
    f = Facts("甲은 검사이다. 그 사람은 서류를 제출하였다. 甲은 그 서류를 송부했다.")
    assert f.resolve("甲은 기록을 송부할 수 있다.") == "검사는 기록을 송부할 수 있다."
    assert literal("검사가 서류를 송부하였다.") in f.facts
    assert not Facts("甲은 검사이다. 乙은 피고인이다. 그 사람은 서류를 제출했다.").facts
    assert Facts("甲은 검사이다. 乙은 검사이다.").ambiguous
    timed = Facts("甲은 2019년 2월 1일 공판단계에서 乙에게 기록을 교부했다.")
    (event,) = timed.observations
    assert (event.day, event.phase, event.recipient) == (
        "2019-02-01",
        "공판",
        "乙",
    ) and not timed.facts
    assert Facts("甲은 2019년 2월 30일 기록을 제출했다.").ambiguous


from law_rag.reasoning.inference_proof import Inference


def test_200_scope_subsumption_and_missing_negatives():
    x = "검사가 서류를 제출한 경우에는 법원은 기록을 송부해야 한다."
    q = "법원은 기록을 송부할 의무가 없다."
    e = Inference([statute(x)], "2019-01-01")
    assert not e.direct(q)
    assert not e.direct(q, "피고인이 서류를 제출하였다.")
    (p,) = e.direct(q, "甲은 검사이다. 甲은 서류를 제출하였다.")
    assert not p["truth"] and p["premises"] and p["ids"] == ["cpa.1.0"]
    assert not e.direct(q, "검사가 서류를 제출하였다. 검사가 서류를 제출하지 않았다.")
    assert e.direct(x)[0]["truth"]
    assert not e.direct(x.replace("경우에는", "경우에만"))


def test_201_derivation_requires_all_links_and_no_cycles():
    rules = [
        statute("신청이 있는 경우에는 허가가 있다."),
        statute("허가가 있는 경우에는 법원은 서류를 송부해야 한다.", "cpa.2.0"),
    ]
    e = Inference(rules, "2019-01-01")
    q = "법원은 서류를 송부해야 한다."
    assert not e.chain(q)
    (p,) = e.chain(q, "신청이 있다.")
    assert p["truth"] and len(p["ids"]) == p["depth"] == 2
    assert e.chain("신청이 있는 경우에는 " + q)
    assert not e.chain(q, "신청이 있다. 신청이 없다.")
    assert not e.chain(q, "신청이 있다.", limit=1)
    assert not Inference(
        rules + [statute("허가가 있는 경우에는 신청이 있다.", "cpa.3.0")], "2019-01-01"
    ).chain(q)
    assert not Inference(
        rules + [statute("신청이 있는 경우에는 허가가 없다.", "cpa.3.0")], "2019-01-01"
    ).chain(q, "신청이 있다.")


def test_202_exception_can_be_overridden_only_by_an_explicit_exception():
    q = "법원은 기록을 송부할 수 있다."
    s = (
        q
        + " 다만, 이의가 있는 경우에는 법원은 기록을 송부할 수 없다. 다만, 승인이 있는 경우에는 "
        + q
    )
    e = Inference([statute(s)], "2019-01-01")
    assert not e.direct(q) and not e.qualified(q)
    assert e.qualified(q, "이의가 없다.")[0]["truth"] is True
    assert not e.qualified(q, "이의가 있다.")
    assert e.qualified(q, "이의가 있다. 승인이 있다.")[0]["truth"] is True
    assert e.qualified(q, "이의가 있다. 승인이 없다.")[0]["truth"] is False
    assert e.qualified(s)[0]["truth"] is True


def test_202_no_converse_or_closed_world_assumption():
    q = "법원은 기록을 송부할 수 있다."
    e = Inference([statute("신청이 있는 경우에만 " + q)], "2019-01-01")
    assert not e.qualified(q, "신청이 있다.") and not e.qualified(q)
    assert not e.qualified(q, "신청이 있다. 신청이 없다.")
    assert not e.qualified(q, "신청이 없다.")[0]["truth"]


from law_rag.reasoning.inference_advice import advice, prompt, plan


def test_203_one_span_no_model_vote_or_injected_query():
    s = "신청이 있는 경우에는 법원은 기록을 송부할 수 있다."
    packet = dict(prompt=digest(prompt(s)), tokens=32, logits=[1, 3, 2, 0])
    assert advice(s, packet).extract(s) == "신청이 있는 경우에는"
    assert not advice(s, dict(packet, logits=[3, 3, 0, 0]))
    assert not advice(s, dict(packet, logits=[0, 0, 0, 4]))
    assert "truth" not in plan(s, "", packet, Concepts([], "2020-01-01"))
    for change in (dict(truth=False), dict(logits=[1, 2, float("nan"), 0]), dict(prompt="other")):
        with pytest.raises(ValueError):
            advice(s, packet | change)
    with pytest.raises(ValueError):
        prompt(s + "<|im_end|>")


from types import SimpleNamespace
from law_rag.reasoning.inference_appeal import (
    continuous,
    Remedies,
    seizure_scope,
    COUNSEL,
    OMISSION,
)
from law_rag.reasoning.doctrine_lineage import Timeline
from law_rag.reasoning.inference_engine import Reasoner


def test_204_same_date_snapshots_and_partial_amendment():
    def v(text):
        return dict(day="2006-03-02", rows={"cpa.1.0": {"text": text}}, id="e")

    a = statute("법원은 기록을 송부해야 한다.")
    assert continuous([v(a.text)], a, "2007-01-01")
    assert not continuous([v(a.text), v("다른 본문")], a, "2007-01-01")
    assert not continuous([v(a.text)], a, "2005-01-01")
    original = "압수물의 환부에 관한 처분에 대하여 그 처분의 취소"
    extended = f"압수물의 환부에 관한 처분{COUNSEL}에 대하여 그 처분{COUNSEL}의 취소"
    assert seizure_scope(original) == seizure_scope(extended)
    assert seizure_scope(original) != seizure_scope(extended.replace("환부", "몰수"))
    assert not OMISSION.fullmatch("검사가불기소처분을한것에대하여고소인은준항고로불복할수없다")


def test_204_court_classification_does_not_conflate_remedies():
    first = "법원의 관할 또는 판결 전의 소송절차에 관한 결정에 대하여는 특히 즉시항고를 할 수 있는 경우 외에는 항고를 하지 못한다."
    second = "전항의 규정은 구금, 보석, 압수나 압수물의 환부에 관한 결정 또는 감정하기 위한 피고인의 유치에 관한 결정에 적용하지 아니한다."
    laws = {f"cpa.403.{i}": statute(s, f"cpa.403.{i}") for i, s in enumerate((first, second), 1)}
    v = dict(day="2014-01-01", rows={k: dict(text=u.text) for k, u in laws.items()}, id="edition")
    a = "기록송부결정은 판결 전의 소송절차이므로 그 결정에 대하여 즉시항고를 할 수 있는 근거가 없는 이상 "
    h = a + "그 결정에 대하여는 재항고도 할 수 없다."
    d = dict(
        day="2015-01-01",
        ref="2014모1",
        kind="결정",
        summary=h,
        body="【이유】" + h,
        articles="형사소송법 제403조",
        refs="",
    )
    t = Timeline({"a": d}, "2019-01-01", [], {})
    r = Remedies(t, laws, [v])
    assert not r.prove(h)
    assert not r.prove(a.replace("기록송부", "압수") + "항고도 할 수 없다.")
    (path,) = r.prove(a + "항고도 할 수 없다.")
    assert path["truth"] and len(path["trace"]) == 3
    assert not r.prove(a + "항고도 할 수 있다.")[0]["truth"]
    assert not Remedies(t, laws, []).prove(a + "항고도 할 수 없다.")


def test_204_model_does_not_determine_truth_or_mask_conflicting_sources():
    q = "신청이 있는 경우에는 법원은 기록을 송부할 수 있다."
    a = statute(q)
    b = statute(q.replace("있다.", "없다."), "cpa.2.0")
    g = SimpleNamespace(day="2020-01-01", units={a.key: a, b.key: b}, authorized=lambda k: True)
    e = Reasoner(g, Timeline({}, g.day, [], {}), [])
    c = dict(state="UNKNOWN", proofs=[], review=False)
    for response in (None, dict(prompt=digest(prompt(q)), tokens=23, logits=[0, 1, 0, 0])):
        checks, log = e.apply(c, q, "", [a.key], response)
        assert checks[204]["state"] == "CONFLICT" and checks[204]["review"]


def test_204_lock_validation_precedes_scoring(monkeypatch, tmp_path):
    from tools import score_inference204 as grade

    (tmp_path / "lock204").write_text("{}")
    pinned = tmp_path / "published"
    pinned.write_text('{"version":204}')
    monkeypatch.setattr(grade, "LOCK", pinned)
    monkeypatch.setattr(grade, "batch", lambda *_: pytest.fail("opened keys"))
    with pytest.raises(ValueError, match="unregistered"):
        grade.score(tmp_path, tmp_path)


def test_204_if_and_only_if_are_not_interchangeable():
    effect = "법원은 기록을 송부할 수 있다."
    a = parse("신청이 있으면 " + effect)
    b = parse("신청이 있어야만 " + effect)
    assert a and b and a != b
    assert a == parse("신청이 있는 경우에는 " + effect)
    assert b == parse("신청이 있는 경우에만 " + effect)
    assert not parse("신청이 있으면 이의가 있는 경우에는 " + effect)


def test_204_multi_atom_cannot_hide_one_missing_fact():
    q = "법원은 기록을 송부할 수 없다. 그리고 검사는 서류를 제출해야 한다."
    a = statute("법원은 기록을 송부할 수 있다.")
    b = statute("검사는 서류를 제출해야 한다.", "cpa.2.0")
    g = SimpleNamespace(day="2020-01-01", units={a.key: a}, authorized=lambda k: True)
    t = Timeline({}, g.day, [], {})
    assert not any(Reasoner(g, t, []).evaluate(q, "", [])[0].values())
    g.units[b.key] = b
    result = Reasoner(g, t, []).evaluate(q, "", [])[0][202]
    assert len(result) == 1 and not result[0]["truth"] and len(result[0]["atoms"]) == 2


def test_204_generated_scope_contrasts():
    """Pure grammar fixtures, not statements of law."""
    roles = ["법원", "검사", "피고인", "피의자", "변호인"]
    objects = ["기록", "서류", "문서", "자료"]
    actions = ["제출", "교부", "송부", "보관"]

    def suffix(word, p):
        return word + p[0 if (ord(word[-1]) - 44032) % 28 else 1]

    def event(role, obj, act):
        return f"{suffix(role,'은는')} {suffix(obj,'을를')} {act}"

    modes = [
        ("할 수 있다", "될 수 있다", "할 수 없다"),
        ("할 수 없다", "될 수 없다", "할 수 있다"),
        ("해야 한다", "되어야 한다", "할 의무가 없다"),
    ]
    tested = 0
    for i, (r, o, a, (active, passive, opposite)) in enumerate(
        product(roles, objects, actions, modes)
    ):

        def make(q):
            return Passage(f"cpa.{i}.0", q, "fixture", str(i), "2018-01-01", "statute", "bound")

        q = event(r, o, a) + active + "."
        e = Inference([make(q)], "2019-01-01")
        for kind, test, expected in [
            ("voice", f"{suffix(o,'은는')} {r}에 의하여 {a}{passive}.", True),
            ("opposite", event(r, o, a) + opposite + ".", False),
            ("role", event(roles[roles.index(r) - 1], o, a) + active + ".", None),
            ("object", event(r, objects[objects.index(o) - 1], a) + active + ".", None),
            ("guard", "신청이 있는 경우에만 " + q, None),
        ]:
            p = e.direct(test)
            assert (p[0]["truth"] if p else None) is expected, (kind, q, test)
            tested += 1
    assert tested == 1200


def test_204_published_results():
    from tools.run_inference204 import LOCK, DATA, STAGES, read, code, old, HISTORY

    lock = read(LOCK)
    report = read(DATA / "exam_inference204_scores.json")
    assert lock["role"] == "development" and lock["version"] == 204
    assert lock["code"] == code() and report["lock"] == digest(lock)
    assert lock["baseline"] == digest(read(old.LOCK)) and lock["history"] == HISTORY
    assert (
        set(lock["predictions"])
        == set(lock["diagnosis"])
        == set(report["years"])
        == {"2019", "2020"}
    )
    assert report["overall"]["194"] == read(DATA / "exam_doctrine194_scores.json")["overall"]["194"]
    stats = report["diagnostics"]
    assert sum(d["total"] for d in stats.values()) == 77
    assert sum(sum(d["pilot"].values()) for d in stats.values()) == 12
    for year, d in stats.items():
        assert d["total"] == sum(d["reasons"].values()) == d["searched"] + d["features"]["held"]
        base = report["years"][year]["194"]
        assert d["total"] == base["claims"] - base["confirmed"]
    for s in STAGES:
        row = report["overall"][str(s)]
        gaps = row["unresolved_per_question"]
        assert row["correct"] <= row["answered"] <= gaps.get("0", 0)
        assert row["questions"] == sum(gaps.values()) == 40
        assert (
            row["claims"]
            == row["confirmed"] + sum(int(n) * count for n, count in gaps.items())
            == 159
        )
        for key in ("correct", "answered", "questions", "confirmed", "claims"):
            assert row[key] == sum(r[str(s)][key] for r in report["years"].values())
    assert report["transitions"]["194-204"] == {"added": 1, "lost": 0, "reversed": 0, "shared": 82}
    assert row["confirmed"] == row["agreement"]["correct"] == 83
    assert row["correct"] == row["answered"] == 5
