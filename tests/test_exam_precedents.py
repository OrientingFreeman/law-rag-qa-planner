"""No network. The fixture exercises the same section layout as official cases."""

from copy import deepcopy
import json
import pytest
from law_rag.reasoning import exam_precedent_sources as sources
from law_rag.reasoning import exam_precedents as cases
from law_rag.reasoning.exam_sources import MAX_BYTES, manifest
from tools import prepare_exam_precedents as importer
from tools.evaluate_choices import probe
from law_rag.reasoning.exam_authorities import AuthorityIndex

TITLE = "모의심사에서 피의자에게 서류열람권이 인정되는지 여부(적극)"
CLAIM = "모의심사에서 피의자에게 서류열람권이 인정된다."
NEG = "모의심사에서 피의자에게 서류열람권이 인정되지 않는다."
HTML = f"""
<input id="precSeq" value="91000"><input id="precNo" value="2019도44">
<input id="precYd" value="20200403">
<span>[대법원 2020. 4. 3. 선고 2019도44 판결]</span>
<h4 id="sa-91000"></h4><p class="pty4">[1] {TITLE}<br/>[2] 신고의 방식</p>
<h4 id="yo-91000"></h4><p class="pty4">[1] 모의심사에서 피의자에게 서류열람권이 인정된다.<br/>[2] 신청한 경우에는 신고한다. 다만 특별한 사정이 있으면 제외한다.</p>
<h4 id="conPrec-91000"></h4><p class="pty4">대법원 98도1 판결(공1998, 23)(변경), 대법원 99모2 결정</p>
<h4 id="jun-91000"></h4><h5>【피 고 인】</h5><p class="pty4_dep1">가상인물</p>
<h5>【주 문】</h5><p class="pty4_dep1">원심판결을 파기한다.</p>
<h5>【이 유】</h5><p class="pty4_dep1">기록에 의하면 아래와 같은 사실을 알 수 있다.<br/>
가) 피의자는 야간에 녹색 가방을 보관소에 맡겼다.<br/>
나) 경찰관은 다음날 아침 가방을 돌려주었다.<br/>
2) 원심은 위와 같은 사실을 인정하여 청구를 받아들였다.<br/>
기록에 의하면 위 판단에는 잘못이 없다.<br/>
공소사실의 요지는 기록에 의하면 범행을 하였다는 것이다.<br/>
대법원 99모2 결정 참조.<br/>대법관의 반대의견<br/>기록에 의하면 다른 견해를 인정할 수 있다.</p>
"""


def doc():
    return sources.extract("p91000", HTML.encode())


def test_extract():
    d = doc()
    assert "가상인물" not in str(d)
    assert d["rows"]["1"]["title"] == TITLE
    assert d["rows"]["1"]["rule"]["stance"] == "적극"
    row = d["rows"]["2"]
    first, second = row["rule"]["clauses"]
    assert first["condition"]["text"] == "신청한 경우에는"
    for s in [first["condition"], first["conclusion"], *second["qualifications"]]:
        assert row["text"][s["start"] : s["end"]] == s["text"]
    assert [(f["paragraph"], f["kind"]) for f in d["facts"]] == [
        (2, "record"),
        (3, "record"),
        (4, "lower_court"),
    ]
    assert [(e["docket"], e["change_review"]) for e in d["citations"]] == [
        ("98도1", True),
        ("99모2", False),
    ]
    assert sources.summary({"p91000": d})["frontier"] == 2


@pytest.mark.parametrize(
    "old,new",
    [
        ("20200403", "20200404"),
        ("2019도44", "2018도44"),
        ("sa-91000", "sa-91001"),
        ("【이 유】", "【주문】"),
        ("[2] 신고", "[3] 신고"),
        ("대법원", "지방법원"),
    ],
)
def test_reject(old, new):
    with pytest.raises(ValueError):
        sources.extract("p91000", HTML.replace(old, new, 1).encode())


def test_integrity(tmp_path, monkeypatch):
    cache = tmp_path / "cache.json"
    path = tmp_path / "p91000.html"
    path.write_text(HTML)
    d = doc()
    specs = {d["id"]: sources.spec(d)}
    monkeypatch.setattr(importer, "catalog", lambda: specs)
    monkeypatch.setattr(sources, "catalog", lambda: specs)
    assert importer.prepare(cache, tmp_path) == importer.prepare(cache)
    before = cache.read_bytes()
    path.write_text(HTML.replace("녹색", "검은"))
    with pytest.raises(ValueError):
        importer.prepare(cache, tmp_path)
    assert cache.read_bytes() == before
    for rows in ([], [d, d], [dict(d, facts=[])]):
        cache.write_text(json.dumps(dict(schema=sources.SCHEMA, cases=rows)))
        with pytest.raises(ValueError):
            sources.load_cases(cache)
    with pytest.raises(ValueError):
        sources.extract("p91000", b"x" * (MAX_BYTES + 1))


def test_resume(tmp_path, monkeypatch):
    specs = {"p91000": sources.spec(doc())}
    monkeypatch.setattr(importer, "catalog", lambda: specs)
    monkeypatch.setattr(sources, "catalog", lambda: specs)
    cache = tmp_path / "test.json"
    checkpoint = tmp_path / "test.json.partial"
    checkpoint.mkdir()
    (checkpoint / "p91000.json").write_text(json.dumps(doc()))
    monkeypatch.setattr(importer, "fetch", lambda *a: pytest.fail("already cached"))
    assert importer.prepare(cache, download=True)["cases"] == 1
    assert not checkpoint.exists()
    assert importer.prepare(cache, download=True)["cases"] == 1


