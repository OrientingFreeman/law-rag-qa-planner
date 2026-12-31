import pytest
from law_rag.reasoning.exam_live import digest
from law_rag.reasoning.logic_audit import diagnose


def test_205_tracks_raw_positions_even_on_review():
    q = "전항의 경우에는 신청 또는 청구를 할 수 있다."
    d = dict(text=digest(q), held=True, reason="review", axes=[], nearest=None, claim="x")
    a = diagnose(q, "", d)
    assert a["status"] == "grammar" and a["held"] and a["needs"] == "independent_review"
    assert [q[i:j] for i, j, k in a["markers"]] == ["전항", "경우", "또는"]
    with pytest.raises(ValueError):
        diagnose(q + "!!", "", d)


from law_rag.reasoning.logic_tree import expression, parse_tree


def test_206_nested_and_or_and_not_require_every_atom():
    tree = expression("(신청이있다또는동의가있다)그리고이의가없다")
    assert tree.op == "and" and tree.parts[0].op == "or"
    facts = {"신청이있다": True, "이의가있다": False}
    assert tree.evaluate(facts) is None
    assert tree.evaluate(dict(facts, 동의가있다=False)) is True
    assert tree.evaluate(dict(facts, 동의가있다=False, 이의가있다=True)) is False
    with pytest.raises(ValueError):
        expression("신청이있다또는동의가있다그리고이의가없다")


def test_206_nested_scope_and_lists():
    t = parse_tree(
        "신청이 있거나 동의가 있는 경우에는 기간이 지난 경우에만 법원은 기록을 송부해야 한다."
    )
    assert t.op == "if" and t.parts[0].op == "or" and t.parts[1].op == "only_if"
    assert parse_tree("검사 또는 변호인은 신청할 수 있다.").op == "atom"
    assert parse_tree("신청이 있는 경우에는") is None
    assert parse_tree("‘구속된 때에는 법원은 석방해야 한다.") is None


from law_rag.reasoning.logic_scope import scoped


def test_207_exception_and_explicit_nested_exception():
    s = "신청이 있는 경우에는 송부할 수 있다. 다만, 이의가 있는 경우에는 그러하지 아니하다."
    r = scoped(s)
    assert r.applicable({"신청이있는": True}) is None
    assert r.applicable({"신청이있는": True, "이의가있는": True}) is None
    assert r.applicable({"신청이있는": True, "이의가있는": False}).text == "송부할수있다"
    assert scoped(s + " 다만, 승인이 있는 경우에는 송부해야 한다.") is None
    r = scoped(s + " 다만, 그 경우에도 승인이 있는 경우에는 송부해야 한다.")
    for a, b, c, want in [
        (True, True, True, "송부해야한다"),
        (True, False, True, "송부할수있다"),
        (False, True, True, None),
        (True, True, False, None),
    ]:
        x = r.applicable({"신청이있는": a, "이의가있는": b, "승인이있는": c})
        assert (x.text if x else None) == want


def test_207_special_circumstances_and_necessity():
    r = scoped("특별한 사정이 없는 한, 제출해야 한다.")
    assert r.applicable({}) is None and r.applicable({"특별한사정이있는": False})
    assert scoped("신청이 있는 경우에만 제출할 수 있다.").applicable({"신청이있는": True}) is None


from law_rag.reasoning.logic_references import Book


def book(rows):
    return Book(
        dict(id="test", day="2019-01-01", rows={k: dict(text=v) for k, v in rows.items()}),
        "2019-02-01",
    )


def test_208_resolve_relative_parts_items_and_keep_parent():
    b = book(
        {
            "cpa.1.0": "신청해야 한다. 다만, 이의가 있는 경우에는 그러하지 아니하다.",
            "cpa.1-2.0": "전조 본문을 준용한다.",
            "cpa.2.1": "다음 각 호의 사항. 1. 갑 2. 을",
            "cpa.2.2": "전항을 준용한다.",
        }
    )
    assert b.resolve("전조", "cpa.2.1").key == "cpa.1-2.0"
    assert b.resolve("전항 제2호", "cpa.2.2").text == "을"
    assert b.resolve("제2조 제1항 각 호").text == ("갑", "을")
    assert b.resolve("제1조 단서").text.startswith("다만")
    assert "다만" in b.resolve("제1조 본문").parent
    assert b.edges("cpa.1-2.0")[0]["kind"] == "mutatis_mutandis"
    assert not b.resolve("제2조") and not b.resolve("제2조제1항제3호")
    assert not b.resolve("전항", "cpa.2.1") and not b.resolve("민법 제1조")
    with pytest.raises(ValueError):
        Book(b.edition, "2018-01-01")


