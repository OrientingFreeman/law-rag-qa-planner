import pytest
from law_rag.reasoning.rule_frame import frame
from law_rag.reasoning.rebuttal_search import Passage
from law_rag.reasoning.rule_sources import inventory, extract, digest, locate, standard
from law_rag.reasoning.rule_graph import Authorities
from law_rag.reasoning.rule_logic import Term, guard, parse
from dataclasses import replace
from law_rag.reasoning.rule_registry import Registry, challenge
from law_rag.reasoning.exam_independent import truth


def statute(text, key="cpa.1.1", issued="2020-01-01"):
    return Passage(key, text, "edition", "1", issued, "statute", "checked")


def test_slots_keep_qualifiers_and_missing_polarity():
    u = statute("허가가 없는 경우에는 검사는 3일 이내에 서류를 제출할 수 없다. 다만, 예외가 있다.")
    f = frame(u.text, u)
    assert f.subject == ("검사",) and "서류" in f.object and "제출" in f.action
    assert f.time and f.authority and f.requirement[0][1] and f.exception
    assert f.polarity is False and f.modality == "금지" and f.effect.startswith("검사")
    assert frame("판결문").polarity is None
    assert f.fingerprint() != frame(u.text).fingerprint()
    with pytest.raises(ValueError):
        frame(u.text[:-1], u)


def opinion():
    return dict(
        전문="【주 문】상고를 기각한다. 【이 유】원심은 이 사건의 신청은 이유가 없다고 판단하였다. 기록에 의하면 이 사건에는 다음 사실관계가 있다. 반대의견 다만 신청은 가능하다.",
        판결요지="",
        판시사항="",
        법원명="대법원",
        판례정보일련번호=1,
        선고일자=20191212,
        사건번호="19도1",
    )


def test_voice_and_order_are_only_diagnostic():
    row = opinion()
    cases = {"p1.1": dict(source="p1", day="2019-12-12", ref="19도1", certificate=None)}
    result = inventory([row], cases)
    assert {"order", "lower_reference", "facts", "dissent"} <= result["counts"].keys()
    assert not result["anchors"]
    for part in result["documents"]["p1"]["parts"]:
        assert digest(row["전문"][part["start"] : part["end"]]) == part["hash"]
    with pytest.raises(ValueError):
        inventory([], cases)


def test_tampered_holding_span():
    row = opinion()
    text = "신청이 있는 경우에는 법원은 심문을 할 수 있다."
    row.update(전문="【이유】" + text, 판결요지=text)
    doc = extract(row)
    s = standard(text)
    cert = dict(
        reason=[0, len(s)],
        holding=[0, len(s)],
        fragment=s,
        located=digest(s),
        body=doc["full"],
        summary=doc["summary"],
        title=doc["issue"],
    )
    assert locate(row, doc, cert)["binding"] == digest(cert)
    cert["reason"][0] = 1
    with pytest.raises(ValueError):
        locate(row, doc, cert)


def editions(*texts):
    return {
        str(i): dict(
            law="001671",
            day=f"202{i}-01-01",
            id=str(i),
            rows={"cpa.1.1": dict(text=t, items=[], caution=False)},
        )
        for i, t in enumerate(texts)
    }


def test_annotation_is_auditable_and_never_votes():
    graph = Authorities("2021-12-01", editions("가", "나", "다"), {}, {}, {})
    key = "cpa.1.1"
    row = dict(
        source="book",
        page=42,
        passage="hash",
        kind="textbook",
        position=["통설", "소수설", "precedent"],
        status="conflict_review",
        targets=[key],
    )
    graph.annotate([row], "2020-02-01")
    edge = graph.annotations[key][0]
    assert edge["status"] == "changed" and not edge["binding"] and len(edge["positions"]) == 3
    assert graph.units[key].text == "나" and graph.authorized(key)
    assert len(graph.history[key]) == 2 and graph.fingerprint()
    with pytest.raises(ValueError):
        graph.annotate([row], "2022-01-01")


def test_edition_shift_and_changed_precedent():
    text = "형사소송법 제1조 제1항에 따라 검사는 신청할 수 있다."
    k = "p1.1"
    cert = dict(
        kind="whole",
        unit=k,
        ref="1도1",
        day="2020-03-01",
        source=digest(text),
        fragment=standard(text),
        located="hash",
    )
    cases = {k: dict(day=cert["day"], ref=cert["ref"], body=text, source="p1", certificate=cert)}
    inv = dict(anchors={k: dict(binding=digest(cert))})
    laws = editions("가", "나")
    assert Authorities("2020-04-01", laws, cases, {}, inv).authorized(k)
    assert not Authorities("2021-04-01", laws, cases, {}, inv).authorized(k)
    assert k not in Authorities("2021-04-01", laws, cases, {"1도1": "2021-01-01"}, inv).units
    with pytest.raises(ValueError):
        Authorities("2020-04-01", laws, cases, {}, dict(anchors={}))


