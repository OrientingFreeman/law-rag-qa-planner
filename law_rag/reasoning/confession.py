"""Review one statement for one accused and one charge. Never infer a verdict."""

from __future__ import annotations

from dataclasses import dataclass, fields, replace
from datetime import date

from . import exclusion
from .evidence_review import EDITION, EFFECTIVE, Check, EvidenceScreen
from .legal_schema import FactStatus

CHECKED = exclusion.INVESTIGATION_CHECKED
CONTINUATION = "2012도9879"
BURDEN = "2010도3029"
PROOF = "2010도14720"
CAUSATION = "84도2252"
PROMISE = "83도712"
ACCOMPLICE = "90도1939"
COUNTS = "2007도10937"
DEGREE = "2017도17628"
LEDGER = "94도2865"
OBSERVATION = "2019도13290"
REGISTRATION = "2000도2365"
SOURCES = {
    "retelling": COUNTS,
    "repeated_confession": "310",
    "accomplice": ACCOMPLICE,
    "business_record": LEDGER,
    "observation": OBSERVATION,
    "registration": REGISTRATION,
    "circumstantial": DEGREE,
    "other": "310",
}


def _validate(obj, categories, skip=()):
    for field in fields(obj):
        key = field.name
        if key in skip:
            continue
        value = getattr(obj, key)
        if key in categories:
            if not isinstance(value, str) or value not in categories[key]:
                raise ValueError(key)
        elif value is not None and type(value) is not bool:
            raise ValueError(key)


@dataclass(frozen=True)
class Support:
    kind: str
    usable: bool | None = None
    independent: bool | None = None
    same_charge: bool | None = None
    supports_truth: bool | None = None

    def __post_init__(self):
        _validate(self, {"kind": SOURCES})
        if self.kind in {"retelling", "repeated_confession"} and self.independent:
            raise ValueError("a mere repetition is not independent support")


@dataclass(frozen=True)
class Statement:
    as_of: str | None = None
    kind: str = "unknown"
    procedure: str = "unknown"
    pressure: str = "unknown"
    clear_no_link: bool | None = None
    promised_benefit: bool | None = None
    pressure_continues: bool | None = None
    voluntary: bool | None = None
    prosecutor_resolved: bool | None = None
    other_requirements_met: bool | None = None
    collection: exclusion.Collection | None = None
    support: tuple[Support, ...] | None = None

    def __post_init__(self):
        if self.as_of is not None and (
            not isinstance(self.as_of, str) or date.fromisoformat(self.as_of).isoformat() != self.as_of
        ):
            raise ValueError("as_of must be YYYY-MM-DD")
        _validate(
            self,
            {
                "kind": {"own", "accomplice", "other", "unknown"},
                "procedure": {"trial", "simplified_trial", "summary_order", "immediate", "unknown"},
                "pressure": {
                    "unknown",
                    "none",
                    "coercion",
                    "deception",
                    "prolonged_custody",
                    "promise",
                    "prior",
                    "other",
                },
            },
            ("as_of", "support", "collection"),
        )
        if self.pressure_continues is not None and self.pressure != "prior":
            raise ValueError("pressure_continues requires prior pressure")
        if self.promised_benefit is not None and self.pressure != "promise":
            raise ValueError("promised_benefit requires a promise")
        if self.clear_no_link is not None and self.pressure in {"none", "unknown", "prior"}:
            raise ValueError("clear_no_link requires a specific current concern")
        if self.support is not None:
            if self.kind != "own" or not isinstance(self.support, (tuple, list)):
                raise ValueError("support requires an array and the accused's own confession")
            items = tuple(Support(**s) if isinstance(s, dict) else s for s in self.support)
            if not all(isinstance(s, Support) for s in items):
                raise ValueError("invalid support")
            object.__setattr__(self, "support", items)
        if self.collection is not None:
            c = self.collection
            if isinstance(c, dict):
                c = exclusion.Collection(**{"as_of": self.as_of, **c})
                object.__setattr__(self, "collection", c)
            if (
                not isinstance(c, exclusion.Collection)
                or c.as_of != self.as_of
                or c.derivative is not None
                or c.collector != "investigator"
                or c.method != "questioning"
            ):
                raise ValueError("collection must describe this interrogation on the same review date")


