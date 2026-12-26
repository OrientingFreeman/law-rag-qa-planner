"""No network or model required. Synthetic pages exercise the complete trust boundary."""

import json

import pytest

from law_rag.reasoning import exam_sources as sources
from law_rag.reasoning.exam_authorities import AuthorityIndex, authority_index, compare_registry

from tools import discover_exam_precedents as discovery, prepare_exam_authorities as prepare
from tools.evaluate_choices import main, probe
from tools.exam_holdout import parse_paper

YES = "법원은 심사기록을 보존하여야 한다."
NO = "법원은 심사기록을 보존하지 않아도 된다."


def law(key="l90001", day="20200101", body=YES):
    return f"""<input id="lsId" value="001671"><input id="lsiSeq" value="{key[1:]}">
    <input id="lsNm" value="형사소송법"><input id="efYd" value="{day}">
    <p class="pty1_p4"><input id="Y088800" name="joNoList"><label>제888조(기록)</label>
    ①{body}<span class="sfon">&lt;개정 2020. 1. 1.&gt;</span></p>
    <p class="pty1_de2_1">② 다음 각 호의 경우에는 기록을 폐기할 수 있다.</p>
    <p class="pty1_de2h">1. 보존기간이 끝난 경우</p>
    <p class="pty1_de2h">2. 폐기가 허가된 경우</p>
    <p class="pty1_p4"><input id="Y088801" name="joNoList">제888조의1(구법) 삭제</p>
    <p class="pty3_dep1">부칙 본문</p>""".encode()


def court(seq="91001", docket="2017도3333"):
    return f"""<span>[대법원 2018. 3. 2. 선고 {docket} 판결]</span>
    <h4 id="sa-{seq}">【판시사항】</h4><p class="pty4">[1] 증거조사 방법 [2] 재심 청구</p>
    <h4 id="yo-{seq}">【판결요지】</h4><p class="pty4">[1] 증거조사는 허용된다.<br>[2] 재심 청구는 허용되지 않는다.</p>
    <h4 id="conPrec-{seq}">【참조판례】</h4><p class="pty4">대법원 2014도5678 판결</p>
    <h4 id="jun-{seq}">【전문】</h4><p class="pty4">자료에 포함하지 말 것</p>""".encode()


@pytest.fixture
def cache(tmp_path, monkeypatch):
    specs = {}
    for key, raw in [("l90001", law()), ("l90002", law("l90002", "20250101")), ("p91001", court())]:
        (tmp_path / (key + ".html")).write_bytes(raw)
        doc = sources.parse(key, raw)
        specs[key] = {"day": doc["day"], "digest": sources.fingerprint(doc)}
    monkeypatch.setattr(sources, "manifest", lambda: specs)
    monkeypatch.setattr(prepare, "manifest", lambda: specs)
    path = tmp_path / "bank.json"
    prepare.prepare(path, tmp_path)
    return path


def test_extract_preserves_items(cache):
    db = sources.load(cache)
    rows = db["l90001"]["rows"]
    assert rows["cpa.888.1"]["text"] == YES
    assert rows["cpa.888.2"]["items"] and "폐기가 허가" in rows["cpa.888.2"]["text"]
    assert len(rows) == 3
    idx = authority_index(cache, 2026)
    assert idx.summary()["paragraphs"] == 2
    assert idx.search("형사소송법 제888조 제2항")[0]["id"] == "cpa.888.2"
    assert idx.compare(rows["cpa.888.2"]["text"])[1] is None
    assert "cpa.888-1.0" not in idx.units


def test_judgments_only_for_discovery(cache):
    bank = authority_index(cache, 2026)
    result = bank.search("재심 청구", 1)[0]
    assert result["title"] == "재심 청구" and result["id"] == "p91001.2"
    assert result["reference"] == "2017도3333" and "포함하지" not in result["text"]
    assert bank.compare(result["text"])[1] is None
    assert not authority_index(cache, 2017).units
    assert sources.frontier(sources.load(cache)) == {"2014도5678": ["p91001"]}


