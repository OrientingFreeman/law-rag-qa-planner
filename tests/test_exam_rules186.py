import pytest

from law_rag.reasoning.rule_frame import frame
from law_rag.reasoning.rebuttal_search import Passage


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


from law_rag.reasoning.rule_sources import inventory, segments, extract, digest, locate, standard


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
