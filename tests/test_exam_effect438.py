from dataclasses import replace
from types import SimpleNamespace as NS
import pytest

from law_rag.reasoning.cite310_laws import Edition
from law_rag.reasoning.compound_sources import Book
from law_rag.reasoning.gap390_retrieve import Sections
from law_rag.reasoning.integrated274_core import Query
from law_rag.reasoning.integrated274_proof import validate
from law_rag.reasoning.effect438_index import Reader, prove, read, digest
from law_rag.reasoning.effect438_forms import variants
from law_rag.reasoning.effect438_reasons import A, period_history
from law_rag.reasoning.effect438_remedy import TEXT, OBJECTION
from tools import run_effect438 as run, score_effect438 as grade

DAY = "2016-02-02"
THEN = "2006-01-01"
PERIOD = "항소인 또는 변호인은 전조의 통지를 받은 날로부터 20일 이내에 항소이유서를 항소법원에 제출하여야 한다."
STAY = "즉시항고는 재판의 집행을 정지하는 효력이 있으나 기피신청에 대한 제20조 제1항의 기각결정에 대하여 제기하는 즉시항고에는 그 효력이 없다."
FILING = "항소인이나 변호인이 법정기간 내에 항소이유서를 제출하였으나 항소이유를 특정하여 구체적으로 명시하지 않은 경우에는 법정기간 내에 항소이유서가 제출되지 아니한 것으로 보아야 하므로 항소법원은 결정으로 항소를 기각해야 한다."
WHY = A + "에는 항소이유에 대한 판단을 따로 기재해야 한다."
BURDEN = "신고사실에 대한 입증은 엄격한 증명의 대상이며, 거증책임이 검사에게 있다."
OB = "증거조사에 관한 이의신청은 개개의 행위, 처분 또는 결정시마다 즉시 해야 한다."
RULE = "제135조 및 제136조에 규정한 이의신청(이하 이 절에서는 “이의신청”이라 한다)은 개개의 행위, 처분 또는 결정시마다 그 이유를 간결하게 명시하여 즉시 이를 하여야 한다."


def fixture(*docs, omit="", change="", flag="", extra=None):
    text = dict(
        TEXT,
        **{
            "cpa.364.1": "일반 규정이다.",
            "cpa.369.0": "기재 규정이다.",
            "cpa.361-4.1": "항소기각에 관한 조항이다.",
            "cpa.361-3.1": PERIOD,
            "rules.137.0": RULE,
            "rules.135.0": "다른 규정이다.",
            "rules.135-2.0": OBJECTION,
        },
    )
    text.update(extra or {})
    data = {"cpa": {}, "rules": {}}
    for k, s in text.items():
        if k == omit:
            continue
        family, name = k.split(".", 1)
        data[family][name] = dict(
            text=s + (" 변경" if k == change else ""), transition=k == flag
        )
    laws = {k: [Edition(k, THEN, "v" + k, v)] for k, v in data.items()}
    book = Book(
        NS(
            docs={f"p{i}": d for i, d in enumerate(docs)}, day=DAY, held=set(), edges=[]
        ),
        [
            dict(
                day=THEN,
                id="vcpa",
                rows={"cpa." + k: v for k, v in data["cpa"].items()},
            )
        ],
    )
    idx = NS(book=book, laws=laws, supplement=NS(held=set(), docs={}))
    idx.sections = Sections(idx)
    return Reader(idx)


def case(
    s, issue="신고사실에 대한 입증의 범위", articles="형사소송법 제364조", ref="2006도1"
):
    return dict(
        ref=ref,
        kind="판결",
        refs="",
        day=THEN,
        articles=articles,
        issue=issue,
        summary=s,
        body="【이 유】\n" + s + ".",
    )


def appeal():
    return case(
        A
        + "에는항소인이들고있는항소이유의당부에관하여따로판단한바가없다고하더라도,항소심이자판을함에있어서이미항소이유의당부는판단되었다고보아야하므로,항소심이그판결에서피고인의항소이유에대한판단을따로설시하지않았다고하여위법이라고할수없다.다만,형사소송법제369조의취지와법률심인대법원의적정한기능수행을고려할때,항소심이직권으로제1심판결을파기하는경우라도주된항소이유에대한판단이필요하다고인정하는때에는이에대한판단을판결서에기재하여주는것이적절하다",
        "항소심이직권으로제1심판결을파기하고다시판결하는경우,피고인의항소이유에관한판단을설시해야하는지여부",
    )


