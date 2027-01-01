from dataclasses import replace
from types import SimpleNamespace as NS
import pytest

from law_rag.reasoning.cite310_laws import Edition
from law_rag.reasoning.compound_sources import Book
from law_rag.reasoning.integrated274_core import Query
from law_rag.reasoning.integrated274_proof import validate
from law_rag.reasoning.dep384_sources import Evidence
from law_rag.reasoning.gap390_retrieve import Sections
from law_rag.reasoning.ratio396_spans import clauses, numbered
from law_rag.reasoning.ratio396_laws import citations, operative, verify
from law_rag.reasoning.ratio396_index import Matcher, Reader
from law_rag.reasoning.ratio396_audit import record, summarize, digest
from tools import run_ratio396 as run, score_ratio396 as grade

DAY = "2020-04-01"
THEN = "2015-01-01"
S = "피고인이 기록을 신청한다 하더라도 신청서가 있다고 볼 수 없다"
T = "피고인이 기록을 신청한 경우, 신청서가 있다고 볼 수 없다."
LAW = "형사소송법 제3조 제1항"
BODY = "【이 유】\n"


def opinion(s=S):
    return dict(
        day=THEN,
        ref="2014도123",
        kind="판결",
        refs="",
        summary="[1] " + s + ".",
        issue="[1] 기록 신청의 효과",
        articles="[1] " + LAW,
        body=BODY + s + ".",
    )


def fixture(d=None):
    idx = object.__new__(Matcher)
    docs = {"p1": d or opinion()}
    rows = {
        "3.1": dict(text="기록은 법원에 둔다."),
        "3.2": dict(text="서류는 보존한다."),
    }
    chain = [Edition("cpa", day, "v" + day, rows.copy()) for day in (THEN, DAY)]
    idx.laws = {
        "cpa": chain,
        "criminal": [
            Edition("criminal", THEN, "a", {"52.1": dict(text="형을 감경할 수 있다.")})
        ],
    }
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
    idx.general = Reader(idx, False)
    return idx


def result(idx, text=T):
    return idx.alignment.evaluate(Query(text, DAY))[-1]


@pytest.mark.parametrize(
    "raw",
    [
        "제1조",
        "형법 제5항",
        "민법 제52조",
        "형법 제1조 내지 제4조",
        "형법 제2조, 제3호",
        "형법 제3조, 형사소송법 제1항",
        "형법 제3조, 외국법 제4조",
        "형법 제3조 단서",
        "형법 제3조,",
        "구 형법 제1조",
    ],
)
def test_reject_unbound_citation(raw):
    assert not citations(raw)


def test_multiple_statutes_and_inheritance():
    assert citations("형법 제52조, 형사소송법 제361조의3 제1항, 제2항 /") == (
        ("criminal", "52", None),
        ("cpa", "361-3", "1"),
        ("cpa", "361-3", "2"),
    )
    idx = fixture()
    s = "형법 제52조, 형사소송법 제3조"
    state, units = verify(idx, s, THEN)
    assert state == "verified" and {u["id"] for u in units} == {
        "criminal.52.1",
        "cpa.3.1",
        "cpa.3.2",
    }
    del idx.laws["criminal"]
    assert verify(idx, s, THEN) == ("continuity", ())


@pytest.mark.parametrize(
    "alter",
    [
        "text",
        "tie",
        "transition",
        "caution",
        "deleted",
        "added",
        "partial",
        "unknown_start",
    ],
)
def test_pinned_chain(alter):
    idx = fixture()
    chain = idx.laws["cpa"]
    mid = replace(chain[0], day="2017-01-01", source="b", rows=chain[0].rows.copy())
    if alter in ("text", "tie"):
        mid.rows["3.1"] = dict(text="기록을 폐기한다.")
        if alter == "tie":
            mid = replace(mid, day=THEN)
    if alter in ("transition", "caution"):
        mid.rows["3.1"] = dict(mid.rows["3.1"], **{alter: True})
    if alter == "deleted":
        del mid.rows["3.2"]
    if alter == "added":
        mid.rows["3.3"] = dict(text="별도 요건")
    if alter == "partial":
        mid = replace(mid, partial=True)
    if alter == "unknown_start":
        chain.pop(0)
    chain.append(mid)
    assert verify(idx, "형사소송법 제3조", THEN) == ("continuity", ())


@pytest.mark.parametrize(
    "text", ["기록을 둔다.<개정 1990.12.20>", "기록을 둔다.<신설 1990ㆍ12ㆍ20>"]
)
def test_trailing_note(text):
    assert operative(text) == operative("기록을 둔다.")


