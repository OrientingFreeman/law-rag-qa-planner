import pytest
from law_rag.reasoning.exam_failures import signals, relevance
from tools.prepare_reasoning import extract


def test_no_key_leakage_and_complete_paper():
    html = (
        '<section class="card" id="q1"><h2>제목</h2><div class="qt">문제?</div><ol class="qc">'
        + "".join(
            f'<li class="ok"><span class="m">{m}</span><span>선지{i}</span></li>'
            for i, m in enumerate("①②③④")
        )
        + "</ol>"
    )
    assert extract(html.encode(), 1) == extract(html.replace('class="ok"', "").encode(), 1)
    with pytest.raises(ValueError):
        extract(html.encode(), 2)
    with pytest.raises(ValueError):
        extract(html.replace("선지2", "정답 2").encode(), 1)


def test_unreviewed_is_not_relevant():
    assert relevance([None])["precision"] is None
    assert relevance([None, 2, 1, 0])["precision"] == 1 / 3
    r = dict(choice=2, base=1, kind="group", checks=[dict(source=None, state="UNKNOWN")])
    assert "routing_regression" in signals(r, 1)
    assert not signals(r, 2)
