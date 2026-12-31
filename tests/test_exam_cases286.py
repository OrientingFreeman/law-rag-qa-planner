import pytest
from law_rag.reasoning.cases286_events import moment, observe, event


def test_time_and_roles():
    assert moment("2017.2.하순경").precision == "하순"
    assert moment("2020년2월29일").day == 29
    assert observe("甲이 2019. 2. 29. 강취") is None
    s = "丙이 2016. 2. 하순경 丙의 승용차 안에서 丁에게 필로폰 약 0.7g을 교부하였다"
    assert event(s).actor == "丙" and event(s).other == "丁"
    assert event(s.replace("丁", "丙")) is None
    assert event(s + "고 진술하였다") is None