@dataclass(frozen=True)
class Review(EvidenceScreen):
    procedure: str
    pressure: str
    collection_route: str | None
    corroboration_route: str
    sources: tuple[dict, ...]

    knowledge_id = "kr.criminal.confession"
    title = "진술의 임의성과 자백 보강 검토"
    statutes = {
        **exclusion.ExclusionReview.statutes,
        **{
            n: (f"{EDITION} 제{n}조", f"https://www.law.go.kr/법령/형사소송법/제{n}조")
            for n in ("309", "310", "317")
        },
        "immediate-10": (
            "즉결심판에 관한 절차법 제10조",
            "https://www.law.go.kr/LSW/lsInfoP.do?ancYnChk=0&chrClsCd=010202&efYd=20261002&lsiSeq=290641",
        ),
    }
    precedents = {
        **exclusion.ExclusionReview.precedents,
        CONTINUATION: "수사·공판 단계가 달라진 뒤에도 이어지는 강압의 영향",
        BURDEN: "임의성에 대한 검사의 증명책임",
        PROOF: "진술 당시 사정의 종합 검토",
        "2004도7900": "참고인 진술의 임의성",
        CAUSATION: "의심 사유와 자백 사이 인과관계의 명백한 부재",
        PROMISE: "약속의 경위와 이익 교환",
        ACCOMPLICE: "공범인 공동피고인의 진술",
        COUNTS: "자백을 전해 들은 진술과 실체적 경합범의 각 범죄사실",
        DEGREE: "간접증거 및 정황증거와 보강의 정도",
        LEDGER: "업무 과정에서 계속 작성한 지출 기록",
        OBSERVATION: "압수경위란에 기재된 직접 목격 내용",
        REGISTRATION: "등록 사실과 운전 사실의 관계",
    }


def _support(index, item, ask, refs):
    basis = SOURCES[item.kind]
    refs.append(basis)
    if item.kind in {"retelling", "repeated_confession"}:
        ask(f"source.{index}.independent", "자백의 단순 반복·전달과 독립된 내용인가?", False, basis)
        return "same_confession"
    questions = [
        ("usable", "이 자료 자체에 증거능력이 있는가?", "310"),
        ("independent", "자백과 독립된 증명 내용을 가지는가?", basis),
        ("same_charge", "지금 검토하는 범죄사실과 연결되는가?", COUNTS),
        ("supports_truth", "이 자료가 자백의 진실성을 뒷받침하는가?", DEGREE),
    ]
    # A failed prerequisite disposes of this candidate even if other facts are unknown.
    for field, question, ref in questions:
        if getattr(item, field) is False:
            ask(f"source.{index}.{field}", f"자료 {index} · {question}", False, ref)
            return "not_supporting"
    pending = False
    for field, question, ref in questions:
        value = getattr(item, field)
        ask(f"source.{index}.{field}", f"자료 {index} · {question}", value, ref)
        pending |= value is None
    return "needs_facts" if pending else "candidate"


