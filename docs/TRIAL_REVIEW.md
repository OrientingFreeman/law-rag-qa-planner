# 공판절차·공판준비·증거개시·피고인의 방어권

[통합 검토](INTEGRATED_EVIDENCE.md)의 12단계다. 검수자가 확인한 한 피고인, 공소사실 하나, 해당 증인 또는 자료 한 건을 기준으로 한다. 공판준비기일과 본공판의 변호인 출석은 따로 입력한다. 여러 공판기일에 걸친 별도 증거, 다른 피고인, 다른 개시 신청은 나누어 검토한다.

## 사례 실행

저장소 루트에서 실행한다. `--graph`를 붙이면 검토 결과가 그래프의 metadata에도 저장된다.

```bash
python3 -m tools.review_integrated_evidence assess examples/legal_reasoning/trial.json
python3 -m tools.review_integrated_evidence assess examples/legal_reasoning/cross_examination.json --graph
python3 -m tools.review_integrated_evidence assess examples/legal_reasoning/simplified.json
python3 -m pytest -q tests/test_trial.py
```

| 가상 사례 | 결과와 비교 방법 |
| --- | --- |
| [증거개시 명령 불이행](../examples/legal_reasoning/trial.json) | 검사가 개시 결정을 이행하지 않은 자료를 신청해 `disclosure.application_restriction`과 `examination.procedure_risk`가 남는다. `complied`를 true로 바꾸면 두 보류가 해소된다. |
| [퇴정 후 반대신문](../examples/legal_reasoning/cross_examination.json) | 입정 후 진술 요지를 알렸어도 실질적 반대신문 기회가 없어 `witness.cross_review`와 `hearsay.not_met`가 남는다. 같은 원진술자에 대해 `cross`를 true로 바꾸면 이 사례에서 선택한 제312조 제4항 경로의 보류가 해소된다. |
| [간이공판과 자백 보강](../examples/legal_reasoning/simplified.json) | 동의 간주 후보가 있어도 독립된 증거가 없어 `confession.no_independent_support`가 남는다. `no_objection`을 false로 바꾸면 간주 경로가 충족되지 않는다. |

## 입력과 결과

최상위 `as_of`와 `trial`을 사용한다. 지원 구간은 2026-10-02부터 2026-12-24까지이며 전문법칙을 함께 선택하면 2026-12-23까지다. 한 모듈이라도 기준일을 지원하지 않으면 전체가 `date_review`로 남는다.

예를 들어 별건으로 구금된 피고인의 본공판에 선임된 변호인이 출석하지 않은 상황을 다음처럼 입력한다.

```json
{
  "as_of": "2026-12-24",
  "trial": {
    "defense": {
      "grounds": ["other_detention"],
      "appointment": "mandatory",
      "conflict_free": true,
      "counsel_present": false
    },
    "attendance": {"phase": "hearing", "present": true, "prosecutor": true}
  }
}
```

`defense.mandatory_defense_review`가 남는다. `phase`를 선고 전용인 `pronouncement`로 바꾸면 출석 예외를 검토한다. 변호인 선정 의무와 기일 출석 요건은 별개다.

아래 항목 중 필요한 것만 한 개 이상 선택한다. 빈 객체는 필요한 사실을 묻는다. 열거형의 미확인은 unknown, 참·거짓의 미확인은 null로 표시한다. 분기에 맞지 않는 키나 동일 사실의 모순은 거부한다.

| trial 하위 키 | 확인 내용 |
| --- | --- |
| preparation | 서면 준비 written과 기일 지정 hearing을 나눈다. 공소장 부본 송달 후 의견서 7일은 기존 기간 계산 방식을 쓴다. 기일 통지·변호인 선정과 출석, 피고인의 자진 출석과 진술거부권, 쟁점 정리·종결을 확인한다. |
| disclosure | 피고인 defendant, 변호인 counsel, 검사 prosecutor의 신청을 구별한다. 목록 list와 개별 자료 material, 거부 refused, 제한 restricted, 미통지 silent, 허용 granted를 나눈다. |
| defense | 선정 경위와 실제 출석, 이해충돌, 선정 청구 및 명시적 반대 여부를 구별한다. |
| attendance | 인정신문 identification, 심리 hearing, 선고 전용 pronouncement에 따라 불출석 경미사건·허가·구속 피고인 출석 거부·항소심 및 정식재판의 재소환을 확인한다. 특별법은 special로 보류한다. |
| hearing | 소환 후 첫 기일 유예와 공소장 부본 송달을 구분한다. 진술거부권 고지·인정신문·모두진술, 증거조사 전 피고인신문 허가, 최종 의견진술 기회를 확인한다. |
| continuity | 질병·의사결정 능력 상실에 따른 정지와 예외, 판사 경질 후 갱신 및 변론 재개를 확인한다. |
| simplified | 일반 ordinary, 결정 유지 active, 취소 cancelled를 구분한다. 국민참여재판, 공판정 자백 및 대상 범위, 취소 사유와 의견 청취, 갱신 및 미갱신에 대한 이의를 확인한다. |
| examination | 당사자 신청과 직권조사, 준비기일 종결 후 신청 예외, 고의 지연, 결정, 조사 방법·의견과 이의신청을 구분한다. |
| witness | 참여 통지, 선서, 자기부죄·친족 및 직무상 비밀 관련 증언거부권, 중계·가림·퇴정, 진술 요지 고지와 실질적 반대신문 기회를 확인한다. |

