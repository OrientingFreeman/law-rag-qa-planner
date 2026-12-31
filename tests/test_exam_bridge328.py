"""323–328. Synthetic sources only. No live sites, model, or exam files."""

from types import SimpleNamespace as NS
from dataclasses import replace
import pytest
from law_rag.reasoning.bridge328_history import decode, expand, Edition
from law_rag.reasoning.bridge328_peers import separate, Peers
from law_rag.reasoning.bridge328_holdings import restore
from law_rag.reasoning.bridge328_template import bind_roles, template
from law_rag.reasoning.bridge328_index import Bridge, Query, current, digest
from tools import (
    run_bridge328 as run,
    score_bridge328 as score,
    prepare_bridge328 as prep,
)

DAY = "2020-04-01"
TEXT = "검사는 서류를 제출하여야 한다."
LIST = "심판사건에 관한 피고인의 신청, 변경, 취소의 결정은 기록이 도달하기까지는 법원이 이를 하여야 한다."
SINGLE = (
    "심판사건에 관한 피고인의 변경의 결정은 기록이 도달하기까지는 법원이 해야 한다."
)


def linked(*sentences):
    h = [
        dict(
            id="base",
            day="2014-01-01",
            rows={
                f"cpa.{i}.1": dict(text=text, title="가상")
                for i, text in enumerate(sentences, 1)
            },
        )
    ]
    source = run.Index(run.core.Book(run.core.Timeline({}, DAY, [], {}), h))
    return source, run.Linked(source, run.Aligned(source), {})


def bridge(*sentences, rev=False, **flags):
    source, idx = linked(*sentences)
    laws = {"rules": [Edition("rules", DAY, "a", {"42.1": dict(text=LIST, **flags)})]}
    new, counts = restore(source, idx, laws)
    assert not any(counts.values())
    return Bridge(idx, new, laws, rev)


def trials(idx, text, **fields):
    return [p["truth"] for p in idx.bridge(Query(text, DAY, **fields))[0]]


PAGE = """<input id="lsId" value="005988"><input id="lsNm" value="형사소송규칙">
<input id="lsiSeq" value="4321"><input id="efYd" value="20200401">
<p class="pty1_p4">제12조(가상) ① 서류를 제출한다.</p>
<p class="pty1_de2_1">② 기록을 보존한다.</p>
<p class="pty3_p4">제2조(경과조치) 제12조의 개정규정</p>
<p class="pty3_p4">제3조(적용례) 종전의 예에 따른다.</p>""".encode()


def test_transitions():
    version, record = decode(PAGE, "005988", "4321", DAY)
    assert record["sections"] == 2 and record["unscoped"] == 1
    assert set(version.rows) == {"12.1", "12.2"}
    assert all(r["transition"] for r in version.rows.values())
    spec = ("005988", "4321", DAY, digest(record))
    assert prep.checked(PAGE, spec)[0] == version
    for bad in (
        PAGE.replace(b"4321", b"4322"),
        PAGE.replace(b"20200401", b"20200402"),
        PAGE.replace(b"12", b"13"),
        PAGE.replace(b"005988", b"001692"),
        b"",
    ):
        with pytest.raises(ValueError):
            prep.checked(bad, spec)


def test_overlap_and_ties():
    a = Edition("rules", DAY, "a", {"12.1": dict(text=TEXT)})
    b = replace(a, rows={"12.1": dict(text=LIST)})
    old = {"rules": [a]}
    with pytest.raises(ValueError):
        expand(old, [b], DAY)
    assert current(expand(old, [replace(b, day="2021-01-01")], DAY), "rules", DAY) == a
    assert not current(expand(old, [replace(b, source="b")], DAY), "rules", DAY)
    assert not current({"rules": [replace(a, partial=True)]}, "rules", DAY)


def cases():
    docs = {}
    rules = []
    for k, ref in (("one", "2017도111"), ("two", "2018도222")):
        docs[k] = dict(day=DAY, body=TEXT + k, ref=ref)
        rules.append(
            NS(key=k, ref=ref, day=DAY, start=0, end=len(TEXT), raw_hash=digest(TEXT))
        )
    return (
        NS(
            day=DAY,
            alerts=set(),
            tl=NS(docs=docs, held=set(), neighbors={"one": set(), "two": set()}),
        ),
        *rules,
    )


@pytest.mark.parametrize(
    "change",
    ["same", "copy", "held", "later", "span", "citation", "common", "edge", "alert"],
)
def test_peers(change):
    book, a, b = cases()
    assert separate(book, a, b)
    d = book.tl.docs
    if change == "same":
        b = a
    if change == "copy":
        d["two"]["body"] = d["one"]["body"]
    if change == "held":
        book.tl.held.add(a.ref)
    if change == "later":
        b.day = d["two"]["day"] = "2021-02-01"
    if change == "span":
        b.start = 1
    if change == "citation":
        d["one"]["refs"] = b.ref
    if change == "common":
        d["one"]["summary"] = d["two"]["refs"] = "2011모456"
    if change == "edge":
        book.tl.neighbors["one"].add("two")
    if change == "alert":
        book.alerts.add("two")
    assert not separate(book, a, b)


def test_peer_scope():
    book, a, b = cases()
    pool = Peers.__new__(Peers)
    pool.book = book
    p = NS(key="f", sign=True)
    link = NS(units=("unit",))
    unit = dict(id="cpa.100.1", hash="abc")
    other = NS(
        r=b, p=p, link=link, units=[dict(document=digest(book.tl.docs[b.key])), unit]
    )
    pool.pool = {"f": [other]}
    row = NS(r=a, p=p)
    assert pool.find(row, link, [unit]) == other.units
    assert not pool.find(row, NS(units=("wrong",)), [unit])
    assert not pool.find(row, link, [dict(unit, hash="changed")])
    book.tl.docs[b.key]["summary"] = "updated"
    assert not pool.find(row, link, [unit])


