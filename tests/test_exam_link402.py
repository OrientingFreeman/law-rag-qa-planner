from dataclasses import replace
from types import SimpleNamespace as NS
import pytest
from law_rag.reasoning.cite310_laws import Edition
from law_rag.reasoning.compound_sources import Book
from law_rag.reasoning.dep384_sources import Evidence
from law_rag.reasoning.gap390_retrieve import Sections
from law_rag.reasoning.integrated274_core import Query
from law_rag.reasoning.integrated274_proof import validate
from law_rag.reasoning.link402_audit import record, summarize, digest
from law_rag.reasoning.link402_cite import parse, select, verify
from law_rag.reasoning.link402_quote import constitution, PINS, fingerprint, joined
from law_rag.reasoning.link402_windows import dismissal
from law_rag.reasoning.link402_index import Reader, Matcher, inspect
from law_rag.reasoning.ratio396_index import Reader as General
from tools import run_link402 as run, score_link402 as grade

DAY = "2020-04-01"
THEN = "2010-01-01"
ENUM = "다음 경우에 결정한다. 1. 신청이 있는 때 2. 심사가 끝난 때"
CITE = "형사소송법 제2조 제2호"
BODY = "【이 유】\n"


def fixture(d=None):
    idx = object.__new__(Matcher)
    docs = {"p1": d} if d else {}
    rows = {
        "2.0": dict(text=ENUM, items=True),
        **{
            k: dict(text="절차를 확인한다.")
            for k in ("318.2", "365.1", "365.2", "458.2")
        },
    }
    chain = [Edition("cpa", day, "v" + day, rows.copy()) for day in (THEN, DAY)]
    idx.laws = {"cpa": chain}
    idx.book = Book(
        NS(docs=docs, day=DAY, held=set(), edges=[]),
        [
            dict(
                id=v.source, day=v.day, rows={"cpa." + k: r for k, r in v.rows.items()}
            )
            for v in chain
        ],
    )
    idx.supplement = NS(held=set(), docs={})
    idx.candidates = {}

    def rank(q):
        idx.candidates[q] = ((), ())
        return ()

    idx.ranker = NS(rank=rank)
    idx.semantic = Evidence(idx)
    idx.sections = Sections(idx)
    idx.discoveries = {}
    idx.alignment = Reader(idx, True)
    idx.general = General(idx, False)
    return idx


def opinion(summary, issue, articles, body=None):
    return dict(
        day=THEN,
        ref="2009도123",
        kind="판결",
        refs="",
        summary="[1] " + summary,
        issue="[1] " + issue,
        articles="[1] " + articles,
        body=BODY + (body or summary) + ".",
    )


def prove(idx, text):
    q = Query(text, DAY)
    path = idx.alignment.evaluate(q)[-1]
    if path:
        validate(q, path)
    return path


def test_coordinated_items():
    assert parse(
        "형사소송법 제2조 제1항 제3호, 제4호, 제2항 제1호, 제5조의2 제3호 /"
    ) == (
        ("cpa", "2", "1", "3"),
        ("cpa", "2", "1", "4"),
        ("cpa", "2", "2", "1"),
        ("cpa", "5-2", None, "3"),
    )
    assert parse("형법 제3조, 같은 법 제4조 제1호")[-1] == ("criminal", "4", None, "1")
    assert parse("헌법 제12조 제1항, 제3항")[-1] == ("constitution", "12", "3", None)


@pytest.mark.parametrize(
    "s",
    [
        "제3호",
        "법 제1조",
        "제1항 제2호",
        "형법 제2호",
        "형법 제1조 제2호 가목",
        "형법 제1조 제2호 내지 제4호",
        "형법 제1조, 헌법 제1조, 같은 법 제3조",
        "형법 제1조, 형사소송법 제2항",
        "형법 제1조, 제0호",
        "형법 제1조 및",
        "구 형법 제1조",
        "형법 제1조, 같은법시행규칙 제2조",
    ],
)
def test_no_guessing(s):
    assert not parse(s)


@pytest.mark.parametrize(
    "raw",
    [
        ENUM.replace("1.", "3."),
        ENUM.replace("2.", "1."),
        ENUM + " 4. 내용",
        ENUM + " 다만 예외다.",
        ENUM.replace("다음", "위"),
        ENUM.replace("1.", "1)"),
        ENUM + " 3. ",
    ],
)
def test_item_structure(raw):
    assert not select(raw, "2")


