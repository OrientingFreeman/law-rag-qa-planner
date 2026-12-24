# 체포·구속·피의자신문 통합 검토

사법경찰관의 수사 단계에서 한 피의자와 한 증거를 검토한다. 법 적용일은 [형사소송법 제22009호](https://www.law.go.kr/LSW/lsInfoP.do?lsiSeq=290189) 시행일인 2026-10-02부터 확인일인 2026-12-24까지다. 함께 검토하는 모듈 중 가장 좁은 기간을 적용한다. 과거 기출은 당시 법과 경과규정을 별도로 확인한다.

## 예제와 결과 해석

저장소 루트에서 다음 명령을 실행한다.

```bash
python3 -m tools.review_integrated_evidence assess examples/legal_reasoning/custody_interview.json
python3 -m tools.review_integrated_evidence assess examples/legal_reasoning/custody_interview.json --graph
python3 -m pytest -q tests/test_custody.py
```

[가상 사례](../examples/legal_reasoning/custody_interview.json)에서 긴급체포부터 구속영장 청구까지 49시간이 걸렸고 적부심 불산입이 1시간 확인됐다. 계산 결과는 172,800초다. 신문 전 진술거부권 고지 누락과 수집 절차 위반을 각각 입력했다. 임의성과 독립된 보강자료를 입력해도 두 사유가 남아 보강 검토가 보류된다.

| 출력 | 예제의 값 |
| --- | --- |
| stages.detention.timing.counted_seconds | 172800 |
| stages.interview.risks | silence |
| holds | interview.procedure_risk, exclusion.exclusion_review |
| stages.corroboration.route | deferred |

`risks`는 요구된 조건이 충족되지 않은 항목이다. 대상 구분이나 절차 선택 질문의 false는 위험을 뜻하지 않는다. 미확인 항목은 `follow_up`에서 확인한다. `criteria_review`도 검토 후보이며 적법성, 증거능력, 기출 정답을 확정하지 않는다.

## 사실 입력

[입력 필드와 검사 규칙](../law_rag/reasoning/custody.py)을 따른다. 최상위에 `as_of`를 한 번 지정하고 선택한 단계만 객체로 전달한다. 빈 객체는 확인 질문을 연다. 불리언을 생략하거나 null로 두면 미확인이고 숫자 0과 false는 다르다. 시간과 일수는 음이 아닌 정수다.

- **체포**는 `arrest.basis`로 영장(warrant), 긴급(emergency), 현행범(flagrant), 준현행범(quasi)을 구분한다. 미상(unknown)이면 구체적 사실을 입력하기 전에 먼저 근거를 확인한다. 경미사건(minor)은 법정형에 따른 분류다. 체포영장의 출석 불응 요건, 긴급체포의 검사 승인·긴급체포서 작성, 현행범의 명백성·필요성, 일반인의 인도 경위를 구분한다. 피의자 본인에 대한 고지와 변호인 등에 대한 통지도 따로 확인한다.
- **구속**은 `detention.outcome`으로 미확인(unknown), 미청구(not_requested), 심사 중(pending), 기각(denied), 발부(granted)를 구분한다. 체포 후 청구이면 arrest를 함께 입력한다. 체포를 거치지 않았다면 arrest를 생략하고 48시간 계산을 하지 않는다. 긴급체포 후 검사가 청구하지 않았다면 경찰의 신청 여부(police_applied), 미신청 시 즉시 검사 통보(prosecutor_informed), 검사의 석방일 기준 30일 내 법원 통지(release_report)를 구별한다.
- **시한**은 검사 청구까지의 경과 초(elapsed_seconds)에서 제214조의2 제13항에 해당하는 초(excluded_seconds)를 뺀다. 적부심 관련 수사서류와 증거물을 법원이 접수한 때부터 결정 후 반환할 때까지 중 해당 구간에 포함된 시간만 입력한다. 불산입이 없음을 확인한 경우 0을 입력한다. 일반인이 현행범인을 불필요한 지체 없이 인도하면 인도받은 시각부터의 경과를 입력한다. 인도 경위나 불산입 시간이 미확인이면 계산을 보류한다. 수사기관의 신청 시점이나 압수영장의 시한과 구분한다.
- **구속기간**은 제201조의2, 제203조의2, 제214조의2 등에 따른 기산일·불산입을 검수자가 반영한 경찰·검사별 일수(police_days, prosecutor_days)를 입력한다. 검사의 기간을 검토할 때 연장이 없으면 extension_days를 0으로, 연장이 있으면 연장 일수와 1회 허가 등 요건 확인 결과(extension_authorized)를 입력한다. 일반 형사절차에 한정하며 특례 및 실제 달력 계산은 포함하지 않는다.
- **피의자신문**은 `interview.suspect`에 실질적 피의자 지위를 먼저 입력한다. false이면 참고인 등 별도 절차 검토로 돌린다. true이면 사전 고지 네 항목, 권리 행사 답변 기록, 변호인 참여 신청·제한, 참여자, 조서 확인·정정과 수사과정 기록을 점검한다. 영상녹화 시 고지·전 과정·봉인과 재생 요구에 따른 조치를 확인한다.

## 다른 검토와의 연결

체포·구속만 입력하면 수사기관의 arrest, 신문이 있으면 questioning으로 위법수집 검토를 연다. `collection.violation`과 인과관계는 검수자가 독립적으로 확인한다. 미확인 또는 위험이 있으면 보강을 유보한다. 같은 단계에서 위험과 위반 없음이 충돌하면 `.conflict`도 기록한다. 신문과 함께 입력한 체포·구속 위험은 신문 위반으로 자동 변환하지 않는다.

체포현장 압수(arrest_scene)와 긴급체포 후 압수(emergency_arrest)는 같은 체포 입력과 연결할 수 있다. 압수의 위법수집 판단은 search.collection을 쓴다. 신문과 압수는 각각 검토한다. 그래프는 단계별 질문을 분리하고 동일 근거를 공유한다.

[Legal Choices 비교 및 서버 실행](INTEGRATED_EVIDENCE.md)에서 기출 전체를 재검증한다. 적부심 세부 절차와 석방 후 재체포·재구속 제한 등은 선지에서 확인할 쟁점으로 제안하며 개별 사안의 예외를 자동 판정하지 않는다. [합성 사례 10개](../evaluation/datasets/custody_propositions.json)의 기대값은 입력한 구체적 요건 하나에 대한 회귀 검사다. 기출 정답이나 외부 평가 점수로 쓰지 않는다.

### 검토 근거

- 체포·구속은 제70조, 제87조, 제200조의2부터 제205조, 제208조·제209조, 제211조부터 제214조의3 관련 규정과 대법원 [2011도3682](https://www.law.go.kr/precInfoP.do?evtNo=2011도3682), [2011도7193](https://www.law.go.kr/precInfoP.do?evtNo=2011도7193), [2011도12927](https://www.law.go.kr/precInfoP.do?evtNo=2011도12927)을 참고한다.
- 신문은 제243조부터 제244조의4, 제308조의2, 제309조, 제317조 관련 규정과 대법원 [2011도8125](https://www.law.go.kr/precInfoP.do?evtNo=2011도8125), [2008도8213](https://www.law.go.kr/precInfoP.do?evtNo=2008도8213), [2008모793](https://www.law.go.kr/precInfoP.do?evtNo=2008모793)을 참고한다.
