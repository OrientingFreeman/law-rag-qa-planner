"""Issue triage for Legal Choices exports, isolated from answer keys and student records."""

from __future__ import annotations

import re
from collections import Counter
from datetime import date

from .hearsay import BASE, EFFECTIVE, CHECKED
from .hearsay_documents import suggest_documents

# Each pattern suggests a question to check. Even the premise in a choice can be false.
ISSUES = {
    "purpose": (
        BASE,
        "진술의 존재·정황과 내용의 진실성 중 무엇에 의존하는가?",
        r"요증사실|정황증거|본래증거|발언사실|협박죄|진실성",
    ),
    "nested": (
        ("310-2", "316", "2010도5948"),
        "진술 전달 횟수와 서면화 단계를 구분했는가?",
        r"재전문|전문진술.{0,7}기재",
    ),
    "oral": (("316",), "공판에서 인용한 원진술이 누구의 말인가?", r"전문진술|조사자의?증언|제316조"),
    "unavailability": (
        ("314",),
        "실제 진술 불능인가? 예외의 다른 요건은 충족됐는가?",
        r"제314조|외국거주|소재불명|증언.{0,3}거부",
    ),
    "records": (
        ("312",),
        "작성자·진술자·적용 시점과 작성 절차는 무엇인가?",
        r"피의자신문조서|제312조|진술조서|조사과정|검사.{0,14}조서|수사기관.{0,10}조서",
    ),
    "writing": (
        ("313",),
        "작성자와 진술자는 동일한가? 성립의 진정은 어떻게 증명되는가?",
        r"제313조|진술기재서류|진술서|진술을기재한서류",
    ),
    "documents": (
        ("315",),
        "통상 업무기록·공적 증명·기타 고신용 문서인가?",
        r"제315조|당연히증거능력|통상문서|회계장부|공판조서|공소장|구속적부심문조서",
    ),
    "court": (
        ("311",),
        "법원 작성 조서의 종류와 절차가 제311조에 해당하는가?",
        r"제311조|공판조서|구속적부심문조서",
    ),
    "consent": (("318",), "동의 대상과 범위 및 진정성은 확인됐는가?", r"동의|부동의"),
    "reliability": (
        ("312", "313", "314", "316"),
        "특신상태를 어느 예외 조항에서 요구하는가?",
        r"특히신빙|특신상태|외부적인정황",
    ),
}


def suggest(text: str, stem: str = "") -> dict:
    body = re.sub(r"\s+", "", text)
    context = re.sub(r"\s+", "", stem)
    matches = [k for k, (_, _, pattern) in ISSUES.items() if re.search(pattern, body)]
    # Use the prompt for lists of documents, never to label all options in a mixed exam.
    if re.search(r"제315조|당연히증거능력", context) and "documents" not in matches:
        matches.append("documents")
    cautions = []
    if re.search(r"위법수집|압수|수색영장|사후영장|영장없이", body):
        cautions.append("수집 절차의 적법성을 먼저 별도 검토하세요.")
        if matches == ["consent"]:
            matches = []
    if "records" in matches and re.search(r"검사|제312조제[12]항", body):
        cautions.append("구법 및 부칙을 확인하기 전에는 현행 제312조를 적용하지 마세요.")
    refs = [ref for k in matches for ref in ISSUES[k][0]]
    if "unavailability" in matches:
        if "거부" in body:
            refs.extend(("2009도6788", "2018도13945"))
        if "외국거주" in body:
            refs.append("2015도17115")
    if "oral" in matches and "부인" in body:
        refs.append("2008도6985")
    kinds, authorities, extra_questions = suggest_documents(body)
    refs.extend(authorities)
    return dict(
        document_candidates=kinds,
        issues=matches,
        cautions=cautions,
        reference_candidates=list(dict.fromkeys(refs)),
        questions=[ISSUES[k][1] for k in matches] + extra_questions,
        review_required=True,
    )