@pytest.mark.parametrize(
    "suffix",
    ["<개정 1990.12.2", "<개정 1990.02.30>", "<삭제>", "<개정 1990.12.20> 단서"],
)
def test_not_metadata(suffix):
    assert not operative("기록을 둔다." + suffix)


def test_general_derivation():
    idx = fixture()
    p = result(idx)
    assert p["truth"] and set(p["ids"]) == {"p1", "cpa.3.1"}
    validate(Query(T, DAY), p)
    d = idx.book.tl.docs["p1"]
    u = next(u for u in p["trace"] if u["id"] == "p1")
    a, b = u["span"]
    assert digest(d["body"][a:b]) == u["hash"]
    assert not result(idx, T.replace("없다", "있다"))["truth"]
    assert idx.general.evaluate(Query(T, DAY))[-1] == p
    d["body"] = BODY + S.replace("없다", "있다")
    assert not result(idx)


@pytest.mark.parametrize(
    "alter",
    [
        "held",
        "supplement",
        "alert",
        "cross",
        "omission",
        "missing",
        "exception",
        "fact",
        "quote",
        "voice",
        "number",
        "ref",
        "future",
        "scope",
    ],
)
def test_reason_alone_cannot_authorize(alter):
    d = opinion()
    if alter == "cross":
        d["summary"] = d["summary"].replace("없다", "있다")
    if alter == "omission":
        d["summary"] = ""
    if alter == "missing":
        d["body"] = ""
    if alter == "exception":
        d["body"] += "\n다만 신청이 있으면 예외로 한다."
    if alter == "fact":
        d["body"] = BODY + "이 사건에서 " + S
    if alter == "quote":
        d["body"] = BODY + "“" + S + "”"
    if alter == "voice":
        d["body"] = BODY + "피고인은 " + S + "고 주장한다."
    if alter == "number":
        d["articles"] = "[2] " + LAW
    if alter == "ref":
        d["articles"] = "[1] 형법 제52조, 민법 제1조"
    if alter == "scope":
        d["issue"] += "(한정소극)"
    idx = fixture(d)
    if alter == "held":
        idx.book.tl.held.add(d["ref"])
    if alter == "supplement":
        idx.supplement.held.add(d["ref"])
    if alter == "alert":
        idx.book.alerts["p1"] = ["review"]
    if alter == "future":
        d["day"] = "2021-01-01"
        with pytest.raises(ValueError):
            result(idx)
        return
    assert not result(idx)


@pytest.mark.parametrize(
    "text",
    [
        T.replace("피고인", "법원"),
        T.replace("경우,", "경우에만"),
        "오직 " + T,
        "다만, " + T,
        "다음날부터 " + T,
        T.replace("기록", "증거"),
        T.replace("신청서", "결정서"),
    ],
)
def test_no_loss_of_conditions(text):
    assert not result(fixture(), text)


def test_independent_segment():
    d = opinion()
    d["summary"] = "[1] 기록을 열람할 수 있다, 한편 " + S + "."
    d["body"] = (
        BODY
        + "당사자가 기록을 열람할 수 있음이 명백하다(대법원 2010. 3. 3. 선고 2009도112 판결 참조). 한편 "
        + S
        + "."
    )
    p = result(fixture(d))
    assert p["truth"]
    assert any(d["body"][s.start : s.end].startswith("피고인") for s in clauses(d))


def test_changed_hit_and_audit():
    idx = fixture()
    hits = idx.discover(Query(T, DAY))[1]
    h = hits[0]
    with pytest.raises(ValueError):
        numbered(idx.book.tl.docs["p1"], replace(h, stamp="bad"))
    manifest = digest([(h.key, h.score, h.legacy, h.stamp)])
    old = dict(
        claim="k",
        target=True,
        stage="source_gate",
        screens=["continuity"],
        manifest=manifest,
    )
    row = idx.report(Query(T, DAY), old)
    assert row["controls"] == 6 and summarize([row])["stages"] == {"bound": 1}
    with pytest.raises(ValueError):
        summarize([row, row])
    with pytest.raises(ValueError):
        record(old, [], [], [], 0)