def test_kleene_logic_and_opaque_scope():
    both = guard("허가가 있고 동의가 없는")
    either = guard("신청이 있거나 동의가 있는")
    assert both.evaluate({"허가": False}) is False
    assert both.evaluate({"허가": True}) is None
    assert both.evaluate({"허가": True, "동의": False}) is True
    assert either.evaluate({"동의": True}) is True
    assert either.evaluate({"동의": False}) is None
    assert Term("and", (both, either)).evaluate({"동의": False, "허가": True, "신청": True})
    assert guard("법원이 허가한").evaluate({"허가": True}) is None
    with pytest.raises(ValueError):
        guard("신청이 있고 허가가 있거나 동의가 있는")
    with pytest.raises(ValueError):
        both.evaluate({"동의": "false"})


def test_necessary_never_implies_permission():
    necessary = parse("동의가 있는 경우에만 검사는 서류를 제출할 수 있다.")
    sufficient = parse("동의가 있는 경우에는 검사는 서류를 제출할 수 있다.")
    assert [necessary.apply({"동의": v}) for v in (True, False, None)] == [None, "금지", None]
    assert [sufficient.apply({"동의": v}) for v in (True, False, None)] == ["허용", None, None]


def test_proviso_and_reexception():
    text = "검사는 서류를 제출해야 한다. 다만, 동의가 없는 경우에는 그러하지 아니하다."
    rule = parse(text + " 다만, 명령이 있는 경우에는 검사는 서류를 제출해야 한다.")
    assert rule.apply({}) is None
    assert rule.apply({"동의": True}) == "의무"
    assert rule.apply({"동의": False}) is None
    assert rule.apply({"동의": False, "명령": False}) == "의무없음"
    assert rule.apply({"동의": False, "명령": True}) == "의무"
    with pytest.raises(ValueError):
        parse(text + " 다만, 명령이 있는 경우에는 법원은 서류를 제출해야 한다.")


def registry(*texts):
    laws = editions("placeholder")
    laws["0"]["rows"] = {
        f"cpa.1.{i}": dict(text=t, items=[], caution=False) for i, t in enumerate(texts, 1)
    }
    return Registry(Authorities("2020-02-01", laws, {}, {}, {}))


DUTY = "법원은 신청이 있는 경우에는 서류를 교부해야 한다."
ALLOW = "검사는 서류를 제출할 수 있다."
DENY = "검사는 서류를 제출할 수 없다."


def test_full_scope_and_boundaries():
    r = registry(DUTY)
    assert r.proofs(DUTY.replace("법원은", "법원이"))[0]["truth"]
    assert r.proofs(DUTY.replace("해야 한다", "할 수 없다"))[0]["truth"] is False
    for a, b in [
        ("법원", "검사"),
        ("신청이 있는 경우에는 ", ""),
        ("있는", "없는"),
        ("서류", "자료"),
        ("경우에는", "경우에만"),
    ]:
        assert not r.proofs(DUTY.replace(a, b))
    assert not r.proofs("법원은 항상 서류를 교부해야 한다.")
    loc = "법원은 관할구역에 주소 있는 자에게 서류를 교부해야 한다."
    assert registry(loc).proofs(loc.replace("주소 ", "주소가 "))
    assert not registry(loc).proofs(loc.replace("주소 ", "주소가 없는 "))


def test_changed_origin_rejected_and_conflicts_quarantined():
    r = registry(ALLOW)
    c = next(iter(r.active.values()))
    with pytest.raises(ValueError):
        r.verify(replace(c, slots="wrong"))
    with pytest.raises(ValueError):
        r.verify(replace(c, rule=parse(DENY)))
    r.graph.units[c.key] = replace(r.graph.units[c.key], text=DENY)
    with pytest.raises(ValueError):
        r.proofs(ALLOW)
    conflict = registry(ALLOW, "허가가 없는 경우에는 " + DENY)
    assert len(conflict.conflicts) == 1
    assert not conflict.active and not conflict.proofs(ALLOW)
    exclusive = registry("허가가 있는 경우에는 " + ALLOW, "허가가 없는 경우에는 " + DENY)
    assert len(exclusive.active) == 2 and not exclusive.conflicts
    assert not exclusive.proofs(ALLOW)


