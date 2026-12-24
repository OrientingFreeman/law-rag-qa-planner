# 9단계 수사 개시·임의수사·강제수사 경계 검토

사법경찰관의 공소제기 전 조사에서 한 사람, 한 단계, 한 증거에 대한 검토 순서를 만든다. 조사 도중 신분이 바뀌거나 별도의 증거를 얻었다면 전후를 나누어 입력한다. 아래 예제는 가상 사례다. 검토 기간은 2026-10-02부터 2026-12-24까지이며, 연결한 모듈 중 하나라도 기준일을 벗어나면 전체를 보류한다. 과거 기출의 적용 법령과 경과규정은 따로 확인한다.

## 실행과 예상 결과

저장소 루트에서 실행한다. 각 명령 끝에 `--graph`를 붙이면 근거와 추가 질문을 그래프에서 확인할 수 있다.

```bash
python3 -m tools.review_integrated_evidence assess examples/legal_reasoning/investigation.json
python3 -m tools.review_integrated_evidence assess examples/legal_reasoning/emergency_blood.json
python3 -m pytest -q tests/test_investigation.py
```

- [동행 후 참고인 조사](../examples/legal_reasoning/investigation.json)에서는 동행 당시 동의했지만 퇴거가 제한됐다. 조사 대상자에게 구체적 혐의를 인정하고 수사를 개시했다. `stages.investigation.findings`에 `possible_arrest`와 `suspect`가 나타난다. 신문 고지와 자백의 임의성을 확인해도 최초 체포 근거와 위법수집 문제가 남아 `corroboration`은 `deferred`다.
- [응급실 채혈](../examples/legal_reasoning/emergency_blood.json)에서는 사전영장을 받을 수 없는 사정과 채혈 요건이 확인됐지만 사후영장을 받지 못했다. 검수자가 수집 위반 및 인과관계와 실질적 침해도 입력했다. 보류 항목은 `search.procedure_risk`, `exclusion.exclusion_review`다.

## 입력 계약

최상위에 `as_of`와 `investigation`을 둔다. 아래 객체 가운데 검토할 것만 `investigation` 안에 명시한다. 빈 객체는 확인할 사실을 묻는다. 불리언은 true, false, null을 구분하며 미입력은 null이다. [전체 필드](../law_rag/reasoning/investigation.py)와 [경계 사례](../tests/test_investigation.py)를 함께 참고한다.

| 객체 | 주요 입력 | 검토 흐름 |
| --- | --- | --- |
| opening | source, suspicion, trigger, started | 단서·구체적 혐의·수사 개시·입건 및 문서 작성을 구분한다. |
| stop | grounds, identification, identity_known, explained, free_to_decline, proportionate, belongings | 불심검문 근거, 증표 미제시 경위, 답변 거절과 조치 범위를 확인한다. |
| escort | basis, accepted, free_to_leave, objective, counsel_requested | 동행의 실제 자발성, 도중 이탈·퇴거, 접견 보장을 검토한다. |
| questioning | label, targeted, investigative_act, voluntary_attendance | 명칭과 실질을 대조하고 피의자신문 또는 참고인 영상녹화 검토로 분기한다. |
| entrapment | agency_link, prior_intent, opportunity_only, induced_by_scheme | 수사기관 관여, 기존 범의, 기회 제공과 사술에 의한 범의 유발을 분리한다. |
| body | basis 및 절차별 사실 | 새로 채취한 시료와 기존 보관물, 검증과 수색을 구별한다. |

### 단서와 조사 대상자

`source`는 complaint(고소), accusation(고발), report(신고), recognition(인지), other, unknown이다. 구술 고소·고발은 oral과 documented, 인지 후 기록은 recorded에 입력한다.

수사준칙 제16조 제1항에 해당하는 실제 착수 행위를 `trigger`에 입력하면 started를 true로 연결하고 registered_immediately를 확인한다. 대상 행위는 피혐의자 출석조사(attendance), 피의자신문조서 작성(suspect_record), 긴급체포(emergency_arrest), 체포·구속영장 신청(custody_application), 같은 항 제5호에 열거된 대상에 대한 압수·수색·검증영장 신청(specified_warrant_application)이다. 부검용 검증영장은 제5호에서 제외한다. 그 밖의 행위는 other로 두고 개시 여부를 직접 입력한다. started가 false이면 입건 전 조사의 절차·신속성도 확인한다.