def test_mixed():
    with pytest.raises(ValueError):
        restore(linked(TEXT)[0], linked(TEXT)[1], {})


def test_roles():
    idx = bridge(TEXT)
    assert trials(idx, "검사 甲은 서류를 제출해야 한다.") == [True]
    assert trials(idx, "검사 乙은 서류를 제출할 의무가 없다.") == [False]
    assert not trials(idx, "피고인 乙은 서류를 제출해야 한다.")
    assert not bind_roles("검사甲은피고인甲에게")
    assert not bind_roles("검사甲은검사乙에게")
    assert not bind_roles("검사甲은乙에게")


@pytest.mark.parametrize(
    "change", ["피고인", "변경", "법원", "도달하기까지는", "심판사건", "해야 한다"]
)
def test_member(change):
    idx = bridge()
    assert trials(idx, SINGLE) == [True]
    assert not trials(idx, SINGLE.replace(change, "별개"))
    assert not trials(idx, SINGLE.replace("해야 한다", "할 수 없다"))
    assert not trials(idx, SINGLE.replace("해야 한다", "할 의무가 없다"))
    assert not trials(idx, SINGLE, context="다른 사건")
    assert not trials(idx, SINGLE, goal="신청")
    assert not trials(idx, SINGLE, hold="review")


@pytest.mark.parametrize("flag", ["transition", "caution", "items"])
def test_veto(flag):
    assert not trials(bridge(**{flag: True}), SINGLE)


def test_provenance():
    idx = bridge()
    idx.laws["rules"][0].rows["42.1"]["text"] += " 변경"
    with pytest.raises(ValueError):
        trials(idx, SINGLE)
    with pytest.raises(ValueError):
        idx.bridge(Query(SINGLE, "2015-01-01"))
    with pytest.raises(ValueError):
        idx.bridge(Query("", DAY))


def test_qualification():
    text = "신청이 있는 경우에만 " + TEXT
    idx = bridge(text)
    assert trials(idx, text) == [True]
    assert not trials(idx, TEXT)
    assert not trials(idx, text.replace("하여야 한다", "할 의무가 없다"))
    assert not trials(idx, text.replace("경우에만", "경우에는"))
    assert not trials(idx, "다만 " + text)
    assert not template(Query("「" + text, DAY))[0]


def test_conflict_and_order():
    other = TEXT.replace("하여야 한다", "할 의무가 없다")
    a, b = bridge(TEXT, other), bridge(TEXT, other, rev=True)
    assert a.manifest == b.manifest and run.controls(a) == run.controls(b)
    assert a.bridge(Query(TEXT, DAY))[1] == "conflict"
    assert sorted(trials(a, TEXT)) == [False, True]


def test_unregistered(tmp_path, monkeypatch):
    path = tmp_path / "mock"
    path.write_text("{}")
    (tmp_path / "lock328").write_text("{}")
    monkeypatch.setattr(score, "LOCK", path)
    with pytest.raises((KeyError, ValueError)):
        score.validate(tmp_path, tmp_path)


@pytest.mark.parametrize("block", ["", "transition", "caution", "future"])
def test_restore_only_with_continuous_record(block):
    ref = "형사소송법 제100조 제1항 제1호"
    sentence = ref + "에 따라 검사는 가상문서를 지정된 기관에 제출할 수 있다."
    doc = dict(
        ref="2015도100",
        day="2015-03-02",
        kind="판결",
        body="【이 유】\n" + sentence,
        articles=ref,
        issue="",
        summary=sentence,
        refs="",
    )
    text = "다음 각 호의 가상 규정. 1. 서면 제출. 다만 별도 예외가 있다. 2. 구술 요구."
    history = [
        dict(
            id="first",
            day="2010-01-01",
            rows={"cpa.100.1": dict(text=text, caution=False)},
        )
    ]
    source = run.Index(
        run.core.Book(run.core.Timeline({"p10000": doc}, DAY, [], {}), history)
    )
    base = run.Linked(source, run.Aligned(source), {})
    start = "2021-01-01" if block == "future" else "2010-01-01"
    row = dict(text=text, transition=block == "transition", caution=block == "caution")
    laws = expand({}, [Edition("cpa", start, "first", {"100.1": row})], DAY)
    restored, hits = restore(source, base, laws)
    idx = Bridge(base, restored, laws)
    q = Query(sentence, DAY)
    assert not base.prove(q)[0]
    assert hits["linked"]["accepted"] == int(not block)
    assert restored.status["accepted"] - base.status["accepted"] == int(not block)
    paths, _ = idx.prove(q)
    assert bool(paths) == (not block)
    if paths:
        assert paths[0]["truth"] and paths[0]["trace"][1]["history"]
        doc["refs"] = "changed"
        with pytest.raises(ValueError):
            idx.prove(q)


def test_no_answer_access_on_wrong_code(tmp_path, monkeypatch):
    monkeypatch.setattr(score, "key_marks", lambda *_: pytest.fail("opened answers"))
    monkeypatch.setattr(score, "code", lambda: "different")
    (tmp_path / "lock328").write_bytes(run.LOCK.read_bytes())
    with pytest.raises(ValueError, match="unregistered"):
        score.score(tmp_path, tmp_path, tmp_path)