### 분기별 유의점

- `defense.grounds`의 빈 배열은 제33조 제1항 각 호가 없다고 확인한 경우다. 해당 사건 구속은 `detained`, 별건 구속은 `other_detention`, 형 집행 중 구금은 `serving`이다. 미성년, 70세 이상, 청각·언어 장애, 심신장애 의심, 사형·무기 또는 단기 3년 이상 해당 사건은 각각 `minor`, `senior`, `hearing_speech`, `mental`, `serious`다. 선정 경위는 사선 private, 직권 mandatory, 빈곤 등 청구 poverty, 권리보호 protective, 미선정 none으로 입력한다.
- `disclosure.received`와 `checked`는 신청 접수와 미통지 확인 시각이다. 시간대가 있는 ISO 8601을 한국 시각으로 환산하고 48시간 경과 여부를 확인한다. 정확히 경계이거나 통지 도달이 불명확하면 추가 검토한다. 휴일 등 개별 기간 특례는 직접 확인한다. 거부·제한은 48시간 대기를 요구하지 않는다. 검사의 반대 방향 요구에서는 선행 주장과 개시 거부·법원 기각을 확인한다.
- 법원 명령 불이행은 해당 당사자의 같은 자료 신청에만 연결한다. 검사·피고인 측은 각각 `prosecutor`, `defense`, 법원 직권조사는 `court`다. 준비기일 후 미신청 자료의 예외는 현저한 지연이 없거나 부득이한 사유를 소명한 경우를 구분한다. 직권조사와 고의 지연에 대한 각하 가능성은 따로 검토한다.
- 간이공판의 조사 특례, 자료별 동의 간주, 자백 보강을 독립적으로 확인한다. 동의 간주를 검토할 자료는 `use.consent.mode`에 `simplified`를 지정한다. 취소 후 갱신에 대한 이의와 증거 사용에 대한 이의는 별개다. 피고인 불출석 시 `absence`를 선택해도 불출석 허용과 대리인·변호인 부재를 추가로 확인한다.
- `witness.cross`는 해당 원진술자가 증인인 경우에만 같은 조서의 `reported.cross_opportunity`에 연결한다. 선택한 경로의 미충족은 다른 근거까지 배제하지 않는다. 미해결 절차나 미조사 본증은 보강자료 결합을 유보한다. 전체 결과는 항상 `review_required=true`, `admissibility=null`이다.

## 근거와 검증 범위

[형사소송법](https://www.law.go.kr/LSW/lsInfoP.do?lsiSeq=290189) 제33조, 제148~165조의2 중 해당 조문, 제266조~제306조 중 해당 조문, 제310·312·318·318조의3·365·458조와 [국민의 형사재판 참여에 관한 법률 제43조](https://www.law.go.kr/LSW/lsInfoP.do?lsiSeq=290679)를 확인한다. 별건 구금 및 필요적 변호는 [대법원 2024도6203](https://www.law.go.kr/LSW/precInfoP.do?precSeq=599815), 퇴정 후 신문 기회는 [대법원 2009도9344](https://www.law.go.kr/LSW/precInfoP.do?evtNo=2009도9344)를 연결한다.

[기출 분석](INTEGRATED_EVIDENCE.md#legal-choices-전체-점검)은 prepare, lawyer, trial, simple, evidence, witness 여섯 주제로 검토 단서를 찾는다. 송달불능 특례, 재판 공개, 국민참여재판 전반, 절차 하자의 치유와 상소 결과는 독립 검토가 필요하다. 개발용 표식은 정답이나 법적 결론을 담지 않는다.
