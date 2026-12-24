# 14단계 재심·비상상고·약식절차·즉결심판

한 사건의 절차 이력과 확인한 사실을 입력해 보류 사유, 누락된 사실, 근거 조문과 판례 후보를 검토한다. 결과는 항상 사람이 확인한다. 유무죄, 증거능력, 재판 확정이나 기출 정답을 자동으로 결정하지 않는다.

## 예시 실행

```bash
python3 -m tools.review_integrated_evidence assess examples/legal_reasoning/retrial.json
python3 -m tools.review_integrated_evidence assess examples/legal_reasoning/extraordinary.json --graph
python3 -m tools.review_integrated_evidence assess examples/legal_reasoning/summary_order.json
python3 -m tools.review_integrated_evidence assess examples/legal_reasoning/immediate_trial.json
python3 -m pytest -q tests/test_special.py
```

| 예시 | 검토할 결과 |
| --- | --- |
| [재심](../examples/legal_reasoning/retrial.json) | 제420조 제5호, 개시결정 확정, 징역 8개월에서 10개월로 높인 안의 제439조 위험 |
| [비상상고](../examples/legal_reasoning/extraordinary.json) | 원판결 법령 위반과 피고인 불이익을 전제로 한 파기 후 다시 판결할 후보 |
| [약식명령](../examples/legal_reasoning/summary_order.json) | 재소자가 11월 11일 소장에게 제출하고 법원에 13일 도착한 청구, 판결로 인한 실효, 벌금 증액 이유 누락 |
| [즉결심판](../examples/legal_reasoning/immediate_trial.json) | 벌금 20만원 경계와 자백보강 특례. 임의성을 거짓으로 바꾸면 배제 검토가 먼저 작동한다. |

## 입력 계약

최상위 `as_of`는 2026-10-02부터 2026-12-24까지다. 전문법칙과 함께 쓰면 공통 범위가 12월 23일까지로 좁아진다. 범위를 벗어나면 전체를 `date_review`로 보류한다. `special`에 아래 한 그룹의 검토 객체를 한 개 이상 넣는다. 객체 안의 모르는 사실은 생략하고, 확인한 논리값에는 JSON의 true 또는 false를 쓴다. 선택한 경로와 양립하지 않는 필드는 오류를 낸다.

| 그룹 | 단계 | 연결 |
| --- | --- | --- |
| 재심 | retrial, opening, rehearing | 청구 사유, 개시결정과 본안. 개시결정 확정 사실을 본안으로 전달한다. |
| 비상상고 | extraordinary | 신청권자·사유·조사 대상·파기 효과 |
| 약식명령 | summary, formal | 발령 요건, 정식재판과 형 변경 |
| 즉결심판 | immediate, formal | 대상·출석·증거 특례, 정식재판 전환 |

`judgment.prior`는 같은 피고인의 구제 대상인 선행재판을 별건에서 대조할 때만 결합한다. 이때 확정 여부와 지원하는 재판 유형을 공유한다. 재심만 검토할 때는 별건의 `judgment`를 넣지 않는다. `links`에서 전달된 사실을 확인한다.

## 재심

`retrial.target`은 conviction, summary, immediate, appeal_rejected, cassation_rejected, acquittal, procedural 중 하나다. `final, benefit, original_court`로 확정, 이익, 관할을 확인한다. 약식명령·즉결심판에는 `conviction_effect`, 항소·상고기각판결에는 `no_lower_retrial`과 제421조 사유 제한이 추가된다.

`actor`는 prosecutor, convicted, representative, family, other 중 하나다. family는 배우자·직계친족·형제자매로 `death_or_disability`를 함께 본다. `repeat`는 none, withdrew_self, withdrew_other, merits_denied, form_denied 중에서 고른다. 취하한 사람과 이유 없음 기각의 재청구 제한 범위를 구분한다. 형식 기각은 `defect_cured`를 확인한다.

| 제420조 | ground | 주요 확인 사항 |
| --- | --- | --- |
| 1·2 | forgery, false_testimony | 위변조 서류·증거물 또는 허위 증언·감정 등의 원판결 증거 사용(basis) |
| 3 | false_accusation | 무고와 유죄 선고의 인과관계(causal) |
| 4 | changed_ruling | 원판결 증거인 재판의 확정적 변경(basis, changed_final) |
| 5 | new_evidence | 발견·제출 가능성, 기존 증거와의 종합, 합리적 의심 |
| 6 | invalid_ip | 열거된 권리의 침해죄와 무효 확정(listed_ip, invalid_final) |
| 7 | official_crime | 직무 관련성, 선고 전 기소와 법원 인식, 검사 전속 청구 제한(official_link, charged_before, court_unaware, induced) |

1·2·3·7호의 `proof`는 criminal, unavailable, insufficient, civil 중 하나다. 제422조의 대체 증명은 unavailable일 때 `substitute`로 확인한다. 5호의 `relief`는 acquittal, menso, exemption, lesser_offense, reduction으로 단순 감형을 구별한다. `novelty`는 undiscovered, unavailable, available, considered 중 하나다. 본인 청구의 `no_negligence`, 기존 증거와 종합한 `combined`, `reasonable_doubt`를 확인한다. 위헌결정은 별도의 unconstitutional 경로에서 `penal_basis, retroactive`를 검토한다.

