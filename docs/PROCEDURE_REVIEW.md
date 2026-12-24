# 16단계 소송행위·송달·기간·재판·소송비용

동일한 피고인과 절차를 기준으로 검토한다. 최상위 `procedure` 안에 필요한 항목을 한 개 이상 넣는다. 빈 항목은 확인 질문을 돌려준다. 예를 들어 아래 입력은 송달을 다투는 사건에서 필요한 사실을 보여준다.

```json
{"as_of":"2026-12-24","procedure":{"service":{"document":"summary","method":"public"}}}
```

검토 구간은 2026-10-02부터 2026-12-24까지다. 구간을 벗어난 기준일은 전체 검토를 보류한다. 시행일 전부터 진행된 기간은 `transition_review`로 표시한다. `risks`는 충족하지 못한 요건, `follow_up`은 미확인 사실, `holds`는 후속 판단을 보류할 사유다. 원문과 실제 기일, 적용 법령을 확인한 뒤 검수한다. 결과는 항상 `review_required=true`, `admissibility=null`이다.

## 실행과 확인

저장소 루트에서 다음 명령을 실행한다. 그래프의 검토 정보는 metadata에 있다.

```bash
python3 -m pytest -q tests/test_procedure.py
python3 -m tools.review_integrated_evidence assess examples/legal_reasoning/summary_service.json --graph
python3 -m tools.review_integrated_evidence assess examples/legal_reasoning/decision_reasons.json
python3 -m tools.review_integrated_evidence assess examples/legal_reasoning/warrant_clock.json
python3 -m tools.review_integrated_evidence assess examples/legal_reasoning/procedural_defect.json
python3 -m tools.review_integrated_evidence assess examples/legal_reasoning/cost_compensation.json
```

| 합성 사례 | 주요 확인점 |
| --- | --- |
| [약식명령 공시송달](../examples/legal_reasoning/summary_service.json) | 11월 2일 공시 후 검수자가 확인한 효력일 11월 17일을 정식재판 청구기간의 기준일로 사용한다. 11월 24일 제출은 기본기간 안이다. |
| [판결이유와 항소](../examples/legal_reasoning/decision_reasons.json) | 12월 10일 선고, 15일 등본 송달, 18일 항소다. 선고일부터 계산해 기본기간 도과와 법률상 주장에 대한 판단 누락을 각각 표시한다. |
| [체포적부심](../examples/legal_reasoning/warrant_clock.json) | 74시간 중 법원 접수부터 반환까지 26시간을 빼고 구속 모듈에 경과시간과 불산입 시간을 전달한다. 순시간은 172,800초다. |
| [소송행위 하자](../examples/legal_reasoning/procedural_defect.json) | 국민참여재판 안내 뒤 숙고 시간 부족과 공판조서 열람 등 청구 거부를 각각 검토한다. |
| [무죄판결 비용보상](../examples/legal_reasoning/cost_compensation.json) | 일부 무죄에 따른 감액 가능성, 청구기간 두 가지, 보상 결정에 대한 즉시항고를 확인한다. |

## 입력 항목

날짜는 YYYY-MM-DD, 시각은 한국 현지시각 YYYY-MM-DDTHH:MM:SS로 입력한다. 선택한 분기에 맞지 않는 필드와 서로 다른 기산점은 거부한다. 하나의 검토에 여러 불복 대상이 섞이면 사건을 나누어 입력한다.

### 소송행위와 서류

- `act.kind`에 indictment, mistake, counsel, jury, recusal, prejudice, copy, witness, proxy 중 하나를 쓴다. 공소장 미제출과 서명 등 형식 흠결의 추완, 상소포기 등 착오와 귀책사유, 재항고 선임신고, 참여재판 희망 의사 확인 누락, 기피에 따른 정지, 공소장일본주의, 부본 송달, 증인신문 참여, 대리 허용 여부를 구별한다. 항소심에서 충분한 안내와 숙고 시간, 참여재판 불희망과 위법을 다투지 않을 명시적 의사를 모두 확인해도 치유 후보로 남긴다.
- `act.kind=copy`는 `prosecution.charge.served`와 `trial.hearing.copy`를, witness는 `trial.witness.notice`를 대조한다. 조서 사용 동의가 주어져도 신문행위의 하자가 치유됐다고 단정하지 않는다.
- `documents.kind`는 official, private, examination, publication, copy다. 작성 방식과 수정·공개 제한, 등초본 교부를 확인한다.
- `access.kind`는 pending, final_file, final_judgment다. 계속 중 서류와 확정된 기록, 확정 판결서등은 보관 주체와 제한 사유, 불복 기관이 다르다.
- `minutes.issue`는 preparation, access, proof, recording이다. 제55조의 열람·등사·낭독 거부에 따른 제한은 해당 공판조서의 유죄 증거 사용에 한정한다.

### 송달과 기산점