def test_unrelated_revision_keeps_raw_binding():
    idx = fixture()
    idx.laws["cpa"][0].rows["2.0"] = dict(text=ENUM.replace("신청", "청구"), items=True)
    state, units = verify(idx, CITE, THEN, constitution)
    assert state == "verified" and len(units) == 1
    unit = units[0]
    assert unit["id"] == "cpa.2.0:2" and unit["hash"] == digest(ENUM)
    a, b = unit["span"]
    assert ENUM[a:b].startswith("2. 심사")
    assert verify(idx, CITE + ", 제1호", THEN, constitution)[1] == ()


@pytest.mark.parametrize(
    "change",
    [
        "header",
        "text",
        "tie",
        "transition",
        "caution",
        "partial",
        "removed",
        "early",
        "later",
    ],
)
def test_intervening_change(change):
    idx = fixture()
    first = idx.laws["cpa"][0]
    mid = replace(first, source="other", day="2015-01-01", rows=first.rows.copy())
    if change == "header":
        mid.rows["2.0"] = dict(text=ENUM.replace("결정", "기각"), items=True)
    if change in ("text", "tie"):
        mid.rows["2.0"] = dict(text=ENUM.replace("심사", "청구"), items=True)
        if change == "tie":
            mid = replace(mid, day=THEN)
    if change in ("transition", "caution"):
        mid.rows["2.0"] = dict(mid.rows["2.0"], **{change: True})
    if change == "partial":
        mid = replace(mid, partial=True)
    if change == "removed":
        mid.rows.clear()
    idx.laws["cpa"].append(mid)
    since = {"early": "2009-01-01", "later": "2022-01-01"}.get(change, THEN)
    assert verify(idx, CITE, since, constitution) == ("item_or_history", ())


def test_absent_family_blocks_all():
    idx = fixture()
    assert verify(idx, CITE + ", 법원조직법 제8조", THEN, constitution) == (
        "absent_law",
        (),
    )
    assert verify(idx, "형사소송법 제2조 제8호", THEN, constitution)[1] == ()


def test_item_mismatch():
    d = opinion(
        "신청서를 확인한 뒤 재판을 한다",
        "심사 절차",
        CITE,
        "법원은 형사소송법 제3조 제2호를 적용할 수 있다",
    )
    idx = fixture(d)
    hits = idx.sections.rank(d["summary"], set())
    assert inspect(idx, hits[0]) == ("item_discrepancy", None)


@pytest.mark.parametrize(
    "ref,since,day",
    [
        (("constitution", "12", "1", "2"), THEN, DAY),
        (("constitution", "11", "1", None), THEN, DAY),
        (("constitution", "12", "2", None), THEN, DAY),
        (("constitution", "12", "3", None), "1987-01-01", DAY),
        (("constitution", "12", "3", None), THEN, "2021-01-01"),
        (("constitution", "12", None, None), THEN, DAY),
    ],
)
def test_constitution_scope(ref, since, day):
    assert not constitution(ref, since, day)


QUOTED = "법관이 절차를 확인하여야 한다. 다만 긴급한 때에는 사후에 확인한다."
GUARD = "형사재판 중인 피고인에 대하여 법원이 구속영장을 발부하는 경우에는 검사의 신청이 있어야 한다."


def warrant_case(monkeypatch):
    monkeypatch.setitem(PINS, "3", fingerprint(QUOTED))
    head = "헌법상 영장제도의 취지에 비추어 볼 때, 헌법 제12조 제3항은 헌법 제12조 제1항과 함께 적법절차의 원칙을 정하며 범죄수사를 위하여 수사기관 중 검사만 신청한다는 의미이고, "
    tail = "형사재판을 주재하는 법원이 피고인에 대하여 구속영장을 발부하는 경우에도 검사의 신청이 있어야 한다는 것이 그 규정의 취지라고 볼 수는 없다"
    summary = head + tail
    body = (
        '헌법 제12조 제3항은 "'
        + QUOTED
        + '"고 규정하고 있는바, '
        + summary.replace("헌법 제12조 제3항은", "위 규정은")
    )
    return opinion(
        summary,
        "법원이 재판 중인 피고인에 대하여 구속영장을 발부하는 경우에도 반드시 검사의 신청이 있어야 하는지 여부(소극)",
        "헌법 제12조 제1항, 제3항",
        body,
    )