- `opening`은 청구인 사망(claimant_died), 의견 청취(heard), 결정(decision)을 받는다. form_denial, merits_denial, grant, competing_appeal, competing_cassation, pending을 구분한다. 개시 시 `opening_final`을 확인한다. 제437조 열거 여부는 `immediate_under_437`에 표시한다. 즉시항고를 검토하려면 `appeal.kind=immediate`와 `challenge`를 추가한다.
- `rehearing`의 `status`는 ordinary, deceased, irreversible 중 하나다. 사망·회복 불가능한 심신장애에는 `counsel_present`를 확인하며 `trial.defense`에서 전달할 수 있다. `same_case, partial_joint, special_pardon`으로 별건 추가, 경합범 일부, 특별사면을 점검한다. `result`는 pending, conviction, acquittal, other다. 판결 후 `replacement_final`을 따로 확인한다.
- 유죄이면 [13단계](APPEAL_REVIEW.md)의 simple, before, after 형식을 재사용해 제439조 기준으로 비교한다. 복합형과 일부 경합범의 실질 심리 범위는 사람이 확인한다. 무죄이면 `publication_declined`와 필요한 경우 `published`를 확인한다.

## 비상상고

`extraordinary`에서 `final, written_supreme, within_request`와 `actor`(prosecutor_general, prosecutor, accused, other)를 확인한다. 사실조사 `inquiry`는 none, jurisdiction, acceptance, procedure, merits 중 하나다. `ground`에 따른 효과 후보는 다음과 같다.

| ground | 검토 결과 |
| --- | --- |
| judgment | 원판결이 피고인에게 불이익하면(adverse) 다시 판결하는 retry_case, 그 밖에는 위반 부분 파기 quash_part |
| procedure | 위반 절차 파기 quash_procedure |
| fact_only | 단순한 전제사실 오인 위험 |
| unfounded | 기각판결 dismiss |

`retry_case`는 제446조 제1호 단서에 따른 비상상고 판결을 뜻한다. 제420조의 재심 개시와 구별한다.

## 약식명령과 즉결심판

- `summary`는 prosecutor, indictment, materials와 penalty(fine, minor_fine, confiscation, detention, prison, other), suitable을 확인한다. 부적합하면 공판절차 검토로 돌리고 그렇지 않으면 contents와 served를 묻는다.
- `immediate`는 chief, materials, penalty(fine, minor_fine, detention, other), suitable을 받는다. 벌금은 원 단위 양의 정수 amount로 비교한다. 부적합하면 기각 후 송치(referred)를 확인한다. mode는 present, absent, papers로 각각 고지·변명 기회(notice), 필요시 불출석 허가(permitted), 서면 근거(paper_basis)를 본다. 선고·고지는 pronouncement다.
- 즉결심판에서는 형사소송법 제310조, 제312조 제3항, 제313조 특례를 구분한다. 본인의 자백이라도 임의성 심사는 유지한다. 다른 사람의 경찰 진술조서에 제312조 제3항 예외를 일괄 적용하지 않는다. 특례 검출도 검수 대상이다.

### 정식재판 청구

`formal.source`는 summary 또는 immediate다. 앞 단계가 있으면 자동 전달한다. `actor`는 accused 또는 약식명령의 prosecutor, 즉결심판의 chief다. `state`는 filed(접수), accepted(적법한 공판 전환 확인), judgment(판결), withdrawn, rejected, expired, waived 중 하나다.

- 처음 세 상태는 [기간 객체](APPEAL_REVIEW.md)의 period와 extension을 받는다. 약식은 trigger_verified, written_original, notified를 확인한다. 즉결은 피고인의 to_chief, forwarded 또는 경찰서장의 favorable, approved, to_judge를 확인한다. 판사의 기록 송부기간은 선택 항목 transfer로 대조한다.
- filed 단계에서는 적법한 공판 전환을 보류한다. accepted와 judgment에서 일반 공판의 증거 규칙으로 전환한다. 약식명령의 형 변경은 `appeal.kind=formal`과 `sentence`를 조합한다. 기간은 한 번만 입력한다.
- 취하는 before_judgment, 기각은 rejection_final을 확인한다. all_resolved는 다른 유효한 청구가 없고 해당 확정 사유가 충족되는지에 관한 확인이다. 즉결심판 정식재판청구 기각 후 효력은 별도 검토한다. 청구만으로 실효를 추정하지 않는다.

## 근거와 범위

[형사소송법 제4편](https://www.law.go.kr/LSW/lsInfoP.do?lsiSeq=290189), [즉결심판에 관한 절차법](https://www.law.go.kr/LSW/lsInfoP.do?lsiSeq=290641), [형사소송규칙 제170조](https://www.law.go.kr/법령/형사소송규칙/제170조), [헌법재판소법 제47조](https://www.law.go.kr/법령/헌법재판소법/제47조)를 기준으로 한다. 판례 노드는 2005모472, 2014모739, 2018도20698, 2011도1932, 2018오2, 2017도10368, 2005모552의 원문 링크와 검토 쟁점을 담는다.

공휴일 자료, 원판결과 새 증거의 증명력, 위헌결정의 소급 범위는 직접 확인해 입력한다. 다른 특별법에 따른 재심, 형사보상과 명예회복의 독립 절차는 포함하지 않는다. [기출 검수 및 서버 테스트](INTEGRATED_EVIDENCE.md)를 참고한다.
