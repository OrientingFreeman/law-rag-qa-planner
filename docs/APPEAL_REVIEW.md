# 13단계 상소·항고와 형의 변경

한 번에 한 피고인, 같은 불복 대상 부분, 하나의 불복 경로를 검토한다. 심급·공소사실·당사자별로 상소 범위가 다르면 입력을 나눈다. 실제 사건의 기한, 재판 확정, 상소 적법성 또는 기출 정답을 확정하지 않는다.

## 실행과 해석

```bash
python3 -m tools.review_integrated_evidence assess examples/legal_reasoning/appeal.json
python3 -m tools.review_integrated_evidence assess examples/legal_reasoning/objection_order.json --graph
python3 -m tools.review_integrated_evidence assess examples/legal_reasoning/quasi_appeal.json
python3 -m pytest -q tests/test_appeal.py
```

첫 예시는 11월 2일 선고 후 재소 피고인이 9일 소장에게 항소장을 제출하고 11일 법원에 도착한 경우다. 항소장 제출일과 기록송부기간의 시작일이 다르다. 11월 17일 기록접수통지에 따른 이유서 기본 말일은 12월 7일이다. 같은 유죄 부분에 대한 검사 항소가 이유 미제출로 결정 기각될 경우라는 사실을 별도로 확인했으므로 12개월에서 14개월로 변경한 안에 `appeal_sentence.procedure_risk`가 붙는다. `after.amount`만 12로 바꾸면 이 보류가 사라진다.

두 번째는 공소기각결정 후보와 즉시항고가 연결되나 제기일이 기본기간을 넘긴 사례다. 세 번째는 수사기관의 변호인 참여 처분을 다루며 법관 재판에 관한 준항고기간을 넣지 않는다.

## 입력

최상위 `as_of`는 2026-10-02부터 2026-12-24까지다. 다른 모듈을 결합하면 공통 검토 구간만 사용한다. 최상위 `appeal`에 `kind`와 아래 검토 객체를 하나 이상 넣는다. 사용하지 않는 경로의 필드는 생략한다. 참·거짓은 JSON boolean으로 기재하고 미확인 사실은 생략한다. 빈 단계는 확인 질문을 만든다. 결과의 단계 이름에는 `appeal_`이 붙는다.

| kind | 대상 | 입력 객체 |
| --- | --- | --- |
| appeal, cassation | 항소, 통상 상고 | standing, filing, brief, recovery, withdrawal, scope, remand, sentence |
| formal | 약식명령에 대한 정식재판 청구 | filing, recovery, sentence |
| ordinary, immediate, reappeal | 보통항고, 즉시항고, 재항고 | challenge, standing, withdrawal. 뒤 두 종류는 recovery도 지원 |
| preservation | 증거보전청구 기각에 대한 항고 | challenge, standing, withdrawal |
| judge, investigator | 법관 재판 또는 수사기관 처분에 대한 준항고 | challenge |

### 기간과 제출 방법

기간 객체는 `{"start":"2026-11-02","end":"2026-11-09","holidays":[]}` 형식이다. 일 단위 기본기간에 초일을 제외하고 토요일·일요일과 명시한 공휴일을 말일에서 넘긴다. 공휴일을 자동 조회하지 않는다. 빈 배열은 해당 공휴일이 없음을 확인했다는 뜻이다. 목록 없이 기본 말일을 초과하면 지각 여부를 보류한다. 종료일 생략은 미확인이다. `extension`은 거리 등 연장·특례 가능성이며 참이면 기본 계산만 남기고 보류한다. 시행일을 넘나드는 사건은 부칙 검토가 필요하다.

- `filing`에서 `trigger_verified`, `written_original`, `extension`, `period`를 확인한다. 항소·상고는 선고 또는 고지, 정식재판은 약식명령 고지부터 기본 7일이다. 판결 등본 수령일과 구별한다.
- `brief`의 `forwarding`은 상소장 법원 접수부터 기록 송부까지 14일, `reasons`는 기록접수통지부터 이유서 제출까지 20일, `answer`는 부본 등 송달부터 답변까지 10일이다. 첫 항목과 마지막 항목은 선택적이다. 상고심 답변은 임의 제출로 표시한다. `notified`, `extension`, 제출했다면 `appellate_court`를 확인한다. 공판의 `defense`와 연결 시 필요적 변호 등의 경우 `counsel_notice`로 선정과 재통지를 확인한다. 여러 통지 중 기준일 선정과 통지 전 제출은 별도 검토한다.
- 이유서가 늦거나 제출일을 모르면 `in_petition`으로 상소장 이유 기재를, 항소심에 한해 `official_inquiry`로 직권조사사유를 확인한다. 미제출 자체를 확인했다면 종료일 없이 `not_filed`를 참으로 둔다. 단순 누락과 구별한다.
- 재소 피고인의 항소·상고, 기간이 있는 항고, 이유서, 해당 상소권회복은 기간 객체에 `warden`으로 소장 또는 직무대리자에게 실제 낸 날을 추가할 수 있다. 원래 `end`는 법원 접수일로 유지하여 출력의 `court_receipt`에 옮긴다. 약식명령에 대한 피고인의 정식재판청구서에도 대법원 2005모552에 따라 준용한다. 회복청구서의 경우에는 적용 근거를 별도로 확인한다.
- `recovery`는 `without_fault`, `public_notice`와 해당 시 `service_reviewed`, `substantiated`, `written_original`, `simultaneous`, `extension`을 확인한다. `period.start`는 책임질 수 없는 사유가 해소된 날이다. 원래의 지각 기록을 지우지 않는다. 회복 허부 결정에 대한 불복 및 별도 집행정지를 검토한다.

### 불복의 주체와 범위

