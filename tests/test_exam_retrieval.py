import json
from types import SimpleNamespace
from law_rag.reasoning.exam_authorities import Unit
from law_rag.reasoning.exam_live_grounding import Grounding
from tools.audit_retrieval import audit


def source(key, text, day="2019-01-01"):
    return Unit(key, key, "", text, "p12345", day, "precedent_review")


def engine(*units):
    return SimpleNamespace(day="2020-09-26", sources={u.key: u for u in units})


def test_diagnose_preserves_plan_and_hides_text():
    s = "긴 문장을 대조하기 위한 합성 시험 문구를 여기에 기록한다"
    g = Grounding(engine(source("a", s), source("b", "가나다라마바사아자차" * 40)))
    row = ["질문?", s, "짧다", "가나다라마바사아자차" * 3, "일치하지않는주제" * 5]
    report = audit(dict(rows=[row], year=2020, overlaps=[]), g)
    assert report["miss_reasons"] == {"short": 1, "long_unit": 1, "no_overlap": 1}
    assert report["records"][0]["hits"] == g.search(row)
    assert s not in json.dumps(report, ensure_ascii=False)


def test_expansion_is_disjoint_and_requires_complete_verified_cache(tmp_path):
    import pytest
    from law_rag.reasoning.exam_precedent_sources import case_specs, load_cases, SCHEMA

    assert len(case_specs(expansion=True)) == 103
    with pytest.raises(ValueError):
        case_specs(expansion=True, supplement=True)
    f = tmp_path / "extra"
    f.write_text(json.dumps(dict(schema=SCHEMA, cases=[])))
    with pytest.raises(ValueError, match="incomplete"):
        load_cases(f, expansion=True)
    f.write_text(
        json.dumps(
            dict(schema=SCHEMA, cases=[dict(id="p102365", day="1986-10-28", docket="84도693")])
        )
    )
    with pytest.raises(ValueError, match="changed"):
        load_cases(f, expansion=True)


def test_concept_search_preserves_opposites_but_excludes_unsafe_units():
    from law_rag.reasoning.exam_retrieval import ConceptGrounding

    body = "검사가 공소를 제기할 수 있다."
    g = ConceptGrounding(
        engine(source("a", body), source("b", body, "2020-09-27"), source("c", body + " 별개의견"))
    )
    row = ["공소제기?", "검사가 기소할 수 없다.", "무관", "보류", "기타"]
    assert [x["id"] for x in g.search(row)] == ["a"]
    assert "truth" not in g.search(row)[0]
    assert not g.search(["기타?"] + ["새로운 내용"] * 4)
