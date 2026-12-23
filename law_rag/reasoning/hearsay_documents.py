"""Single-document routes for a reviewer. No legal findings from document titles."""

from dataclasses import dataclass, fields

DOCUMENT_CASES = {
    "92도1211": "유인물 원문을 기계적으로 복사해 첨부한 수사보고서의 개별 사안",
    "2024도11314": "수사기관의 관여와 형사조정조서의 작성 경위",
    "2022도8824": "조세범칙조사 과정의 세무공무원 심문조서",
    "2018도3914": "타인이 기재한 피고인 진술의 성립 증명과 특신상태(구법 사안)",
    "2015도2625": "통상문서와 이에 준하는 고도의 신용성",
    "2017도12671": "수사 의뢰에 따른 개별 의견 회신의 한계",
    "2007도3219": "영업용 전자기록의 작성 목적",
    "2003도5693": "구속적부심문조서의 적용 조항",
    "2004도4428": "다른 형사사건의 공판조서 중 증인신문조서",
}

COURT = {"trial", "inspection", "preservation", "prior_examination"}
WRITINGS = {"statement", "reported", "expert", "tax_interview"}
SPECIAL = {"certificate", "business", "equivalent", "other_trial", "detention_review"}


@dataclass(frozen=True)
class Document:
    kind: str
    # Article 311 and court records routed to Article 315.
    proper_procedure: bool | None = None
    same_case: bool | None = None
    # Article 313. A denial in court is distinct from an absence of proof.
    outside_investigation: bool | None = None
    formalities: bool | None = None
    author_response: str = "unknown"
    objective_proof: bool | None = None
    speaker_authentication: bool | None = None
    # Article 315. An official title or a storage medium alone proves nothing.
    certifiable_duty: bool | None = None
    certification_purpose: bool | None = None
    business_need: bool | None = None
    routine_recording: bool | None = None
    independent_of_case: bool | None = None
    comparable_trust: bool | None = None
    no_cross_needed: bool | None = None

    def __post_init__(self):
        if not isinstance(self.kind, str) or self.kind not in COURT | WRITINGS | SPECIAL:
            raise ValueError("unknown document kind")
        if self.author_response not in ("confirmed", "denied", "unknown", "unavailable"):
            raise ValueError("author_response")
        allowed = set()
        if self.kind in COURT | {"other_trial", "detention_review"}:
            allowed.add("proper_procedure")
        if self.kind in {"trial", "other_trial"}:
            allowed.add("same_case")
        if self.kind in WRITINGS:
            allowed.update(("formalities", "author_response"))
            if self.kind != "expert":
                allowed.add("outside_investigation")
            if self.kind in {"statement", "expert"}:
                allowed.add("objective_proof")
            else:
                allowed.add("speaker_authentication")
        if self.kind == "certificate":
            allowed.update(("certifiable_duty", "certification_purpose"))
        if self.kind == "business":
            allowed.update(("business_need", "routine_recording", "independent_of_case"))
        if self.kind == "equivalent":
            allowed.update(("comparable_trust", "no_cross_needed"))
        for field in fields(self):
            if field.name == "kind":
                continue
            value = getattr(self, field.name)
            if value == field.default:
                continue
            if field.name not in allowed or (
                field.name != "author_response" and type(value) is not bool
            ):
                raise ValueError(f"unexpected document field: {field.name}")


@dataclass(frozen=True)
class DocumentReview:
    provision: str
    references: tuple[str, ...]
    # (stable fact ID, prompt, reviewed fact)
    requirements: tuple[tuple[str, str, bool | None], ...]
    note: str = ""


