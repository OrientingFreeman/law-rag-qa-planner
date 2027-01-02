import pytest
from tools import measure708 as study


def test_no_incomplete_baseline():
    with pytest.raises(ValueError):
        study.baseline([])


from law_rag.reasoning import structure708 as st


def test_order():
    assert st.route("주문과 같이 판결한다.") == "order"
    assert st.route("절차를 개시한다.") != "order"