def frame():
    return dict(
        hold="no_rule",
        authority={"reason": "no_evidence"},
        alignment={"reason": "unresolved"},
        diagnosis={},
    )


@pytest.fixture
def index(monkeypatch):
    monkeypatch.setattr(cases, "REVIEWED", {"p91000.1": "2019도44"})
    return cases.PrecedentIndex({"p91000": doc()}, 2026)


def test_search(index):
    hit = index.search("야간에 녹색 가방을 보관소에 맡겼다.")[0]
    assert hit["case_fact"]["paragraph"] == 2
    assert hit["url"].endswith("precSeq=91000")
    out = index.search(CLAIM, detail=False)
    assert TITLE not in str(out) and "녹색" not in str(out)
    assert out[0]["id"] == "p91000.1"
    assert not cases.PrecedentIndex(index.docs, 2019).search(CLAIM)


@pytest.mark.parametrize("claim,truth", [(CLAIM, True), (NEG, False)])
def test_exact(index, claim, truth):
    f = frame()
    assert index.review(claim, f, [])[0]["truth"] is truth
    assert f["precedent"]["proofs"] == ["p91000.1"]
    assert not index.review(claim, frame(), [], passage="다른 기록")
    assert not index.review(claim, dict(frame(), hold="compound_review"), [])
    assert not index.review(claim, dict(frame(), llm={"reason": "force_conflict"}), [])
    assert not index.review(claim.replace("피의자", "피고인"), frame(), [])
    assert not index.review("항상 " + claim, frame(), [])
    assert not index.review("모의심사에서 " + claim, frame(), [])
    assert not index.review(claim.replace("모의심사에서 ", ""), frame(), [])
    prior = [{"truth": not truth}]
    assert index.review(claim, frame(), prior) is prior


@pytest.mark.parametrize(
    "year,change,reason",
    [
        (2020, None, "date_review"),
        (None, None, "protected_hold"),
        (2026, "cite", "change_review"),
        (2026, "oppose", "conflict"),
        (2026, "opinion", "scope_review"),
    ],
)
def test_holds(index, year, change, reason):
    docs = deepcopy(index.docs)
    other = dict(doc(), id="p92000", docket="2021도5", day="2022-02-02")
    if change == "cite":
        other["citations"].append(dict(docket="2019도44", change_review=True))
    if change == "oppose":
        other["rows"]["1"]["rule"]["stance"] = "소극"
    if change == "opinion":
        docs["p91000"]["rows"]["1"]["rule"]["separate_opinion"] = True
    docs["p92000"] = other
    f = frame()
    assert not cases.PrecedentIndex(docs, year).review(CLAIM, f, [])
    assert f["precedent"]["reason"] == reason


def test_unreviewed():
    bank = cases.PrecedentIndex({"p91000": doc()}, 2026)
    assert not bank.review(CLAIM, frame(), [])
    assert bank.search(CLAIM)[0]["status"] == "unreviewed"


def test_catalog():
    specs = sources.catalog()
    assert len(specs) >= 250
    assert len(set(d["docket"] for d in specs.values())) == len(specs)
    assert all(k in specs for k in manifest() if k.startswith("p"))
    assert all(specs[k.split(".")[0]]["docket"] == v for k, v in cases.REVIEWED.items())


def test_probe(index):
    rows = [
        [
            "옳은 것은?",
            CLAIM,
            NEG,
            "검사는 정해진 심사절차에 출석한다.",
            "신청인에게 결정서를 보낸다.",
        ]
    ]
    with pytest.raises(ValueError):
        probe(rows, 2025, bank=AuthorityIndex({}, 2025), precedents=index)
    out = probe(rows, 2026, bank=AuthorityIndex({}, 2026), precedents=index, authority_trace=True)
    assert out["precedents"]["resolved"] == 2 and out["discovery"]["resolved"] == 0
    assert "녹색" not in str(out) and "모의심사" not in str(out)
    assert not out["answered"]


def test_legacy_pairs():
    row = dict(
        title="가. 절차 나. 방식 다. 예외",
        text="가. 먼저 신청한다. 나. 기록한다. 다. 단서도 참조한다.",
    )
    pairs = sources.pair_legacy({"1": row})
    assert pairs["2"] == dict(label="나", title="방식", text="기록한다.")
    mixed = sources.pair_legacy({"1": dict(row, title="가. 절차 나. 방식(소극)")})
    assert mixed["1"]["unpaired_group"]
    assert sources.rule(mixed["1"])["stance"] is None


def test_frontier(tmp_path, monkeypatch):
    from tools import discover_exam_precedents as discovery

    monkeypatch.setattr(discovery, "load", lambda p: {})
    monkeypatch.setattr(discovery, "load_cases", lambda p: {"p91000": doc()})
    result = discovery.discover(None, tmp_path, precedents=tmp_path / "cases")
    assert result["remaining"] == ["98도1", "99모2"]
    assert result["attempts"] == 0 and not list(tmp_path.iterdir())


def test_knowledge(index):
    assert index.knowledge()["issues"] == 2
    case = index.knowledge("2019도44")["matches"][0]
    f = case["facts"][0]
    assert f["mentions"]["times"][0]["text"] == "야간"
    assert f["mentions"]["participants"][0]["text"] == "피의자는"
    assert index.knowledge("p91000.1")["matches"] == [case]
    assert index.knowledge("2019도445")["matches"] == []


def test_no_alternative_import(tmp_path):
    with pytest.raises(ValueError):
        importer.prepare(tmp_path / "cache", tmp_path, download=True)