def review_document(
    doc: Document, *, original: str, reliable: bool | None, cross_opportunity: bool | None
) -> DocumentReview:
    kind = doc.kind
    procedure = ("procedure", "해당 조서의 작성 주체와 절차가 적법한가요?", doc.proper_procedure)
    if kind in COURT:
        titles = {
            "trial": "공판준비·공판기일 진술조서",
            "inspection": "법원·법관의 검증조서",
            "preservation": "제184조 증거보전 조서",
            "prior_examination": "제221조의2 증인신문조서",
        }
        checks = [procedure]
        if kind == "trial":
            checks.append(("same_case", "당해 사건의 공판준비·공판기일에 작성됐나요?", doc.same_case))
        return DocumentReview(
            "제311조 " + titles[kind],
            ("311",),
            tuple(checks),
            "다른 사건의 공판조서라면 제315조 제3호를 따로 검토하세요." if kind == "trial" else "",
        )
    if kind == "certificate":
        return DocumentReview(
            "제315조 제1호",
            ("315",),
            (
                ("duty", "국내외 공무원이 직무상 증명할 수 있는 사항인가요?", doc.certifiable_duty),
                (
                    "purpose_of_document",
                    "검토하는 부분이 공적 증명을 위해 작성됐나요?",
                    doc.certification_purpose,
                ),
            ),
        )
    if kind == "business":
        return DocumentReview(
            "제315조 제2호",
            ("315", "2015도2625", "2007도3219"),
            (
                ("need", "업무상 필요에 따라 작성됐나요?", doc.business_need),
                ("routine", "업무를 처리할 때마다 통상적으로 반복 기록했나요?", doc.routine_recording),
                (
                    "independent_record",
                    "범죄사실의 입증과 독립적으로 작성했나요?",
                    doc.independent_of_case,
                ),
            ),
        )
    if kind == "equivalent":
        return DocumentReview(
            "제315조 제3호",
            ("315", "2015도2625", "2017도12671"),
            (
                (
                    "trust",
                    "제1·2호 문서와 비슷한 수준의 신용성을 뒷받침하는 작성 경위가 있나요?",
                    doc.comparable_trust,
                ),
                ("no_cross", "반대신문이 불필요할 정도의 보장이 있나요?", doc.no_cross_needed),
            ),
            "수사 의뢰에 따라 개별 사건을 평가한 의견과 통상적인 업무기록을 구분하세요.",
        )
    if kind == "detention_review":
        return DocumentReview(
            "제315조 제3호 구속적부심문조서",
            ("315", "2003도5693"),
            (procedure,),
            "구속영장 발부 전 심문조서와 구별하세요.",
        )
    if kind == "other_trial":
        return DocumentReview(
            "제315조 제3호 다른 형사사건 공판조서",
            ("315", "2004도4428"),
            (
                procedure,
                (
                    "other_case",
                    "다른 사건의 공판조서인가요?",
                    None if doc.same_case is None else not doc.same_case,
                ),
            ),
            "기록 안에 별도의 전문진술이 있는지 확인하세요.",
        )
    return _writing(doc, original, reliable, cross_opportunity)


def _writing(doc, original, reliable, cross_opportunity):
    refs = ["313"]
    checks = []
    if doc.kind != "expert":
        refs.append("2024도11314")
        checks.append(
            (
                "independent_origin",
                "수사기관의 관여와 작성 경위를 살펴 수사과정 밖에서 작성된 것으로 확인했나요?",
                doc.outside_investigation,
            )
        )
        if doc.outside_investigation is not True:
            return DocumentReview(
                "제313조 제1항 적용 범위",
                tuple(refs + ["312"]),
                tuple(checks),
                "수사 중 작성한 진술서는 제312조 제5항 등을 별도로 검토하세요. 제312조 적용도 자동으로 인정되지 않습니다.",
            )
    checks.append(
        ("formality", "자필·서명·날인 등 매체에 맞는 형식 요건을 검토해 충족했나요?", doc.formalities)
    )
    response = doc.author_response
    authenticated = {"confirmed": True, "denied": False}.get(response)
    provision = "제313조 제1항"
    note = ""
    if doc.kind in {"statement", "expert"}:
        if doc.kind == "expert":
            provision = "제313조 제3항에 따른 " + provision
        if response == "denied":
            provision = provision.replace("제1항", "제2항")
            checks.append(
                (
                    "objective",
                    "감정·디지털포렌식 등 객관적인 방법으로 성립의 진정이 증명됐나요?",
                    doc.objective_proof,
                )
            )
            if original == "unknown":
                checks.append(("author_role", "작성자가 해당 피고인인지 확인했나요?", None))
            if original == "other":
                checks.append(
                    ("cross", "피고인 측에 작성자를 신문할 기회가 있었나요?", cross_opportunity)
                )
        else:
            checks.append(
                (
                    "authentication",
                    "공판준비·공판기일에 작성자가 성립의 진정을 증명했나요?",
                    authenticated,
                )
            )
            if response == "unavailable":
                refs.append("314")
                note = "출석 불능은 성립 부인과 구분해 제314조 요건을 별도 검토하세요."
    elif original == "unknown":
        checks.append(("speaker", "서류에 기록된 원진술자가 해당 피고인인지 확인했나요?", None))
    else:
        tax = doc.kind == "tax_interview"
        if tax:
            refs.append("2022도8824")
        if original == "accused":
            provision += " 단서 경로"
            refs.append("2018도3914")
            checks.append(
                (
                    "writer",
                    "공판준비·공판기일에 작성자의 진술로 성립의 진정이 증명됐나요?",
                    authenticated,
                )
            )
            note = "피고인의 진술을 타인이 기록한 경우의 단서만 검토합니다."
        else:
            checks.append(
                (
                    "speaker_auth",
                    "공판준비·공판기일에 원진술자가 성립의 진정을 증명했나요?",
                    doc.speaker_authentication,
                )
            )
            note = "원진술자에 의한 증명 경로만 검토합니다."
        if original == "accused" or tax:
            checks.append(("reliable", "원진술 당시의 특신상태가 증명됐나요?", reliable))
    return DocumentReview(provision, tuple(refs), tuple(checks), note)