def brief():
    return case(
        "형사소송법제361조의4제1항은항소인이나변호인이같은법제361조의3제1항의기간내에항소이유서를제출하지아니한때에는직권조사사유가있거나항소장에항소이유의기재가있는경우를제외하고결정으로항소를기각하여야한다고규정하고있으므로,항소인이나변호인이항소이유서에항소이유를특정하여구체적으로명시하지아니하였다고하더라도항소이유서가법정의기간내에적법하게제출된경우에는이를항소이유서가법정의기간내에제출되지아니한것과같이보아형사소송법제361조의4제1항에의하여결정으로항소를기각할수는없다",
        "항소인이나변호인이법정기간내에항소이유서를제출하였으나항소이유를특정하여구체적으로명시하지않은경우,형사소송법제361조의4제1항에의하여결정으로항소를기각할수있는지여부(소극)",
        "형사소송법 제361조의4 제1항",
    )


def test_lock(tmp_path):
    lock = run.core.read(run.LOCK)
    assert lock["code"] == run.code() and lock["prior"] == digest(
        run.core.read(run.prior.LOCK)
    )
    assert set(lock["predictions"]) == {"2014", "2019", "2020"}
    assert len(run.ARMS) == len(set(run.ARMS)) == 14
    out = tmp_path / "effect438"
    out.mkdir()
    run.persist(out / "lock438", dict(lock, role="unseen"))
    with pytest.raises(ValueError):
        grade.registered(tmp_path, "normal")


@pytest.mark.parametrize(
    "a,o,v",
    [
        ("검사", "항소이유서", "제출"),
        ("법원", "결정서", "송달"),
        ("재판장", "공판준비기일", "지정"),
    ],
)
def test_voice(a, o, v):
    yes, no = variants(a, o, v)
    r = fixture(extra={"cpa.2.0": yes[0]})
    for s in yes + no:
        p = r.evaluate(Query(s, DAY))[-1]
        assert p["truth"] == (s in yes)
    assert not r.evaluate(Query(yes[2].replace(a, "피고인"), DAY))[-1]
    assert (
        fixture(extra={"cpa.2.0": yes[0], "cpa.3.0": no[0]}).evaluate(
            Query(yes[3], DAY)
        )[0]
        == "conflict"
    )


@pytest.mark.parametrize("k", ["cpa.410.0", "cpa.20.1", "cpa.23.1", "cpa.23.2"])
@pytest.mark.parametrize("how", ["omit", "change", "flag"])
def test_no_short_circuit(k, how):
    for s in [STAY, STAY.replace("있으나", "없으나")]:
        st, _, rows, p = fixture(**{how: k}).evaluate(Query(s, DAY))
        assert not p and sum(x[0] == "bound" for x in rows) == 1


@pytest.mark.parametrize(
    "general,special", [(True, False), (False, True), (True, True), (False, False)]
)
def test_exception(general, special):
    s = STAY.replace("있으나", "있으나" if general else "없으나").replace(
        "없다", "있다" if special else "없다"
    )
    r = fixture()
    q = Query(s, DAY)
    state, f, rows, p = r.evaluate(q)
    assert state == "proved" and p["truth"] == (general and not special)
    assert rows[0][1] == general and rows[1][1] != special
    validate(q, p)
    with pytest.raises(ValueError):
        prove(r.idx, q, f, rows[::-1])
    with pytest.raises(ValueError):
        prove(r.idx, q, f, rows[:1])
    assert not Reader(r.idx, True).evaluate(q)[-1]


def test_remedy_reference():
    assert fixture().evaluate(Query(OB, DAY))[0] == "cross_reference"
    assert fixture(
        extra={"rules.137.0": RULE.replace("제135조", "제135조의2")}
    ).evaluate(Query(OB, DAY))[-1]["truth"]
    assert fixture().evaluate(Query(OB.replace("증거조사", "재판장의 처분"), DAY))[-1][
        "truth"
    ]
    q = Query(
        "이의신청에 대한 결정에 의하여 판단이 된 사항에 대하여는 다시 이의신청을 할 수 없지만 항고는 허용된다.",
        DAY,
    )
    state, f, rows, p = fixture().evaluate(q)
    assert state == "partial" and rows[1][0] == "appeal_scope" and not p


@pytest.mark.parametrize(
    "s",
    [
        "다만, " + WHY,
        WHY.replace("직권으로", "신청으로"),
        WHY.replace("다시판결", ""),
        FILING.replace("기간 내에", "기간 후에"),
        FILING.replace("결정으로", "판결로"),
        STAY.replace("즉시항고", "항고"),
        STAY.replace("제20조 제1항의 ", ""),
        "항상 " + STAY,
        OB.replace("즉시", "나중에"),
        "“" + BURDEN + "”",
    ],
)
def test_guard(s):
    assert not read(s)