def test_208_ambiguous_or_incomplete_list_is_held():
    b = book({"cpa.1.0": "다음 각호. 1. 갑 3. 병"})
    assert not b.resolve("제1조제1호")


from law_rag.reasoning.logic_modal import modal


@pytest.mark.parametrize(
    "a,b,value",
    [
        ("할 의무가 없는 것은 아니다", "해야 한다", True),
        ("할 수 없는 것은 아니다", "할 수 있다", True),
        ("해야 한다", "할 의무가 없다", False),
        ("할 수 없다", "할 의무가 없다", None),
        ("할 수 없다", "할 수 있다", False),
        ("하여야 하는 것은 아니다", "하여야 한다", False),
    ],
)
def test_209_force_pairs(a, b, value):
    base = "법원은 기록을 송부"
    assert modal(base + a).compare(modal(base + b)) is value


def test_209_never_reverse_direction_or_drop_exception():
    x = modal("신청이 있는 경우에만 허가할 수 있다.")
    assert x.compare(modal("신청이 있는 경우에는 허가할 수 있다.")) is None
    assert x.compare(modal("신청이 있는 경우에만 허가할 수 없다.")) is None
    assert (
        modal("허가할 수 있다. 다만, 이의가 있는 경우에는 그러하지 아니하다.").compare(
            modal("허가할 수 있다.")
        )
        is None
    )
    assert modal("허가하지 아니할 수 없다.") is None


from types import SimpleNamespace
from law_rag.reasoning.logic_engine import Engine
from law_rag.reasoning.logic_scope import explicit_application
from law_rag.reasoning.rebuttal_search import Passage


def engine(*texts):
    b = book({f"cpa.{i}.0": t for i, t in enumerate(texts, 1)})
    units = [
        Passage(
            k, v["text"], "test", k.split(".")[1], "2019-01-01", "statute", digest(["test", k, v])
        )
        for k, v in b.rows.items()
    ]
    return Engine(b, SimpleNamespace(day="2019-02-01", docs={}), [], {}, units)


def test_210_explicit_guards_must_be_used_and_consistent():
    source = scoped(
        "신청이 있는 경우에는 송부할 수 있다. 다만, 이의가 있는 경우에는 송부할 수 없다."
    )
    assert explicit_application(source, scoped("신청이 있고 이의가 없는 경우에는 송부할 수 있다."))
    assert explicit_application(source, scoped("신청이 있고 이의가 있는 경우에는 송부할 수 없다."))
    for s in ("신청이 있는", "이의가 없는", "신청이 있고 동의가 있는", "신청이 있고 신청이 없는"):
        assert not explicit_application(source, scoped(s + " 경우에는 송부할 수 있다."))


def test_210_all_operands_required_including_negative():
    first = "법원은 신청할 수 있다"
    second = "법원은 송부할 수 없다"
    opposite = "법원은 송부할 수 있다"
    for op, truth in [("또는", True), ("그리고", False)]:
        text = first + op + opposite
        for sources in [(first,), (first, second, opposite)]:
            paths = engine(*sources).proofs(text, scoped(text))
            assert not any(paths.values())
        paths = engine(first, second).proofs(text, scoped(text))
        assert paths[209][0]["truth"] is truth
        assert paths[209][0]["components"] == [True, False]


def test_210_review_and_context_are_not_bypassed():
    q = "법원은 신청할 수 있다."
    e = engine(q)
    for ctx, held in [("", True), ("신청이 있다.", False)]:
        d = dict(text=digest(q), held=held, reason="scope", axes=[], nearest=None, claim="x")
        assert e.inspect(q, ctx, d)[1] == {}


def test_210_delegation_requires_all_links_and_identical_scope():
    from law_rag.reasoning.logic_links import delegation

    rows = {
        "cpa.69.0": "본법에서 구속이라 함은 구인과 구금을 포함한다.",
        "cpa.73.0": "피고인을 소환함에는 소환장을, 구인 또는 구금함에는 구속영장을 발부하여야 한다.",
        "cpa.8.0": "피고인에 대하여 설명하고 기회를 준 후가 아니면 구속할 수 없다. 다만, 피고인이 도망한 경우에는 그러하지 아니하다.",
        "cpa.9.0": "법원은 합의부원으로 하여금 제8조의 절차를 이행하게 할 수 있다.",
    }
    q = "법원은 피고인에 대한 구속영장을 발부함에 있어서, 피고인에게 설명하고 기회를 주는 것을 합의부원으로 하여금 이행하게 할 수 있다."
    assert delegation(book(rows), q)[0]["truth"]
    assert delegation(book(rows), q.replace("있다", "없다"))[0]["truth"] is False
    for k in rows:
        assert not delegation(book({a: b for a, b in rows.items() if a != k}), q)
    for a, b in [
        ("피고인", "피의자"),
        ("합의부원", "법원직원"),
        ("할 수 있다", "하여야 한다"),
        ("설명하고", ""),
    ]:
        assert not delegation(book(rows), q.replace(a, b))