- `standing.actor`는 accused, prosecutor, representative(법정대리인), relative(배우자·직계친족·형제자매), counsel(원심 대리인·변호인), recipient(결정을 받은 제3자), other다. 주문 불복과 이익, 재상소 제한을 `operative, interest, no_bar`로 구별한다. 대리인 등은 `for_accused`, 제341조 대상은 `no_opposition`도 확인한다.
- `withdrawal`의 `actor`와 `action`(waive, withdraw), `form`(written, oral_in_court), `venue`(original, appellate)를 기재한다. 경로에 따라 `has_rep, rep_consent_or_exception, not_capital_or_life, express_consent, recorded, before_transfer`를 확인한다. 포기와 취하의 권한, 명시적 동의와 기록 송부 전후를 나눈다.
- `scope.part`는 challenged, inseparable, separable 중 하나다. 불가분이면 `in_dispute`로 공방 대상인지 별도로 확인한다. `included`와 `affects`로 주장과 직권심판 가능성을 나눈다. 상고는 `ground`를 law, change(판결 후 형의 폐지·변경 또는 사면), retrial, fact, sentence, other 중에서 선택한다. 사실오인·양형부당은 `threshold`(실제 선고가 사형·무기 또는 징역·금고 10년 이상), `serious`를 추가한다.
- `remand`는 파기이유에 해당하는지(`ground`), 증거관계 변동(`changed`)과 공소사실 변경으로 인한 전제 변동(`charge_changed`)을 나눠 기속력 범위를 재검토한다.

### 형의 비교

`sentence.position`은 defense, prosecutor_for_accused, prosecution, both 중 하나다. 항소심에서만 prosecution_rejected와 `rejection_verified`로 해당 부분의 검사 항소가 이유 미제출로 결정 기각될 경우를 구분한다. 검사의 불이익 불복이 남거나 양측의 범위가 복잡하면 형 비교를 보류한다. 정식재판은 defense, prosecution, both만 받는다.

`simple`이 참이면 `before`와 `after` 각각에 `{"kind":"prison","amount":12}`(유기징역 실형 월수) 또는 `{"kind":"fine","amount":500000}`(벌금 원)을 넣는다. 피고인이 정식재판을 청구했다면 벌금 증액 시 `reasons_given`으로 판결서의 양형 이유를 확인하고 형종 상향과 구별한다. 집행유예, 선고유예, 환형유치, 몰수·추징, 부정기형, 병합 등은 `simple`을 거짓으로 둬 주문 전체의 실질 비교를 남긴다.

### 결정과 처분

`challenge`는 항고·준항고 선택 시 자동으로 열린다. `judgment.ruling`과 함께 입력할 때는 같은 제1심 재판을 전제한다. 공소기각결정 후보는 즉시항고, 공소기각판결·면소판결 후보는 항소와 대조한다. 재판 형식 후보만으로 실제 재판이나 당사자의 상소이익을 확정하지 않는다.

| 경로 | 확인할 사실 | 기본기간과 집행정지 |
| --- | --- | --- |
| ordinary | original, permitted, benefit | 고정기간 없이 실익 확인, 별도 정지결정 검토 |
| immediate | original, express | 고지부터 7일, 법정 정지 원칙 |
| reappeal | original, higher_order, legal_error | 즉시항고 방식, 재판에 영향을 미친 법령 위반 검토 |
| preservation | original, rejected | 제184조 제4항에 따른 3일, 정지 별도 검토 |
| judge | authority, affiliated, subject | 고지부터 7일, 제416조 제1항 제4호만 법정 정지 |
| investigator | authority, written_venue, subject | 제416조의 7일 미적용, 별도 정지결정 검토 |

기간이 있으면 `period`와 `extension`을 추가한다. 준항고 `subject`는 detention, seizure, return, other 중 하나 또는 법관의 recusal(기피신청 기각), bail, appraisal(감정유치), witness_cost(증인 등 과태료·비용배상), 수사기관의 participation(변호인 참여)이다. 법원의 결정, 법관의 재판, 수사기관의 처분, 불기소 검찰항고를 구별한다. 특별법상 예외와 실제 정지결정은 별도 확인한다.

## 근거와 한계

[형사소송법 제22009호](https://www.law.go.kr/LSW/lsInfoP.do?lsiSeq=290189) 제66·67·184·328조, 제338~419조 관련 규정, 제453·457조의2·458조, [형사소송규칙 제156조의2](https://www.law.go.kr/법령/형사소송규칙/제156조의2), [법원조직법 제8조](https://www.law.go.kr/법령/법원조직법/제8조)를 참조한다.

판례는 [92모21](https://www.law.go.kr/LSW/precInfoP.do?precSeq=604753), [2015도7821](https://www.law.go.kr/LSW/precInfoP.do?precSeq=179196), [2005모507](https://www.law.go.kr/LSW/precInfoP.do?evtNo=2005모507), [2004도5014](https://www.law.go.kr/LSW/precInfoP.do?precSeq=83543), [2001도1314](https://www.law.go.kr/LSW/precInfoP.do?evtNo=2001도1314), [98도2111](https://www.law.go.kr/LSW/precInfoP.do?precSeq=117090), [2004도6784](https://www.law.go.kr/LSW/precInfoP.do?precSeq=83566)를 연결한다. 마지막 판례는 주문 전체 비교에 한정한다. 구법상 정식재판 법리를 현행 형종 상향 제한에 그대로 대입하지 않는다.

비약적 상고, 특별법별 불복 절차와 재심 본안, 복합형의 경중은 자동 분류 범위 밖이다. Legal Choices의 appeal, worse, period는 선지별 검수 질문을 제안한다. 기출의 출제 시점 법령과 판례를 따로 확인한다. [통합 검사와 서버 검증](INTEGRATED_EVIDENCE.md)을 따른다.
