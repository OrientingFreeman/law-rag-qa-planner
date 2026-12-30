from dataclasses import replace
from types import SimpleNamespace
import pytest

from law_rag.reasoning.exam_authorities import Unit
from law_rag.reasoning.exam_fact_bindings import apply_condition, extract


def law(text, key="cpa.1.1", day="2018-01-01", source="l1", status="new"):
    return Unit(key, key, "", text, source, day, status)


def test_require_every_fact_and_match_effect():
    u = law("피고인이 성년이며 신청이 있는 경우에는 법원은 결정을 통지해야 한다.")
    yes = "법원은 결정을 통지해야 한다."
    f = extract("피고인이 성년이다. 신청이 있다.")
    assert apply_condition(u, f, yes)["truth"]
    assert len(apply_condition(u, f, yes)["facts"]) == 2
    assert not apply_condition(u, f, "검사는 결정을 통지해야 한다.")
    assert not apply_condition(u, extract("피고인이 성년이다."), yes)
    assert apply_condition(u, f, "법원은 결정을 통지할 수 없다.")["truth"] is False


@pytest.mark.parametrize(
    "text",
    [
        "신청이 있다고 주장한다.",
        "신청이 있다. 신청이 없다.",
        "신청이 없다.",
        "신청이 있다면 어떠한가?",
        "신청이 있거나 동의한다.",
    ],
)
def test_disputed_or_missing_facts_never_complete_a_guard(text):
    assert extract(text).test("신청이있다") is not True