def assess(facts: Statement) -> Review:
    checks, refs, notes, sources = [], [], [], []
    collection_route = None

    def ask(key, question, value, ref):
        status = (
            FactStatus.MISSING
            if value is None
            else FactStatus.SATISFIED if value else FactStatus.UNSATISFIED
        )
        checks.append(Check(key, question, status, ref))
        refs.append(ref)

    def finish(route, corroboration="deferred"):
        return Review(
            facts.as_of,
            facts.kind,
            route,
            tuple(checks),
            tuple(dict.fromkeys(refs)),
            tuple(notes),
            facts.procedure,
            facts.pressure,
            collection_route,
            corroboration,
            tuple(sources),
        )

    if not facts.as_of or not EFFECTIVE <= facts.as_of <= CHECKED:
        notes.append("먼저 기준일의 법령·부칙·판례를 확인한다.")
        return finish("date_review")
    if facts.collection:
        result = exclusion.assess(facts.collection)
        collection_route = result.route
        checks.extend(replace(c, key="collection." + c.key) for c in result.checks)
        refs.extend(result.references)
        notes.extend(result.notes)
    if facts.kind == "unknown":
        ask("kind", "대상 피고인 본인의 범죄사실을 인정하는 진술인가?", None, "317")
        return finish("statement_review")
    own = facts.kind == "own"
    article = "309" if own else "317"
    refs.extend((article, BURDEN if own else "2004도7900", PROOF))
    notes.append("검사가 제출한 진술의 임의성이 다투어지면 검사가 의문을 해소했는지 확인한다.")
    if facts.pressure == "unknown":
        ask("pressure", "진술 당시 또는 앞선 조사에서 임의성을 의심할 사정이 있었는가?", None, article)
    elif facts.pressure == "prior":
        ask(
            "continued",
            "앞선 비임의 진술 당시의 심리상태가 이번 진술에도 이어졌는가?",
            facts.pressure_continues,
            CONTINUATION,
        )
    elif facts.pressure != "none":
        if facts.pressure == "promise":
            ask(
                "benefit",
                "약속에 강요·위계나 처분상 이익과의 교환조건이 있었는가?",
                facts.promised_benefit,
                PROMISE,
            )
        ask(
            "causation",
            "의심 사유가 진술에 영향을 미치지 않았음이 명백한가?",
            facts.clear_no_link,
            CAUSATION,
        )
    ask("voluntary", "전체 경위와 증명 결과로 임의성이 확인됐는가?", facts.voluntary, article)
    if facts.pressure not in {"none", "unknown"} or facts.prosecutor_resolved is not None:
        ask(
            "proof",
            "검사가 임의성에 대한 구체적인 의문을 해소했는가?",
            facts.prosecutor_resolved,
            BURDEN if own else "2004도7900",
        )
    if facts.pressure_continues or facts.voluntary is False or facts.prosecutor_resolved is False:
        return finish("exclusion_review")
    if any(c.status == FactStatus.MISSING for c in checks if not c.key.startswith("collection.")):
        return finish("needs_facts")
    if facts.clear_no_link is False:
        notes.append("인과관계 부재가 명백하지 않아 강압 등의 영향과 임의성 판단 근거를 재검토한다.")
        return finish("causation_review")
    if collection_route not in (None, "no_violation_reported"):
        return finish("collection_review")
    ask(
        "other_requirements",
        "수집 절차와 전문법칙 등 나머지 증거능력 요건도 갖췄는가?",
        facts.other_requirements_met,
        article,
    )
    if facts.other_requirements_met is not True:
        return finish("other_requirements_review")
    if not own:
        if facts.kind == "accomplice":
            refs.append(ACCOMPLICE)
            notes.append(
                "공범인 공동피고인의 진술은 대상 피고인 본인의 자백과 구별한다. 신빙성과 반대신문 기회를 확인한다."
            )
        return finish("statement_review", "not_own_confession")
    if facts.procedure == "unknown":
        ask("procedure", "일반 공판·간이공판·약식명령·즉결심판 중 어느 절차인가?", None, "310")
        return finish("procedure_review")
    if facts.procedure == "immediate":
        refs.append("immediate-10")
        return finish("procedure_review", "immediate_exception")
    refs.extend(("310", DEGREE, COUNTS))
    notes.append(
        "자백의 신빙성과 전체 증거의 충분성은 별도로 심사한다. 실체적 경합범은 각 죄별로 검토한다."
    )
    if facts.support is None:
        ask("support", "자백 외에 해당 범죄사실을 뒷받침하는 자료가 있는가?", None, "310")
        return finish("corroboration_review", "inventory_missing")
    for index, item in enumerate(facts.support, 1):
        status = _support(index, item, ask, refs)
        sources.append(dict(index=index, kind=item.kind, status=status))
        caution = {
            "accomplice": "공동피고인과의 공범 관계 및 진술의 독립성·신빙성을 확인한다.",
            "business_record": "통상 업무에서 계속 작성한 기록인지, 사후 범행을 인정한 문서인지 구별한다.",
            "observation": "직접 목격한 사실과 피고인의 말을 전한 부분을 분리한다.",
            "registration": "등록 사실이 실제 운전을 뒷받침하는 구체적 사정을 검토한다.",
        }.get(item.kind)
        if caution:
            notes.append(f"자료 {index} · {caution}")
    statuses = {s["status"] for s in sources}
    if "needs_facts" in statuses:
        return finish("corroboration_review", "needs_facts")
    if "candidate" in statuses:
        return finish("corroboration_review", "combined_weight_review")
    return finish("corroboration_review", "no_independent_support")
