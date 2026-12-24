# 공소시효·공소기각·면소·확정판결의 효력 검토

[통합 검토 도구](INTEGRATED_EVIDENCE.md)에서 최상위 `judgment`를 선택하면 11단계가 열린다. 입력 한 건은 한 피고인의 한 범죄사실과 선행 사건 하나를 기준으로 한다. 상상적 경합의 각 죄는 법정형과 시효를 별도로 계산하고 선행 확정판결의 효력을 따로 비교한다. 기판력이나 공소시효 완성을 이유로 정답·재판 결과를 자동 확정하지 않는다.

## 실행과 확인

```bash
python3 -m tools.review_integrated_evidence assess examples/legal_reasoning/limitation.json
python3 -m tools.review_integrated_evidence assess examples/legal_reasoning/prior_summary.json --graph
python3 -m pytest -q tests/test_judgment.py
```

- [시효 사례](../examples/legal_reasoning/limitation.json)에서 최종 공범의 행위 종료일은 2021년 12월 5일이고 기본 말일은 2026년 12월 4일이다. 공범 기소에 따른 8일과 국외 체류 중 인정한 7일 중 3일이 겹쳐 총 12일을 더한다. 조정된 말일은 12월 16일, 기소일은 17일이다. `holds`에 `limitation.expiry_review`와 `ruling.menso_review`가 남는다. 기소일을 16일로 바꾸면 말일 검토만 남는다.
- [약식명령 사례](../examples/legal_reasoning/prior_summary.json)는 포괄일죄의 추가 범행일과 약식명령 발령일이 같다. `before`가 null이면 `prior.scope_review`로 남고 결론 후보는 비어 있다. true이면 선행 확정재판에 따른 면소를 검토하고 false이면 그 근거로 효력을 확장하지 않는다.

## 입력 계약

`as_of`는 2026-10-02부터 2026-12-24까지다. 연결 모듈도 모두 해당 기준일을 지원해야 한다. `judgment` 아래에 `limitation`, `prior`, `ruling` 중 하나 이상을 넣는다. `ruling`을 생략해도 앞 단계에서 확인된 사유를 모아 보여준다. 단독으로 확인할 때는 다음과 같이 입력한다.

```json
{
  "as_of": "2026-12-24",
  "judgment": {
    "prior": {"kind": "pending", "same_person": true, "relation": "same", "venue": "same"},
    "ruling": {"grounds": ["death_or_dissolution"]}
  }
}
```

위 가상 사례는 이중기소와 피고인 사망 등 복수 사유의 검토 예시다. 서로 다른 재판 형식이 함께 나오면 `competing_forms_review`로 남기고 우선순위는 검수자가 판단한다.

### 공소시효

- `ended`는 범죄행위 종료일, `joint`가 true이면 `last_act`는 공범 전체의 최종행위 종료일이다. 모든 날짜는 YYYY-MM-DD다. `ordinary_law`는 부칙·특별법·신구법을 확인해 일반 규정을 적용할 수 있는지 나타낸다. 확인하지 않은 구법 사건은 자동으로 현행법을 적용하지 않는다.
- `penalty`는 병과·선택형 중 중한 법정형과 형법상 가중·감경 전의 형을 확인해 입력한다. 자유형과 자격정지의 장기는 양의 정수 개월 수인 `maximum_months`로 입력한다. 사형이면 살해 범죄 여부 `killing`과 해당 시 종범 여부 `aider`를 확인한다. 제253조의2 배제 후보에는 기간을 계산하지 않는다.
- `charged`는 실제 기소일이다. 10단계의 기소 처분일과 대조한다. 재정신청이 인용됐으면 공소시효 계산에서는 공소제기결정일을 사용한다. 입력된 신청일과 결정일로 정지 구간을 연결한다. 기각결정일과 확정일은 다를 수 있어 기각 후 재개일은 별도로 확인한다. 공소사실을 변경하면 `revised_penalty`로 변경된 법정형과 당초 기소일을 확인한다.

| penalty | 일반 기간 |
| --- | --- |
| death / life | 25년 / 15년 |
| custody | 장기 120개월 이상 10년, 60개월 이상 120개월 미만 7년, 그 미만 5년 |
| disqualification | 장기 120개월 이상 5년, 60개월 이상 120개월 미만 3년, 그 미만 1년 |
| fine | 5년 |
| detention / minor_fine / confiscation | 1년 |

`stays`는 기소 전 정지 구간의 배열이다. 빈 배열은 정지 사유가 없음을 확인한 경우다. 누락하면 미확인이다. 각 구간은 `start`부터 다시 진행하는 첫날인 `resume` 직전까지로 입력한다. 검수자가 법률상 일 단위 경계를 확인해야 하며 출입국 일시를 자동 변환하지 않는다. 정지가 계속 중이면 재개일을 생략한다. 중복된 날은 한 번만 계산하며 완성 후의 새 사유는 시효를 되살리지 않는다.