@pytest.mark.parametrize("field", ["issue", "body", "summary", "articles"])
@pytest.mark.parametrize("fn,s", [(appeal, WHY), (brief, FILING)])
def test_require_all_sections(fn, s, field):
    q = Query(s, DAY)
    d = fn()
    r = fixture(d)
    state, f, rows, p = r.evaluate(q)
    assert state == "proved" and p["truth"] is False
    assert len(p["derivation"]["trace"]) == (2 if fn == brief else 1)
    validate(q, p)
    assert not fixture(dict(d, **{field: "변경"})).evaluate(q)[-1]
    assert not r.evaluate(replace(q, context="별건"))[-1]
    r.idx.supplement.held.add(d["ref"])
    assert not r.evaluate(q)[-1]


def test_proviso_and_period():
    d = appeal()
    q = Query(WHY, DAY)
    assert not fixture(dict(d, body=d["body"].split("다만")[0])).evaluate(q)[-1]
    assert not fixture(d, omit="cpa.369.0").evaluate(q)[-1]
    r = fixture(brief())
    chain = r.idx.laws["cpa"]
    chain.append(
        Edition(
            "cpa",
            DAY,
            "later",
            dict(
                chain[0].rows,
                **{"361-3.1": dict(text=PERIOD + " 이 경우 제344조를 준용한다.")},
            ),
        )
    )
    assert period_history(r.idx, THEN)
    chain[-1].rows["361-3.1"]["text"] = PERIOD.replace("20일", "10일")
    assert not r.evaluate(Query(FILING, DAY))[-1]


def test_burden():
    a = case("신고사실에 대한 입증은 엄격한 증명의 대상이다")
    b = case("신고사실에 대한 증명책임은 검사에게 있다", ref="2006도2")
    q = Query(BURDEN, DAY)
    state, f, rows, p = fixture(a, b).evaluate(q)
    assert p and p["truth"] and len(rows) == 2
    assert fixture(a).evaluate(q)[0] == "partial"
    assert (
        fixture(a, case(b["summary"].replace("검사", "피고인"))).evaluate(q)[0]
        == "partial"
    )
    assert (
        fixture(
            a, b, case(b["summary"].replace("있다", "없다"), ref="2006도3")
        ).evaluate(q)[0]
        == "conflict"
    )
    assert not fixture(b).evaluate(
        Query("다른 사실에 대한 거증책임이 검사에게 있다", DAY)
    )[-1]


def test_audit_requires_independent_roles(monkeypatch):
    from tools import gaps_effect438 as gaps

    q = Query(STAY, DAY)
    (_, f, _, _), checks = fixture().scan(q)
    monkeypatch.setattr(
        gaps, "projection_groups", lambda *_: [(None, [(0, "claim", q)])]
    )
    item = dict(
        group=0,
        claim="claim",
        pending=False,
        target=True,
        atoms=2,
        bound=2,
        reading=f.kind,
        leaf_checks=checks,
    )
    c = dict(claim="claim", state="TRUE", query=q.key)
    data = dict(
        year=2014, paper=digest([]), audit=[item], records=dict(full=[dict(checks=[c])])
    )
    assert gaps.analyze([], data)["leaf_outcomes"] == {
        "general_stay.bound": 1,
        "summary_stay.bound": 1,
    }
    checks[0]["role"] = checks[1]["role"]
    with pytest.raises(ValueError, match="unbound leaf"):
        gaps.analyze([], data)


def test_narrower_fact_pattern_never_substitutes_for_the_broad_holding():
    q = Query(FILING, DAY)
    d = brief()
    s = (
        d["summary"]
        .replace("항소인이나변호인", "항소인또는변호인")
        .replace("같은법제", "그법제")
        .replace("있으므로,", "있으므로")
        .replace(
            "항소이유서에항소이유를",
            "항소이유서에추상적으로제1심판결이부당하다고만기재함으로써항소이유를",
        )
    )
    narrow = dict(
        d,
        summary=s,
        body="【이 유】\n그러나" + s + "고할것이다.",
        articles="형사소송법제361조의3제1항,제361조의4제1항/",
        ref="2006도2",
    )
    assert not fixture(narrow).evaluate(q)[-1]
    assert fixture(narrow, d).evaluate(q)[0] == "proved"
    adverse = dict(narrow, issue=narrow["issue"].replace("소극", "적극"))
    assert fixture(d, adverse).evaluate(q)[0] == "restriction"


def test_minimum_is_not_sufficiency():
    t = "증거의 요지를 기재할 때 어느 증거의 어느 부분에 의하여 범죄사실을 인정하였냐 하는 이유까지 설명할 필요가 없고 어떤 증거에 의하여 어떤 범죄사실을 인정하였는가를 알 수 있을 정도로 증거의 중요 부분을 표시하면 된다."
    assert read(t).effects[1].action == "sufficient"
    assert (
        read(t.replace("표시하면 된다", "표시하여야 한다")).effects[1].action
        == "minimum"
    )
    assert not fixture().evaluate(Query(t, DAY))[-1]