def _units(row):
    units = row["units"]
    if any(u.get("kind") == "context" for u in units):
        raise ValueError("unsegmented context requires manual review")
    if not units or len({u["id"] for u in units}) != len(units):
        raise ValueError("empty or duplicate units")
    if any(not u["id"].startswith(row["question_id"] + ":") or not u["body"].strip() for u in units):
        raise ValueError("invalid unit")
    marks = [re.sub(r"\s+", "", u["body"]) for u in units]
    symbolic = [bool(re.fullmatch("[○◯×✕OX]+", m)) for m in marks]
    if not any(symbolic):
        for u in units:
            yield u["id"], u["body"], "export"
        return
    # Derived identifiers must never be posted back as original option IDs.
    clauses = re.split(r"(?m)^\s*([ㄱ-ㅎ])[.]\s*", row.get("passage", ""))
    labels = clauses[1::2]
    if (
        not all(symbolic)
        or clauses[0].strip()
        or not labels
        or labels != list("ㄱㄴㄷㄹㅁㅂㅅㅇㅈㅊㅋㅌㅍㅎ"[: len(labels)])
        or any(len(m) != len(labels) for m in marks)
    ):
        raise ValueError("ambiguous symbolic options")
    for label, part in zip(labels, clauses[2::2]):
        body = part.split("[[밑줄]]")[0].strip()
        if not body:
            raise ValueError("empty clause")
        yield row["question_id"] + ":derived:" + label, body, "passage"


def _key(row):
    if not all(isinstance(row[k], str) and row[k].strip() for k in ("release", "question_id")):
        raise ValueError("missing release or question ID")
    return row["release"], row["question_id"]


def audit(questions, concepts):
    wanted = set()
    for c in concepts:
        if c["schema"] != "legal_choices.concept.v1":
            raise ValueError("unknown concept export")
        if c["concept_id"] == "hearsay" and c["primary"] is True and c["ready"] is True:
            key = _key(c)
            if key in wanted or c["subject"] != "형사소송법":
                raise ValueError("duplicate or unexpected concept")
            wanted.add(key)
    if not wanted:
        raise ValueError("no eligible hearsay questions")
    seen, rows = set(), []
    for q in questions:
        if q["schema"] != "legal_choices.retrieval.v1":
            raise ValueError("unknown retrieval export")
        key = _key(q)
        if key not in wanted:
            continue
        if key in seen or q["paper"]["subject"] != "형사소송법":
            raise ValueError("duplicate or unexpected question")
        seen.add(key)
        when = q["as_of"]
        if when is not None and date.fromisoformat(when).isoformat() != when:
            raise ValueError("invalid as_of")
        for uid, body, origin in _units(q):
            suggested = suggest(body, q["stem"])
            rows.append(
                dict(
                    release=key[0],
                    question_id=key[1],
                    unit_id=uid,
                    year=q["paper"]["year"],
                    origin=origin,
                    as_of=when,
                    date_review=not when or not EFFECTIVE <= when <= CHECKED,
                    explicit_articles=sorted(set(re.findall(r"제(31[1-6]|318)조", body))),
                    **suggested,
                )
            )
    if seen != wanted:
        raise ValueError("incomplete join: check releases and exam filters")
    return {
        "questions": len(seen),
        "units": len(rows),
        "derived": sum(x["origin"] == "passage" for x in rows),
        "with_document_candidates": sum(bool(x["document_candidates"]) for x in rows),
        "with_candidates": sum(bool(x["issues"]) for x in rows),
        "date_review": sum(x["date_review"] for x in rows),
        "counts": dict(Counter(i for x in rows for i in x["issues"])),
        "rows": rows,
    }


def compare_pilot(report, pilot):
    """In-sample sanity check against provisional issue annotations, not grading."""
    expected = pilot["primary_issue"]
    observed = {r["unit_id"]: r for r in report["rows"]}
    if (
        not expected
        or set(expected) != set(observed)
        or len(observed) != len(report["rows"])
        or any(r["release"] != pilot["release"] for r in observed.values())
        or any(k is not None and k not in ISSUES for k in expected.values())
    ):
        raise ValueError("pilot release, unit IDs or labels do not match")
    included = [k for k, v in expected.items() if v is not None]
    misses = [k for k in included if expected[k] not in observed[k]["issues"]]
    extras = [k for k, v in expected.items() if v is None and observed[k]["issues"]]
    return {
        "in_scope": len(included),
        "primary_issue_found": len(included) - len(misses),
        "missed": misses,
        "outside_scope": len(expected) - len(included),
        "flagged_outside_scope": extras,
    }