def test_210_quoted_definition_needs_both_limbs_and_stable_history(monkeypatch):
    from law_rag.reasoning import logic_links as links

    b = book({"cpa.10.1": "변호인을 선정하여야 한다. 1. 신청이 있는 때 2. 동의가 있는 때"})
    b.rows["cpa.10.1"]["title"] = "국선변호인"
    quote = "형사소송법제10조제1항제1호의‘신청이있는때’라고함은"
    item = SimpleNamespace(
        standalone=True,
        text=quote
        + "원래제도의취지등에비추어볼때본인이신청한경우를의미하고대리인이신청하고있거나다른사람이서명한경우는이에해당하지않는다",
        trace=lambda: dict(id="test", hash="d"),
    )
    doc = dict(summary=quote, articles="형사소송법제10조제1항제1호", ref="x", day="2018-01-01")
    timeline = SimpleNamespace(day="2019-02-01", docs={"test": doc}, held=set())
    monkeypatch.setattr(links, "extract", lambda k, d: [item])
    monkeypatch.setattr(links, "verify", lambda x, d: x.trace())
    monkeypatch.setattr(links, "bench", lambda d: "panel")
    q = "형사소송법제10조제1항의국선변호인선정사유중제1호에서정한‘신청이있는때’라고함은본인이신청한경우를의미하고대리인이신청하고있는경우는이에해당하지않는다"

    def check(text, history):
        return links.item_meaning(
            b, timeline, history, {"cpa.10.1": dict(day="2017-01-01", edition="test")}, text
        )

    assert check(q, [b.edition])[0]["components"] == [True, True]
    assert not check(q.replace("본인", "가족"), [b.edition])
    assert not check(q.replace("대리인", "신청인"), [b.edition])
    assert not check(q, [dict(day="2018-11-01", rows={}, id="changed"), b.edition])
    timeline.held.add("x")
    assert not check(q, [b.edition])


def test_210_unregistered_run_cannot_open_keys(monkeypatch, tmp_path):
    from tools import score_logic210 as grade

    monkeypatch.setattr(grade, "LOCK", tmp_path / "lock")
    (tmp_path / "lock").write_text("{}")
    (tmp_path / "lock210").write_text("{}")
    monkeypatch.setattr(grade, "batch", lambda *_: pytest.fail("key access"))
    with pytest.raises(ValueError):
        grade.score(tmp_path, tmp_path)


def test_210_published_replay_and_counts():
    from tools.run_logic210 import LOCK, DATA, NOTE_PIN, read, base, code, STAGES

    lock = read(LOCK)
    scores = read(DATA / "exam_logic210_scores.json")
    before = read(DATA / "exam_inference204_scores.json")
    assert lock["code"] == code() and lock["baseline"] == digest(read(base.LOCK))
    assert lock["role"] == "development" and lock["version"] == 210 and lock["notes"] == NOTE_PIN
    assert lock["predictions"].keys() == scores["years"].keys() == {"2019", "2020"}
    assert scores["lock"] == digest(lock)
    assert scores["overall"]["204"] == before["overall"]["204"]
    assert scores["transitions"]["204-210"] == dict(added=2, lost=0, reversed=0, shared=83)
    for y, stats in scores["diagnostics"].items():
        d = stats["counts"]
        b = scores["years"][y]["204"]
        assert d["total"] == b["claims"] - b["confirmed"] == d["eligible"] + d["held"]
        assert d["tree"] == sum(v for k, v in d.items() if k.startswith("root_"))
        assert d["structured"] <= d["tree"] <= d["combined"] <= d["eligible"]
        assert d["legacy"] <= d["combined"]
    for s in STAGES:
        a = scores["overall"][str(s)]
        gaps = a["unresolved_per_question"]
        assert a["correct"] <= a["answered"] <= gaps.get("0", 0)
        assert a["questions"] == sum(gaps.values()) == 40
        assert a["claims"] == a["confirmed"] + sum(int(n) * v for n, v in gaps.items()) == 159
        for k in ("confirmed", "claims", "questions", "answered", "correct"):
            assert a[k] == sum(z[str(s)][k] for z in scores["years"].values())
    assert a["correct"] == a["answered"] == 6
    assert a["confirmed"] == a["agreement"]["correct"] == 85