def test_lock(tmp_path):
    lock = run.core.read(run.LOCK)
    assert lock["code"] == run.code() and lock["prior"] == digest(
        run.core.read(run.prior.LOCK)
    )
    assert set(lock["predictions"]) == {"2014", "2019", "2020"}
    out = tmp_path / "ratio396"
    out.mkdir()
    run.persist(out / "lock396", dict(lock, role="unseen"))
    with pytest.raises(ValueError):
        grade.registered(tmp_path, "normal")


def filing_case():
    event = "변호인선임신고서를 제출하지 않은 변호인이 변호인 명의로 정식재판청구서만 제출하고 "
    late = "정식재판청구기간 경과 후에 비로소 변호인선임신고서를 제출한 경우, "
    effect = "위 정식재판청구서는 적법·유효한 정식재판청구로서의 효력이 "
    reason = event + "형사소송법 제453조 제1항이 정하는 " + late + effect
    d = opinion()
    d.update(
        summary="",
        issue="[1] "
        + event
        + late
        + "위 정식재판청구서의 정식재판청구로서의 효력 유무(소극)",
        body=BODY + reason + "없다.",
        articles="[1] 형사소송법 제32조 제1항, 제453조 제1항",
    )
    idx = fixture(d)
    add_paragraphs(idx, "32.1", "453.1")
    return idx, d, event + late + effect + "있다."


def add_paragraphs(idx, *names):
    for k in names:
        row = dict(text="신청에 관한 조문이다.")
        for v in idx.laws["cpa"]:
            v.rows[k] = row
        idx.book.current["rows"]["cpa." + k] = row


def test_missing_summary_requires_corroboration():
    idx, d, q = filing_case()
    assert not result(idx, q)["truth"]
    assert not idx.general.evaluate(Query(q, DAY))[-1]
    assert result(idx, q.replace("있다", "없다"))["truth"]
    assert not result(idx, q.replace("경과 후", "경과 전"))
    assert not result(idx, q.replace("변호인 명의", "피고인 명의"))
    d["body"] = d["body"].replace("없다", "있다")
    assert not result(idx, q)


@pytest.mark.parametrize(
    "field", ["article", "issue", "number", "missing", "body", "limit", "signed"]
)
def test_reject_unpaired_filing(field):
    idx, d, q = filing_case()
    if field == "article":
        d["articles"] = "[1] 형사소송법 제32조 제1항"
    if field == "issue":
        d["issue"] = d["issue"].replace("경과 후", "경과 전")
    if field == "signed":
        d["issue"] = d["issue"].replace("소극", "적극")
    if field == "body":
        d["body"] = d["body"].replace("제453조", "제454조")
    if field == "number":
        d["issue"] = d["issue"].replace("[1]", "[2]")
    if field == "missing":
        d["body"] = ""
    if field == "limit":
        d["body"] += "\n다만, 추가적인 제한이 있다."
    idx.sections = Sections(idx)
    assert not result(idx, q)


def test_mixed_law_discretionary_scope():
    s = (
        "피고인이 자수하였다 하더라도 자수한 자에 대하여는 법원이 임의로 형을 감경할 수 있음에 불과한 것으로서 "
        "법원이 자수감경을 하지 아니하였다거나 자수감경 주장에 대하여 판단을 하지 아니하였다 하여 위법하다고 할 수 없다"
    )
    d = opinion(s)
    d.update(
        issue="[1] 자수감경 주장에 대한 판단 누락이 위법한지 여부(소극)",
        articles="[1] 형법 제52조, 형사소송법 제323조 제2항",
    )
    idx = fixture(d)
    add_paragraphs(idx, "323.2")
    q = "자수가 임의적 감경사유인 경우에는 법원이 유죄판결을 하면서 이유에서 자수감경 주장에 대하여 판단을 하지 않아도 위법하다."
    p = result(idx, q)
    assert not p["truth"] and len(p["trace"]) == 3
    assert not idx.general.evaluate(Query(q, DAY))[-1]
    assert not result(idx, q.replace("임의적", "필요적"))
    assert not result(idx, q.replace("유죄", "무죄"))
    del idx.laws["criminal"]
    assert not result(idx, q)


def test_conflict_across_courts():
    idx = fixture()
    idx.book.tl.docs["p2"] = dict(opinion(S.replace("없다", "있다")), ref="2017도1")
    idx.sections = Sections(idx)
    state, _, _, proof = idx.alignment.evaluate(Query(T, DAY))
    assert state == "conflict" and proof is None


@pytest.mark.parametrize("same", [False, True])
def test_replay(tmp_path, same):
    a, b = [
        tmp_path / "ratio396" / mode / f"ratio{next(iter(run.DAYS))}"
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