| kind | 추가 확인 |
| --- | --- |
| accomplice | `relation`에서 공범 인정은 joint, 대향범은 opposing, 양벌규정상 사업주와 행위자는 employer, 범죄 증명 없는 무죄는 unproven이다. unknown이면 계산을 보류한다. |
| abroad | `evasion`으로 형사처분을 면할 목적을 확인한다. |
| dismissal / jurisdiction | 종전 기소부터 공소기각·관할위반 확정에 따른 재개일까지 입력한다. |
| petition | 재정신청과 재정결정 확정에 따른 정지 기간을 확인한다. |

`periods.ordinary`는 기소일 또는 기준일 현재 일반 시효 비교다. 초일을 포함하고 주말과 공휴일로 말일을 미루지 않는다. `last_day`는 말일이며 그날은 경계 검토 대상이다. 정지 중에는 말일을 확정하지 않는다. 기소 후 재판이 계속 중이면 `unresolved=true`와 별도 `trial_stays` 배열을 사용한다. 여기에는 국외 도피 목적의 체류만 입력한다. `periods.trial`은 판결 미확정 상태의 25년 비교다.

2007-12-21 전 범죄는 일반 시효 계산을 생략하고 기소 후 구법상 15년을 참고로만 제시한다. 살해 범죄의 2015년 개정 당시 완성 여부, 2024년 국외 체류 정지 규정의 경과조치, 특별법상 피해자 연령과 예외, 여러 개정법이 걸친 사건은 개별 확인한다. 이 도구는 역대 법령을 검색해 적용법을 확정하지 않는다.

### 선행재판과 재판 형식

`prior.same_person`과 `relation`으로 피고인 및 사실의 동일성을 구분한다. 같은 사실은 same, 상상적 경합은 ideal, 포괄일죄는 continuous, 상습범은 habitual, 별개 사실은 distinct다. 유죄·무죄·약식명령은 각각 `kind`에 conviction, acquittal, summary를 사용하고 `final`로 확정 여부를 확인한다. 포괄일죄와 상습범은 최종 사실심 선고일 또는 약식명령 발령일인 `cutoff`와 추가 범행일 `other_act`를 비교한다. 상습범은 종전 심판 범위인 `prior_habitual`도 확인한다.

계속 중인 사건은 pending으로 표시한다. 동일 법원 중복기소는 `venue=same`, 제12·13조로 재판할 수 없는 법원은 barred, 그 밖은 other다. 형식재판·외국판결·범칙금·징벌은 procedural, foreign, notice, discipline으로 구분하고 효력 검토를 보류한다.

`ruling.findings.candidates`에는 후보별 형식·조문·호·사유가 남는다. 아래의 사유 코드는 각 조문의 호 순서다. 별도 사유는 `ruling.grounds` 배열로 입력한다. 10단계의 고소 취소, 처벌불원, 이중기소, 공소취소, 재기소와 11단계의 시효·선행재판 검토에서 나온 후보는 `links`로 추적할 수 있다.

| 형식 | 사유 코드 |
| --- | --- |
| 제326조 면소판결 | prior_final, general_amnesty, expiry, penalty_abolished |
| 제327조 공소기각판결 | no_jurisdiction, grave_illegality, abuse, duplicate, unlawful_refiling, complaint_withdrawn, opposition, invalid_prosecution |
| 제328조 제1항 공소기각결정 | charge_withdrawn, death_or_dissolution, competing_courts, no_alleged_offense |

## 근거와 검증

[형사소송법](https://www.law.go.kr/LSW/lsInfoP.do?lsiSeq=290189) 제12·13조, 제66조, 제248~253조의2, 제262조의4, 제325~329조와 제457조를 참조한다. 공범 범위는 98도4621, 2012도4842, 2024도15290, 공소장변경은 2001도2902, 구법은 [2020도1153](https://www.law.go.kr/precInfoP.do?evtNo=2020도1153), 기판력은 2001도3206과 [2020도3705](https://www.law.go.kr/precInfoP.do?evtNo=2020도3705)를 연결한다.

[기출 점검](INTEGRATED_EVIDENCE.md#legal-choices-전체-점검)에서는 limit, dismiss, final에 각각 20개, 24개, 28개의 잠정 주 쟁점 표식을 사용한다. 개수형 문항은 숫자 선택지 대신 원문에서 ○ 기호로 구분된 각 행을 분석한다. 분할이 불명확하면 보류한다. 파생 ID는 원본 선택지 ID로 사용하지 않는다.