def suggest_documents(body: str) -> tuple[list[str], list[str], list[str]]:
    """Propose paths for human review only. Never fill in a fact or a result."""
    kinds, refs, questions = [], [], []
    for tokens, paths, authorities, prompt in DOCUMENT_HINTS:
        if any(token in body for token in tokens):
            kinds.extend(paths)
            refs.extend(authorities)
            questions.append(prompt)
    if "수사보고서" in body and "복사" in body and "첨부" in body:
        kinds.append("equivalent")
        refs.extend(("315", "92도1211"))
        questions.append("원자료를 그대로 첨부한 경위와 그 신용성이 판례의 사실관계와 일치하나요?")
    if "tax_interview" in kinds:
        kinds = ["tax_interview"]
    return list(dict.fromkeys(kinds)), refs, questions


DOCUMENT_HINTS = (
    (
        ("진단서",),
        ("business", "equivalent"),
        ("315", "2015도2625"),
        "해당 진단서의 작성 목적과 통상 진료기록의 차이를 확인했나요?",
    ),
    (
        ("공소장",),
        ("certificate", "equivalent"),
        ("315",),
        "공소 제기를 위한 주장과 공무원이 증명할 수 있는 사실을 구별했나요?",
    ),
    (("증거보전조서",), ("preservation",), ("311",), "제184조 절차에 따라 작성된 조서인가요?"),
    (
        ("감정서",),
        ("expert",),
        ("313",),
        "감정 경과와 결과를 기재한 서류인가요? 공적 증명 범위도 확인하세요.",
    ),
    (
        ("형사조정조서", "형사조정위원"),
        ("reported",),
        ("313", "2024도11314"),
        "조정 절차에 수사기관이 어떻게 관여했는지 확인했나요?",
    ),
    (
        ("세무공무원", "조세범칙조사"),
        ("tax_interview",),
        ("313", "2022도8824"),
        "세무공무원의 지위와 조사 성격이 해당 판례와 같은가요?",
    ),
    (("진술서",), ("statement",), ("313",), "작성자가 법정에서 성립의 진정을 부인했나요?"),
    (
        ("진술기재서류", "진술을기재한서류"),
        ("reported",),
        ("313",),
        "직접 작성한 진술과 타인이 기록한 진술을 구분했나요?",
    ),
    (
        ("구속적부심문조서", "구속적부심사조서"),
        ("detention_review",),
        ("315", "2003도5693"),
        "구속적부심사 단계의 심문이 맞나요?",
    ),
    (
        ("공판조서",),
        ("trial", "other_trial"),
        ("311", "315", "2004도4428"),
        "같은 사건에서 작성한 공판조서인가요?",
    ),
    (
        ("상업장부", "항해일지", "업무상통상문서", "메모리카드", "진료일지"),
        ("business",),
        ("315", "2015도2625", "2007도3219"),
        "기록을 언제 어떤 업무에 사용하기 위해 작성했나요?",
    ),
    (
        ("입원진료", "검토의뢰에대한회신"),
        ("equivalent",),
        ("315", "2017도12671"),
        "사건별로 평가한 의견과 기계적으로 남긴 기록을 구별했나요?",
    ),
    (
        ("직무상증명", "공적인증명", "공정증서등본", "가족관계증명서", "세관공무원"),
        ("certificate",),
        ("315",),
        "직무상 공적 증명 범위에 포함되는 부분인가요?",
    ),
)