def test_quoted_proviso(monkeypatch):
    d = warrant_case(monkeypatch)
    assert list(joined(d))
    idx = fixture(d)
    p = prove(idx, GUARD)
    assert not p["truth"] and set(p["ids"]) == {
        "constitution.12.1",
        "constitution.12.3",
        "p1",
    }
    assert not idx.general.evaluate(Query(GUARD, DAY))[-1]
    assert not prove(idx, GUARD.replace("피고인", "피의자"))
    assert not prove(idx, GUARD.replace("구속영장", "체포영장"))
    assert not prove(idx, GUARD.replace("검사", "사법경찰관"))


@pytest.mark.parametrize(
    "change",
    ["proviso", "opposite", "date", "issue", "next", "citation", "review", "summary"],
)
def test_quoted_limits(monkeypatch, change):
    d = warrant_case(monkeypatch)
    if change == "proviso":
        d["body"] = d["body"].replace("긴급", "일반")
    if change == "opposite":
        d["body"] = d["body"].replace("없다", "있다")
    if change == "date":
        d["day"] = "1987-01-01"
    if change == "issue":
        d["issue"] = d["issue"].replace("소극", "적극")
    if change == "next":
        d["body"] += "\n다만, 특별한 사정이 있으면 예외로 한다."
    if change == "citation":
        d["articles"] = "[1] 헌법 제12조 제3항"
    if change == "summary":
        d["summary"] = ""
    idx = fixture(d)
    if change == "review":
        idx.book.alerts["p1"] = ["review"]
    assert not prove(idx, GUARD)


WINDOW = (
    "약식명령에 불복하여 정식재판을 청구한 피고인이 정식재판절차의 제1심에서 2회 불출정하여 "
    "법 제318조 제2항에 따른 증거동의가 간주된 후 증거조사를 완료한 이상, "
    "간주의 대상인 증거동의는 증거조사가 완료되기 전까지 취소 또는 철회할 수 있으나 "
    "일단 증거조사를 완료한 뒤에는 철회 또는 취소가 인정되지 아니하는 점, "
    "증거동의 간주가 피고인의 진의와는 관계없이 이루어지는 점 등에 비추어, "
    "나중에 이의를 제기해도 증거능력이 상실되는 것이 아니다"
)
BEFORE = "피고인이 불출석으로 증거동의가 간주된 경우라도 아직 증거조사가 완료되지 않았다면 다음 공판기일에 피고인이 출석하여 증거동의를 취소할 수 있다."
AFTER = BEFORE.replace(
    "아직 증거조사가 완료되지 않았다면", "이미 증거조사가 완료되었다면"
)


def evidence_case():
    return opinion(
        WINDOW,
        "제1심에서 증거동의 간주 후 증거조사를 완료한 이상, 이의제기로 증거능력이 상실되는지 여부(소극)",
        "형사소송법 제318조 제2항, 제365조, 제458조 제2항",
    )


@pytest.mark.parametrize("verb", ["철회", "취소"])
def test_temporal_window(verb):
    idx = fixture(evidence_case())
    for text, truth in ((BEFORE, True), (AFTER, False)):
        statement = text.replace("취소", verb)
        p = prove(idx, statement)
        assert p["truth"] is truth and len(p["ids"]) == 5
        assert prove(idx, statement.replace("있다", "없다"))["truth"] is not truth
        assert idx.general.evaluate(Query(statement, DAY))[-1] is None


@pytest.mark.parametrize(
    "a,b",
    [
        ("피고인이 불출석", "증인이 불출석"),
        ("간주된 경우라도", "간주된 경우에만"),
        ("완료되지 않았다면", "개시되지 않았다면"),
        ("피고인이 출석", "검사가 출석"),
        ("취소할", "포기할"),
        ("증거동의", "자백"),
        ("증거조사", "신문"),
    ],
)
def test_wrong_action_or_scope(a, b):
    assert not prove(fixture(evidence_case()), BEFORE.replace(a, b))


@pytest.mark.parametrize(
    "a,b",
    [
        ("있으나", "없으나"),
        ("전까지", "이후에"),
        ("뒤에는", "전에는"),
        ("인정되지 아니하는", "인정되는"),
        ("취소 또는 철회", "취소 또는 취소"),
        ("나중에", "다만 나중에"),
    ],
)
def test_both_sides_required(a, b):
    d = evidence_case()
    d["body"] = d["body"].replace(a, b)
    assert not prove(fixture(d), BEFORE)