def test_no_deleting_exception_and_no_dead_nested_guard():
    text = ALLOW + " 다만, 동의가 없는 경우에는 " + DENY
    r = registry(text)
    assert r.proofs(text) and not r.proofs(ALLOW)
    unreachable = text + " 다만, 동의가 있는 경우에는 " + ALLOW
    assert not registry(unreachable).active
    with pytest.raises(ValueError):
        challenge(parse(unreachable))


def test_review_and_proposal_cannot_be_bypassed():
    r = registry(ALLOW)
    check = dict(claim="key", state="UNKNOWN", proofs=[], review=False)
    audit = dict(blocked=False, proposal=None, claim_id="key", text_hash=digest(ALLOW))
    assert truth(r.extend(ALLOW, check, audit)) is True
    for kwargs in [dict(blocked=True), dict(proposal=True)]:
        assert r.extend(ALLOW, check, dict(audit, **kwargs)) == check
    assert not r.extend(ALLOW, dict(check, review=True), audit)["proofs"]
    with pytest.raises(ValueError):
        r.extend(DENY, check, audit)
    old = dict(check, state="FALSE", proofs=[dict(truth=False)])
    merged = r.extend(ALLOW, old, audit)
    assert merged["state"] == "CONFLICT" and merged["review"]


def test_unknown_cited_article_blocks_new_rule():
    text = "형사소송법 제999조에 따라 검사는 서류를 제출할 수 있다."
    k = "p2.1"
    cert = dict(
        kind="whole",
        unit=k,
        ref="2도1",
        day="2020-03-01",
        source=digest(text),
        fragment=standard(text),
        located="hash",
    )
    cases = {k: dict(day=cert["day"], ref=cert["ref"], body=text, source="p2", certificate=cert)}
    graph = Authorities(
        "2020-04-01", editions(ALLOW), cases, {}, dict(anchors={k: dict(binding=digest(cert))})
    )
    assert not graph.authorized(k) and k not in Registry(graph).active


def test_registered_duty_exception_and_snapshot():
    t = "검사는 서류를 제출해야 한다. 다만, 동의가 없는 경우에는 그러하지 아니하다."
    r = registry(t)
    assert r.proofs(t) and not r.proofs("검사는 서류를 제출해야 한다.")
    assert digest(r.snapshot()) == r.summary()["manifest"]
    assert guard("동의") != guard("동의가 있는")


def test_missing_proposition_blocks_selection():
    from types import SimpleNamespace
    from law_rag.reasoning.exam_all_claims import complete

    layout = SimpleNamespace(
        labels=("a", "b", "c", "d"),
        kind="single",
        claims=[ALLOW] * 4,
        patterns=[tuple(i == j for i in range(4)) for j in range(4)],
    )
    r = registry(ALLOW)
    checks = [
        dict(
            label=label,
            state="TRUE" if i == 0 else "FALSE",
            review=False,
            proofs=r.proofs(ALLOW if i == 0 else DENY),
        )
        for i, label in enumerate(layout.labels)
    ]
    assert complete(layout, checks) == 1
    checks[-1].update(state="UNKNOWN", proofs=[])
    assert complete(layout, checks) is None


def test_grading_requires_registration(tmp_path, monkeypatch):
    from tools import score_rules186 as scorer

    def forbidden(*args):
        pytest.fail("opened keys")

    monkeypatch.setattr(scorer, "labels", forbidden)
    (tmp_path / "lock186").write_text("{}", encoding="utf8")
    with pytest.raises(ValueError, match="unregistered"):
        scorer.score(tmp_path, tmp_path)


def test_published_results_are_bound_to_implementation():
    from tools.run_rules186 import LOCK, DATA, code, read, prior

    lock = read(LOCK)
    scores = read(DATA / "exam_rules186_scores.json")
    assert lock["code"] == code() and digest(lock) == scores["lock"]
    assert set(lock["predictions"]) == set(map(str, prior.YEARS)) == {"2019", "2020"}
    for year, registry in scores["registries"].items():
        assert registry["registered"] == sum(registry["sources"].values())
        assert scores["rules"]["years"][year]["sources"] == registry["registered"] + sum(
            registry["rejected"].values()
        )
    assert (
        scores["rules"]["overall"]["confirmed"]
        == scores["baseline"]["overall"]["confirmed"] + scores["added"]
    )
    assert scores["lost_or_changed"] == 0
