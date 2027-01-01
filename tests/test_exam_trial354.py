"""349-354. Synthetic claims and dated sources only. No papers or keys."""

from types import SimpleNamespace as NS
import pytest

from tools import prepare_trial354 as prep, run_trial354 as run, score_trial354 as score
from tools.independent_trial354 import decide, replay, overlap
from tools.index_trial354 import dated
from law_rag.reasoning.trial354_audit import barrier
from law_rag.reasoning.trial354_index import inclusion, support
from law_rag.reasoning.compound_sources import Book
from law_rag.reasoning.doctrine_lineage import Timeline

ROW = [
    "다음 설명 중 옳지 않은 것은?",
    "통지를 한다.",
    "신청을 한다.",
    "출석한다.",
    "제출한다.",
]
ITEM = "기타 특히 신용할 만한 정황에 의하여 작성된 문서"
SUBJECT = "다른피고인에대한형사사건의공판조서중일부인증인신문조서"
ISSUE = SUBJECT + "의증거능력유무(적극)"
LAW = "형사소송법제315조제3호에정한서류로서당연히증거능력이있"
RAW = (
    SUBJECT.split("중일부")[0]
    + "는"
    + LAW
    + "는바,공판조서중일부인증인신문조서역시"
    + LAW
    + "다고보아야할것이다"
)


def book(changed=False):
    def version(day, value):
        return dict(
            day=day,
            id="l" + day,
            rows={
                "cpa.315.0": dict(
                    text="다음에 게기한 서류는 증거로 할 수 있다. 1. 가 2. 나 3. "
                    + value
                )
            },
        )

    return Book(
        Timeline({}, prep.DAY, [], {}),
        [
            version("2000-01-01", ITEM),
            version("2010-01-01", "새 문서" if changed else ITEM),
            version("2012-01-01", ITEM),
        ],
    )


def test_gate(tmp_path):
    with pytest.raises(ValueError):
        prep.paper(b"missing")
    with pytest.raises(ValueError):
        prep.checked([ROW] * 20)
    with pytest.raises(ValueError):
        list(prep.requests([ROW, ROW], prep.DAY))
    with pytest.raises(ValueError):
        run.run(None, None, None, tmp_path, 2018)


def test_isolation():
    a, b = [
        list(prep.requests([row], prep.DAY))[0][1]
        for row in [ROW, ROW[:2] + ROW[2:][::-1]]
    ]
    assert a[0] == b[0] and len(a) == 4 and a[1] != b[1]
    assert overlap([ROW], prep.DAY, [([ROW], "2019-01-01")]) == dict(
        identical_distinct_claims=4, identical_questions=1
    )


def test_no_missing_proof_or_order_changes(monkeypatch):
    q = list(prep.requests([ROW], prep.DAY))[0][1][0][2]
    engine = NS(
        decide=lambda *_: (
            dict(proofs=[], review=False, state="FALSE"),
            dict(stop="proved"),
        )
    )
    with pytest.raises(ValueError):
        decide(engine, q)
    import tools.independent_trial354 as test

    monkeypatch.setattr(test, "SyntaxEngine", lambda idx: idx)
    i = iter(range(8))
    monkeypatch.setattr(test, "decide", lambda *args: ({"state": "UNKNOWN"}, next(i)))
    with pytest.raises(ValueError, match="order"):
        replay([ROW], prep.DAY, None)


@pytest.mark.parametrize("where", ["statute", "future", "supplement", "law"])
def test_cutoff(where):
    b = book()
    sup = NS(docs={})
    laws = {}
    if where == "future":
        b.tl.docs["p1"] = dict(day="2014-07-27")
    if where == "supplement":
        sup.docs["p1"] = dict(day="2014-07-27")
    if where == "law":
        laws["r"] = [NS(day="2015-01-01")]
    with pytest.raises(ValueError, match="edition" if where == "statute" else "future"):
        dated(b, laws, sup)


