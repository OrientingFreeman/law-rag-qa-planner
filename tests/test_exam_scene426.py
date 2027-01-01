from dataclasses import replace
from types import SimpleNamespace as NS
import pytest

from law_rag.reasoning.cite310_laws import Edition
from law_rag.reasoning.compound_sources import Book
from law_rag.reasoning.gap390_retrieve import Sections
from law_rag.reasoning.integrated274_core import Query
from law_rag.reasoning.integrated274_proof import validate
from law_rag.reasoning.scene426_index import Reader, digest, graph
from law_rag.reasoning.scene426_people import mentions, canonical
from law_rag.reasoning.scene426_events import relations, consistency
from law_rag.reasoning.scene426_evidence import parse, barrier
from law_rag.reasoning.gen408_index import Union
from tools import run_scene426 as run, score_scene426 as grade

DAY = "2020-01-02"
THEN = "2010-01-01"
T = "피고인 戊가 위조신분증을 제시행사했다고 자백한 경우에, 해당 위조신분증이 제출된 경우에는 피고인의 그 자백에 대한 보강증거가 될 수 있다."
P = "자백에 대한 보강증거는 피고인의 임의적인 자백사실이 가공적인 것이 아니고 진실하다고 인정될 정도의 증거이면 직접증거이거나 간접증거이거나 보강증거능력이 있다 할 것이고, 반드시 그 증거만으로 객관적 구성요건에 해당하는 사실을 인정할 수 있는 정도의 것임을 요하는 것이 아니라 할 것"
A = "위조신분증을 제시행사한 사실을 자백하고 있고, 위 제시행사한 신분증이 현존한다면 그 자백이 임의성이 없는 것이 아닌 한 위 신분증은 피고인의 위 자백사실의 진실성을 인정할 간접증거가 된다고 보아야"
R = (
    P
    + "인 바, 원심판시와 같이 공판정에 이르기까지 피고인의 이 사건 "
    + A
    + " 함에도 불구하고 원심이 그 현존사실만으로는 위 제시하였다는 증거로 삼을 수 없다 하여 무죄를 선고한 것은 필경 보강증거의 법리를 오해한 것으로 보지 않을 수 없으므로 논지는 이유 있다"
)


def doc():
    return dict(
        ref="2010도17",
        kind="판결",
        refs="",
        day=THEN,
        articles="형사소송법 제310조",
        issue="위조 신분증의 현존이 동 신분증의 제시행사사실의 자백에 대한 보강증거능력 유무(적극)",
        summary=P + "이므로, 피고인이 " + A + " 한다.",
        body="【이 유】\n"
        + R
        + ".\n따라서 원심판결 중 무죄 부분을 파기환송하기로 주문과 같이 판결한다.",
    )


def fixture(*docs, changed=False):
    chain = [
        Edition(
            "cpa",
            day,
            "v" + day,
            {
                "310.0": dict(
                    text=(
                        "기준 조문이다."
                        if day == THEN or not changed
                        else "변경 조문이다."
                    )
                )
            },
        )
        for day in (THEN, DAY)
    ]
    book = Book(
        NS(
            docs={f"p{i}": d for i, d in enumerate(docs)}, day=DAY, held=set(), edges=[]
        ),
        [
            dict(
                id=v.source, day=v.day, rows={"cpa." + k: r for k, r in v.rows.items()}
            )
            for v in chain
        ],
    )
    idx = NS(book=book, laws={"cpa": chain}, supplement=NS(held=set(), docs={}))
    idx.sections = Sections(idx)
    return Reader(idx)


def test_lock(tmp_path):
    lock = run.core.read(run.LOCK)
    assert lock["code"] == run.code() and lock["prior"] == digest(
        run.core.read(run.prior.LOCK)
    )
    assert set(lock["predictions"]) == {"2014", "2019", "2020"}
    assert len(run.ARMS) == len(set(run.ARMS)) == 11
    out = tmp_path / "scene426"
    out.mkdir()
    run.persist(out / "lock426", dict(lock, role="unseen"))
    with pytest.raises(ValueError):
        grade.registered(tmp_path, "normal")


def test_local_names():
    text = "甲이 乙에게 제시하고 甲이 A지방법원 항소부와 B고등법원에 각각 계속"
    names = mentions(text)
    assert [text[m.start : m.end] for m in names] == list("甲乙甲AB")
    assert names[0].identity == names[2].identity != names[1].identity
    assert names[1].particle == "에게"
    assert names[3].kind == "court" and not mentions("DNA")
    assert canonical(text) == canonical(
        text.translate(str.maketrans("甲乙AB", "丁丙YZ"))
    )
    assert canonical(text) != canonical(text.replace("甲", "乙", 1))
    assert mentions("乙의 서류")[0].identity == "person0"
    assert mentions("乙의 서류", "甲의 사건")[1].identity == "person1"


@pytest.mark.parametrize(
    "s",
    [
        "甲으로부터 乙의 범행에 대한 진술을 듣고 甲에게 그로부터 압수한 전화기를 제공하여 乙과 통화",
        "甲이 乙의 범의를 유발하고 수사기관이 乙을 체포",
        "甲이 乙로부터 돈을 받은 후 乙과 공동정범",
    ],
)
def test_identity_in_chains(s):
    links = relations(s)
    assert len(links) == 2 and consistency(links) == "mapped"
    assert links == relations(s.translate(str.maketrans("甲乙", "丙丁")))
    assert consistency(relations(s.replace("乙", "丁", 1))) == "changed_participant"
    assert consistency(relations(s.replace("甲", "乙"))) == "same_participant"
    assert not fixture(doc()).evaluate(Query(s, DAY))[-1]