@pytest.mark.parametrize(
    "key,body",
    [
        ("l90003", law()),
        ("p91003", court()),
        ("p91001", court().replace(b"[2]", b"[3]")),
        ("p91001", court().replace(b"yo-", b"zz-")),
    ],
)
def test_malformed(key, body):
    with pytest.raises(ValueError):
        sources.parse(key, body)


@pytest.mark.parametrize("mode", ["tamper", "missing", "extra", "repeat", "wrong_schema"])
def test_untrusted_cache(cache, mode):
    data = json.loads(cache.read_text())
    if mode == "tamper":
        data["sources"][0]["rows"]["cpa.888.1"]["text"] = NO
    if mode == "missing":
        data["sources"].pop(0)
    if mode == "extra":
        data["sources"][0]["id"] = "p88888"
    if mode == "repeat":
        data["sources"].append(data["sources"][0])
    if mode == "wrong_schema":
        data["schema"] = "untrusted"
    cache.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        sources.load(cache)


def test_atomic_and_offline(cache, monkeypatch):
    before = cache.read_bytes()
    monkeypatch.setattr(prepare, "fetch", lambda *_: pytest.fail("cache miss"))
    prepare.prepare(cache, download=True)
    assert cache.read_bytes() == before
    (cache.parent / "l90001.html").write_bytes(law(body=NO))
    with pytest.raises(ValueError):
        prepare.prepare(cache, cache.parent)
    assert cache.read_bytes() == before


def test_edition_hold(cache):
    docs = sources.load(cache)
    docs["l90002"]["rows"]["cpa.888.1"]["text"] = NO
    for year, claim in [(2022, YES), (2026, NO)]:
        index = AuthorityIndex(docs, year)
        assert index.compare(claim) == ("edition_review", None)
        assert index.search(claim)[0]["variants"]
    assert authority_index(cache, None).compare(YES) == ("date_review", None)


def test_notice_and_legacy_conflict():
    raw = law().replace(b"&lt;", "헌법불합치 &lt;".encode())
    doc = sources.parse("l90001", raw)
    assert AuthorityIndex({"l90001": doc}, 2026).compare(YES) == ("annotation_review", None)
    assert compare_registry("cpa.68.0", {"text": "법원은 피고인을 소환할 수 없다."}) == "conflict"
    assert compare_registry("cpa.68.0", {"text": "법원은 피고인을 소환할 수 있다."}) == "duplicate"


@pytest.mark.parametrize("text,reason", [(YES, "ambiguous"), (NO, "conflict")])
def test_collision(cache, text, reason):
    docs = sources.load(cache)
    for doc in docs.values():
        if "docket" not in doc:
            doc["rows"]["cpa.999.1"] = dict(title="중복", text=text, items=False)
    assert AuthorityIndex(docs, 2026).compare(YES) == (reason, None)


@pytest.mark.parametrize(
    "text,value",
    [
        (YES, True),
        (NO, False),
        (YES.replace("하여야", "해야"), True),
        (YES.replace("법원", "검사"), None),
        ("다만 " + YES, None),
        (YES + NO, None),
        ("청구가 있으면 " + YES, None),
        (YES.replace("보존", "파기"), None),
    ],
)
def test_truth_requires_complete_binding(cache, text, value):
    frame = {"hold": "no_rule"}
    hits = authority_index(cache, 2026).review(text, frame, [])
    assert (hits[0]["truth"] if hits else None) is value
    if hits:
        assert frame["method"] == "authority_binding"
        assert frame["authority"]["comparison"]["references"] == ["888"]
        assert frame["authority"]["comparison"]["review_required"]


def test_protect_context_and_vetoes(cache):
    idx = authority_index(cache, 2026)
    for frame in [
        {"hold": "fragment"},
        {"hold": "no_rule", "llm": {"reason": "force_conflict"}},
        {"hold": "nli_review"},
    ]:
        assert not idx.review(YES, frame, [])
    assert not idx.review(YES, {"hold": "no_rule"}, [], context="청구를 철회했다.")
    assert not idx.review(YES, {"hold": "no_rule"}, [], allow=False)
    frame = {}
    assert not idx.review(YES, frame, [dict(truth=False)])
    assert frame["hold"] == "authority_conflict"