@pytest.mark.parametrize(
    "role,expected",
    [
        ("review", "review"),
        ("no_span", "no_span"),
        ("argument", "non_principle"),
        ("application", "non_principle"),
        ("statute", "other"),
        ("principle", "other"),
    ],
)
def test_barriers(role, expected):
    assert barrier([dict(role=role)]) == expected
    assert (
        barrier([dict(role="statute", differences=["negation", "actors"])]) == "scope"
    )
    assert barrier([dict(role="principle", differences=["effect"])]) == "effect"
    with pytest.raises(ValueError):
        barrier([])


def test_signed_binding():
    reading, unit = inclusion(RAW, ISSUE, book(), "2005-01-01")
    assert unit["id"] == "cpa.315.0:3" and unit["history"]
    for pos, neg in zip(reading.affirmed, reading.denied, strict=True):
        assert reading.sign(pos) is True and reading.sign(neg) is False
        for changed in [
            "다만," + pos,
            pos.replace("다른피고인", "당해피고인"),
            pos + "는아니다",
        ]:
            assert reading.sign(changed) is None


@pytest.mark.parametrize(
    "raw,issue,changed,day",
    [
        (RAW.replace("제3호", "제2호", 1), ISSUE, False, "2005-01-01"),
        (RAW, ISSUE.replace("적극", "소극"), False, "2005-01-01"),
        (RAW, ISSUE, True, "2005-01-01"),
        (RAW, ISSUE, False, "2015-01-01"),
        (RAW + "다만", ISSUE, False, "2005-01-01"),
    ],
)
def test_no_inclusion(raw, issue, changed, day):
    assert inclusion(raw, issue, book(changed), day) is None


def test_held_never_calls_reader():
    doc = dict(ref="ref", day="2005-01-01", summary="")
    idx = NS(book=book(), supplement=NS(docs={"p1": doc}, held={"ref"}))
    assert support(idx, "p1", None) is None


def test_registered(tmp_path):
    lock = run.core.read(run.LOCK)
    assert lock["code"] == run.code() and lock["prior"] == run.digest(
        run.core.read(run.span.LOCK)
    )
    assert set(lock["predictions"]) == {"2014", "2019", "2020"}
    assert not set(lock["development"]) & {lock["transfer"]}
    run.persist(tmp_path / "lock354", dict(lock, transfer=2020))
    with pytest.raises(ValueError, match="unregistered"):
        score.validate(tmp_path, tmp_path)


def test_stop_alignment():
    from tools.report_transfer_stops import breakdown

    group = list(prep.requests([ROW], prep.DAY))[0][1]
    checks = [
        dict(label=label, claim=key, query=q.key, state="UNKNOWN", stop="unresolved")
        for label, key, q in group
    ]
    record = dict(
        paper=prep.digest([ROW]),
        info=dict(day=prep.DAY),
        records=dict(standalone=[dict(checks=checks)]),
    )
    result = breakdown([ROW], prep.DAY, record)
    assert result["stops"] == {"unresolved": 4}
    assert sum(result["unresolved_syntax"].values()) == 4
    checks.reverse()
    with pytest.raises(ValueError, match="proposition"):
        breakdown([ROW], prep.DAY, record)


def test_published_totals_match_frozen_inputs():
    data = run.span.DATA
    scores = run.core.read(data / "exam_trial354_scores.json")
    stops = run.core.read(data / "exam_trial354_stops.json")
    assert scores["lock"] == stops["lock"] == run.digest(run.core.read(run.LOCK))
    for year in run.YEARS:
        arm = scores["years"][str(year)]["standalone"]
        reasons = stops["years"][str(year)]
        assert sum(reasons["stops"].values()) == arm["claims"]
        assert reasons["stops"].get("proved", 0) == arm["confirmed"]
        assert (
            sum(reasons["unresolved_syntax"].values()) == reasons["stops"]["unresolved"]
        )
        assert arm["answered"] <= arm["unresolved_per_question"].get("0", 0)
    assert sum(scores["barriers"].values()) == 38
    assert (
        sum(scores["recovered"].values()) <= scores["transitions"]["reduced"]["added"]
    )