조사 대상자 본인에 관한 혐의 인식과 그에 따른 실제 수사 행위가 모두 확인되면 label이 witness 또는 preliminary여도 최상위 `interview` 검토를 연다. 참고인에게는 witness_video와 video_consent를 확인한다. 지위가 불분명하면 판단을 유보한다.

### 자유 제한과 유인

- `stop.belongings`는 none, weapon, evidence, unknown 중 선택한다. 증거 탐색은 별도 근거(separate_basis)를 묻고, 해당 물건을 단독 검토하면 압수·수색 검토를 연다.
- `escort`는 실제 동행한 경우에 사용한다. 검문상 동행(stop)에서만 관서 체류 초(station_seconds)를 21,600초와 비교한다. 수사상 동행(investigation)에 이 시간 기준을 적용하지 않는다. 동의가 없거나 퇴거가 제한된 경우에는 시간과 무관하게 체포 근거를 묻는다. 최초 신체 자유 제한 시점이 불분명하면 후속 체포 시각으로 구속영장 청구 시간을 계산하지 않는다.
- 유인자가 수사기관과 관련되고 기존 범의가 없으며 사술·계략에 의한 범의 유발 사실을 입력하면 `prosecution_review`가 표시된다. 공소제기와 위법한 수사의 관계를 별도로 검토한다. 유인자의 지위·역할과 전후 사정을 사람이 확인해야 한다.

### 신체에 대한 조치

| body.basis | 검토 범위 | 연결되는 search.basis |
| --- | --- | --- |
| blood_consent | 본인 의사능력과 채혈 동의 | 별도 압수 입력 없음 |
| blood_permit | 감정처분허가장 및 감정인 | 별도 압수 입력 없음 |
| blood_warrant | 혈액 압수영장과 필요한 처분 | warrant |
| emergency_blood | 음주운전 사고 직후 호흡측정·동의 불가능, 직접 이송, 준현행범 징표, 의료 조치 | crime_scene |
| stored_blood | 진료용으로 이미 분리된 혈액, 비밀과 제출 권한 | voluntary |
| urine_warrant | 강제 채뇨의 필요성, 의료 환경과 영장 집행상 이동 | warrant |
| inspection | 영장에 의한 신체검사, 건강·명예 보호와 참여 | 별도 압수 입력 없음 |
| body_search | 영장에 의한 신체 수색과 참여 | 별도 압수 입력 없음 |

압수와 연결하면 최상위 `search`에 세부 요건, `search.collection`에 수집 위반과 인과관계를 입력한다. 응급실이 범죄장소에 준하는지, 긴급성 및 사후영장 절차는 독립적으로 확인한다. 그 외에는 최상위 `collection`을 사용한다. 수집 주체는 investigator이며 조사 진술은 questioning, 동행·체포는 arrest, 그 밖의 수사 조치는 investigation이다. 절차상 위험이 있어도 위법성이나 증거능력을 자동 확정하지 않는다.

## 근거와 한계

- [형사소송법 제22009호](https://www.law.go.kr/LSW/lsInfoP.do?lsiSeq=290189), [수사준칙 제16조](https://www.law.go.kr/lsLinkCommonInfo.do?lsJoLnkSeq=1033770053), [경찰수사규칙 제18조](https://www.law.go.kr/법령/경찰수사규칙/제18조), [경찰관 직무집행법 제3조](https://www.law.go.kr/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1029710119)
- 대법원 97도1240, 2005도6810, 2011도8125, 2014도7976, 2006도2339, 2006도3464, 2011도15258, 98도968, 2013도1228, 2018도6219 등의 사건번호와 근거 URL을 그래프에 보존한다.
- [기출 비교와 서버 검증](INTEGRATED_EVIDENCE.md)은 별도로 실행한다. 선지의 표현은 검토 후보로만 쓰며 사건 사실로 자동 변환하지 않는다. 수사기관의 전체 권한 배분, 공소제기 후 수사, 특례 및 과거 법령별 정답은 범위 밖이다.