def test_dismissal_must_be_complete():
    s = "판단을 누락하여도 위법하다고 할 수 없으므로(대법원 2001. 1. 1. 선고 2000도123 판결 참조), 이 부분 상고이유는 받아들일 수 없다"
    x = "".join(s.split())
    assert dismissal(x) == "판단을누락하여도위법하다고할수없다"
    assert dismissal(x + "다만예외가있다") != dismissal(x)


def test_replay_audit():
    idx = fixture(evidence_case())
    q = Query(BEFORE, DAY)
    hit = idx.discover(q)[1]
    old = dict(
        claim="x",
        state="screened",
        target=True,
        after=["no_crosscheck"],
        manifest=digest([(h.key, h.score, h.legacy, h.stamp) for h in hit]),
    )
    row = idx.report(q, old)
    assert row["controls"] == 6 and summarize([row])["newly_supported"] == 1
    with pytest.raises(ValueError):
        summarize([row, row])
    with pytest.raises(ValueError):
        record(old, [], [], [], 0)


@pytest.mark.parametrize("same", [False, True])
def test_bad_replay(tmp_path, same):
    a, b = [
        tmp_path / "link402" / mode / f"link{next(iter(run.DAYS))}"
        for mode in ("normal", "reverse")
    ]
    for path in (a, b):
        path.parent.mkdir(parents=True)
    a.write_text("{}")
    if same:
        b.hardlink_to(a)
    else:
        b.write_text("[]")
    with pytest.raises(ValueError, match="invalid replay"):
        run.freeze(tmp_path)


def test_lock(tmp_path):
    lock = run.core.read(run.LOCK)
    assert lock["code"] == run.code() and lock["prior"] == digest(
        run.core.read(run.prior.LOCK)
    )
    assert set(lock["predictions"]) == {"2014", "2019", "2020"}
    out = tmp_path / "link402"
    out.mkdir()
    run.persist(out / "lock402", dict(lock, role="unseen"))
    with pytest.raises(ValueError):
        grade.registered(tmp_path, "normal")


@pytest.mark.parametrize("key", ["hold", "goal", "context", "topic"])
def test_existing_review_restrictions(key):
    idx = fixture(evidence_case())
    q = Query(BEFORE, DAY)
    assert idx.alignment.evaluate(q)[-1]
    assert idx.alignment.evaluate(replace(q, **{key: "보류"}))[0] == "scope"


def test_temporal_conflict():
    first = evidence_case()
    second = dict(first, ref="2009도333")
    for name in ("body", "summary"):
        second[name] = (
            second[name]
            .replace("있으나", "없으나")
            .replace("인정되지 아니하는", "인정되는")
        )
    idx = fixture(first)
    idx.book.tl.docs["p2"] = second
    idx.sections = Sections(idx)
    state, _, _, proof = idx.alignment.evaluate(Query(BEFORE, DAY))
    assert state == "conflict" and proof is None


@pytest.mark.parametrize("change", ["ref", "summary", "body", "opinion", "limit"])
def test_recheck_window_authority(change):
    d = evidence_case()
    idx = fixture(d)
    assert prove(idx, BEFORE)
    if change == "ref":
        d["articles"] = "[1] 형사소송법 제318조 제2항"
    if change == "summary":
        d["summary"] = d["summary"].replace("철회", "신청")
    if change == "body":
        d["body"] = d["body"].replace("전까지", "후부터")
    if change == "opinion":
        idx.supplement.held.add(d["ref"])
    if change == "limit":
        d["body"] += "\n다만, 다음 상황에서는 허용되지 않는다."
    if change == "summary":
        with pytest.raises(ValueError, match="changed retrieval"):
            prove(idx, BEFORE)
    else:
        assert not prove(idx, BEFORE)


def test_general_item_requires_a_complete_holding():
    s = "피고인은 재판에 제출된 참고자료를 열람할 수 있다"
    d = opinion(s, "자료 열람 절차", CITE)
    idx = fixture(d)
    hit = idx.sections.rank(s, set())[0]
    state, rule = inspect(idx, hit)
    assert state == "eligible" and rule.method == "whole_reason"
    assert {u["id"] for u in rule.units} == {"cpa.2.0:2", "p1"}
    d["body"] = BODY + s.replace("있다", "없다")
    assert inspect(idx, hit) == ("item_verified", None)