@pytest.mark.parametrize(
    "a,b",
    [
        ("해당 ", ""),
        ("해당 위조신분증", "그 위조여권"),
        ("해당", "다른"),
        ("제시행사", "제시"),
        ("제시행사", "편취"),
        ("자백한", "강요로 자백한"),
        ("될 수 있다", "된다"),
        ("제출된", "복사되어 제출된"),
        ("戊", "甲과 乙"),
        ("제출된", "제출되지 않은"),
        ("될 수 있다", "단독으로 충분하다"),
        ("피고인의 그", "공범의 그"),
        ("경우에는", "경우에만"),
        ("있다.", "있고, 유죄이다."),
    ],
)
def test_not_transferable(a, b):
    assert a in T
    assert not fixture(doc()).evaluate(Query(T.replace(a, b), DAY))[-1]


def test_named_objects():
    s = T.replace("위조신분증을 제시행사", "시계를 편취").replace(
        "해당 위조신분증", "피고인으로부터 시계를 매입하였다는 참고인의 진술"
    )
    assert barrier(parse(s)) == "unresolved"
    assert (
        barrier(parse(s.replace("부터 시계", "부터 그 시계")))
        == "transaction_unverified"
    )
    assert barrier(parse(s.replace("피고인으로부터", "제삼자로부터"))) == "other_seller"


@pytest.mark.parametrize("negative", [True, False])
def test_capacity(negative):
    q = Query(T.replace("있다", "없다") if negative else T, DAY)
    d = doc()
    reader = fixture(d)
    state, f, rows, p = reader.evaluate(q)
    assert state == "proved" and len(rows) == 1 and p["truth"] is not negative
    validate(q, p)
    assert reader.controls(q, p) == 10
    (unit,) = [u for u in p["trace"] if "span" in u]
    assert unit["condition"] == "voluntary_confession"
    assert d["body"][slice(*unit["span"])] == R and unit["hash"] == digest(R)
    assert len(p["ids"]) >= 2
    with pytest.raises(ValueError):
        validate(q, dict(p, trace=[unit]))
    old = NS(evaluate=lambda q: ("proved", None, [], dict(p, truth=negative)))
    assert Union(old, reader).evaluate(q)[0] == "conflict"


@pytest.mark.parametrize(
    "field,a,b",
    [
        ("summary", "간접증거가", "직접증거가"),
        ("issue", "적극", "소극"),
        ("body", "파기환송", "기각"),
        ("body", "이유 있다", "이유 없다"),
        ("body", "임의성이 없는 것이 아닌 한", ""),
        ("articles", "310", "309"),
        ("body", "따라서", "다만 예외가 있다. 따라서"),
        ("summary", "위조신분증", "위조여권"),
    ],
)
def test_crosscheck(field, a, b):
    d = doc()
    assert a in d[field]
    d[field] = d[field].replace(a, b)
    assert not fixture(d).evaluate(Query(T, DAY))[-1]


def test_review_and_history():
    q = Query(T, DAY)
    assert not fixture(doc(), changed=True).evaluate(q)[-1]
    r = fixture(doc())
    r.idx.supplement.held.add(doc()["ref"])
    assert not r.evaluate(q)[-1]
    assert not fixture().evaluate(q)[-1]
    other = replace(q, context="戊와 甲은 별인이다.")
    assert graph(other)["entities"] == 2 and r.evaluate(other)[0] == "scope"
    assert not fixture(
        doc(), dict(doc(), ref="2010도18", issue=doc()["issue"].replace("적극", "소극"))
    ).evaluate(q)[-1]


def test_diagnostics_bind_each_claim(monkeypatch):
    from tools import gaps_scene426 as gaps

    q = Query(T, DAY)
    monkeypatch.setattr(
        gaps, "projection_groups", lambda *_: [(None, [(0, "example", q)])]
    )
    data = [dict()]
    item = dict(
        group=0,
        claim="example",
        pending=True,
        target=True,
        state="no_eligible_source",
        screens=["unrelated"],
        **graph(q),
    )
    c = dict(query=q.key, claim="example", state="UNKNOWN")
    result = dict(
        year=2014,
        paper=digest(data),
        audit=[item],
        records=dict(full=[dict(checks=[c])]),
    )
    out = gaps.analyze(data, result)
    assert out["pending_scenes"] == out["only_scene_questions"] == 1
    assert out["near_complete"] == {"scene_no_eligible_source": 1}
    item["binding"] = "modified"
    with pytest.raises(ValueError, match="unbound scene"):
        gaps.analyze(data, result)


def test_missing_or_stale_retrieval():
    reader = fixture(doc())
    q = Query(T, DAY)
    with pytest.raises(ValueError, match="invalid proposition"):
        reader.evaluate(replace(q, day=THEN))
    _, hits, _ = reader.scan(q)
    (h,) = [x for x in hits if x.key == "p0"]
    from law_rag.reasoning.scene426_source import inspect

    with pytest.raises(ValueError, match="changed retrieval item"):
        inspect(reader.idx, replace(h, stamp="changed"), parse(T).effects[0])