def test_pending_is_never_law(cache, monkeypatch):
    folder = cache.parent / "pending"
    monkeypatch.setattr(discovery, "download", lambda _: court("91002", "2014도5678"))
    assert discovery.discover(cache, folder)["attempts"] == 0
    result = discovery.discover(cache, folder, 1)
    assert result["pending"]["2014도5678"]["cited_by"] == ["p91001"]
    assert discovery.discover(cache, folder, 1)["attempts"] == 0
    idx = authority_index(cache, 2026, folder)
    row = idx.search("2014도5678")[0]
    assert row["status"] == "pending_review" and row["cited_by"] == ["p91001"]
    assert idx.compare(row["text"])[1] is None
    with pytest.raises(ValueError):
        discovery.stage(folder, sources.load(cache), "2014도5678", court("91003", "2011도11"))


def test_probe_partial_projections(cache):
    rows = [["다음 중 옳은 것은?", YES, "문맥이 부족하다.", "근거가 없다.", "확인이 어렵다."]]
    result = probe(rows, 2026, bank=authority_index(cache, 2026))
    assert result["answered"] == 0 and result["statuses"] == {"incomplete_projection": 1}
    assert "authority_review" not in probe(rows, 2026)
    with pytest.raises(ValueError):
        probe(rows, 2026, bank=authority_index(cache, 2025))


@pytest.mark.parametrize("mode", ["analyze", "search", "knowledge"])
def test_cli(cache, mode, monkeypatch, capsys):
    argv = [mode] + ([YES] if mode != "knowledge" else [])
    monkeypatch.setattr("sys.argv", ["eval", *argv, "--year", "2026", "--authorities", str(cache)])
    main()
    out = json.loads(capsys.readouterr().out)
    if mode == "analyze":
        assert out["truth"] and out["proposition"]["authority"]["reason"] == "verified"
    elif mode == "search":
        assert out["authorities"][0]["id"] == "cpa.888.1" and out["candidates"]
    else:
        assert out["authorities"]["legacy"] == out["legacy"] and out["authorities"]["holdings"] == 2


def test_intro_boundaries():
    header = "2025년도 국가공무원 9급 공채 필기시험 형사소송법개론 책형 "
    text = (
        header
        + "1쪽\n형사소송법개론\n지문의 내용에 대해 학설의 대립 등 다툼이 있는 경우 판례에 의함\n"
        + header
        + "2쪽\n"
    )
    text += "".join(f"{n}. 옳은 것은? ① 가 ② 나 ③ 다 ④ 라\n" for n in range(1, 21))
    assert len(parse_paper(text, 2025)) == 20
    for s in [text.replace("2쪽", "3쪽"), text.replace("③ 다", "③ 위 ②의")]:
        with pytest.raises(ValueError):
            parse_paper(s, 2025)


def test_fact_roles_and_review_trace(cache):
    from law_rag.reasoning.exam_authorities import structure

    shape = structure("법원은 필요한 때에는 피고인을 소환할 수 있다.")
    assert (shape["actor"], shape["condition"], shape["action"]) == (
        "법원은",
        "필요한때에는",
        "피고인을소환",
    )
    assert (
        structure("증언을 거부하는 자는 거부사유를 소명하여야 한다.")["actor"]
        == "증언을거부하는자는"
    )
    rows = [["옳은 것은?", YES, "알 수 없는 사실", "추가 기록", "사례 내용"]]
    trace = probe(rows, 2026, bank=authority_index(cache, 2026), authority_trace=True)[
        "authority_trace"
    ]
    assert len(trace) == 4 and trace[0]["candidates"][0]["id"] == "cpa.888.1"
    assert YES not in json.dumps(trace, ensure_ascii=False)
    with pytest.raises(ValueError):
        probe(rows, 2026, authority_trace=True)