- `service.document`는 indictment, summons, summary, record_notice, judgment_copy, other다. `method`는 personal, postal, agent, public, prosecutor, special이다. postal은 제61조 신고의무 불이행에 따른 우편송달이다. 전자송달과 수용자에 대한 송달 등 특칙은 special로 보류한다.
- public은 소재불명(unknown_location) 또는 재판권 밖(beyond)의 개별 요건과 법원의 직권결정, 게시·보관을 확인한다. 최초 14일, 후속 5일의 기본기간 말일을 표시한다. 공휴일과 특칙을 대조한 실제 효력일 `effective`를 별도로 입력한다. 공시일 또는 기본기간 말일을 곧바로 효력일로 쓰지 않는다.
- 검토된 약식명령 송달일은 `special.formal.period.start` 또는 `appeal.filing.period.start`(formal)에, 기록접수통지일은 `appeal.brief.reasons.start`에 넣는다. 통지일이 여러 개이면 대상자별로 구분한다. 공시송달과 상소권회복 사유는 독립적으로 검토한다.
- 공소장 부본과 소환장은 `hearing`에 실제 첫 공판기일을 넣어 달력상 간격을 비교한다. 지체 없는 송달과 피고인의 이의 유무를 별도로 확인한다.

### 기간

- `duration`에는 kind, unit, count, period를 넣는다. unit은 hours, days, months, years다. 일반 기간 ordinary는 기간 연장 특례 여부를 extension에 표시한다. 일·월·연 단위는 초일을 제외하고 토·일과 입력된 공휴일을 보정한다. `period.holidays`를 생략한 상태에서 기본 말일을 초과하면 단정하지 않는다. 확인한 공휴일이 없으면 빈 배열을 넣는다.
- custody와 limitation은 초일을 산입하고 말일을 연장하지 않는다. 정지·갱신과 특별한 불산입 사유는 [공소시효](JUDGMENT_REVIEW.md)·[구속](CUSTODY_REVIEW.md) 검토로 분리한다. 시간 단위는 즉시 기산한 기본값이다.
- warrant는 체포 후 48시간 시계다. `period.start`는 확인한 기산 시각, end는 검사 청구 시각이다. `review.received`와 `returned`에 법원의 수사 관계 서류·증거물 접수와 결정 후 반환 시각을 넣는다. 완료된 구간 한 건을 지원한다. 불산입 구간이 없다고 확인되면 false, 미확인은 생략한다. 이 계산으로 일 단위 경찰 구속기간을 대신 산정하지 않는다.

### 재판과 비용

- `adjudication.form`은 judgment, decision, order다. 구두변론·재판서·이유·고지 요건을 구별한다. judgment의 `result=sentence`에서는 범죄사실, 증거 요지, 법령 적용과 법률상 주장에 대한 판단을 점검한다. 별도 선고기일은 `schedule`, 집행지휘를 위한 송부는 `execution`으로 검토한다. 항소·상고 제기기간에는 `pronounced`를 전달한다.
- `correction.kind`는 명백한 오기 등을 고치는 clerical과 상고법원 판결정정 cassation을 구별한다. 후자는 신청인·이유 기재 서면과 선고 후 10일을 확인한다.
- `costs.party`는 accused, complainant, applicant, withdrawer다. 피고인 부담은 형 선고 여부와 경제 사정, 검사만 상소·재심 청구 후 기각·취하된 경우를 구분한다. 재판으로 종료할 때 피고인의 비용 불복은 본안 상소에 연결한다. 제삼자 부담 결정과 재판에 의하지 않은 종료 시의 부담 결정은 즉시항고 경로를 확인한다.
- `compensation`은 무죄 확정 후 비용보상이다. `final_date`부터 5년, `known_date`부터 3년을 각각 계산한다. `exceptions`에는 fabrication, partial, capacity, attributable 중 해당 사유를 넣는다. 예외가 없다고 확인했으면 빈 배열을 넣는다. 구금에 대한 형사보상과 실제 비용 액수 산정은 포함하지 않는다.

## 근거와 기출 대조

[형사소송법 제22009호](https://www.law.go.kr/LSW/lsInfoR.do?chrClsCd=010202&efYd=20261002&lsiSeq=290189) 제35~67조, 제186~194조의4, 제214조의2, 제318조의4, 제323조, 제400·401조 및 개별 절차 조항과 [형사소송규칙](https://www.law.go.kr/법령/형사소송규칙) 제25·43조를 참조한다. 대법원 95모49, 2017모1377, 2010도17052, 2012도1225, 2006도3892 등은 [규칙의 근거 목록](../law_rag/reasoning/procedure.py)과 그래프에서 확인한다.

[통합 기출 점검과 서버 검증](INTEGRATED_EVIDENCE.md)을 참고한다. 숫자 합산형의 파생 ID를 실제 선지 ID로 사용하지 않는다. 검출된 후보는 수동 확인 대상이며 정답을 자동 변경하지 않는다.
