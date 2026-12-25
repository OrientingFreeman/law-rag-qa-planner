# 고소·고발·수사종결·공소제기 검토

[통합 검토 도구](INTEGRATED_EVIDENCE.md)의 10단계 기능이다. 같은 피의자·피고인, 같은 범죄사실, 같은 신고인과 신청인의 경과를 한 건으로 입력한다. 다른 공범, 다른 고소권자, 별개의 불복 경과는 나누어 검토한다. 검토할 사실과 근거를 제시하며 소추의 적법성, 공소기각 여부, 증거능력이나 기출 정답을 확정하지 않는다.

## 두 사례 실행

저장소 루트에서 실행한다. 그래프의 metadata에서도 같은 검토 결과를 읽을 수 있다.

```bash
python3 -m tools.review_integrated_evidence assess examples/legal_reasoning/prosecution.json
python3 -m tools.review_integrated_evidence assess examples/legal_reasoning/nonreferral.json --graph
python3 -m pytest -q tests/test_prosecution.py
```

- [친고죄 고소부터 공소장변경까지](../examples/legal_reasoning/prosecution.json)에서 항고기각 통지일은 11월 4일이다. 재정신청의 10일째인 11월 14일은 토요일이므로 이 사례의 말일은 16일이다. 법원이 공소제기결정을 했더라도 실제 기소 절차를 따로 확인한다. 변경 전후 사실의 동일성이 없다고 입력했는데 법원이 허가했고 방어 준비 기회도 확인되지 않아 `holds`에 `amendment.identity_review`가 남는다. `identity`와 `preparation`을 모두 true로 바꿔 차이를 볼 수 있다.
- [고발인의 불송치 이의신청](../examples/legal_reasoning/nonreferral.json)에서는 수사준칙상 고발인 요건과 신청 후 처리 여부가 미확인이라 `police.needs_facts`가 남는다. 신청 기간 내라는 사실만으로 자격을 인정하지 않는다. 검사의 불기소처분이나 재정신청을 자동으로 추가하지 않는다.

## 입력과 해석

최상위 `as_of`와 `prosecution` 객체를 사용한다. 아래 키 중 필요한 것만 한 개 이상 넣는다. 예를 들어 `{"as_of":"2026-12-24","prosecution":{"charge":{}}}`로 공소제기에 필요한 질문부터 확인할 수 있다. 열거형의 미확인 값은 `unknown`, 확인 여부는 true, false 또는 null이다. 분기에 맞지 않는 필드, 상충하는 공유 사실, 기준일 이후 발생한 일자는 거부한다.

| 키 | 검토 내용 |
| --- | --- |
| complaint | 고소와 고발, 독립 고소권과 대리, 직계존속 제한, 전속고발, 친고죄의 기간·취소·재고소·공범 간 효력, 반의사불벌죄의 개별 처벌불원 의사를 구분한다. |
| police | 송치와 불송치 시 서류 송부, 통지, 이의신청인 자격과 처리, 검사의 재수사요구를 구분한다. 고발인 예외 요건은 검수자가 `decree_eligible`에 입력한다. |
| disposition | 기소·불기소, 고소·고발인 통지와 청구에 따른 이유 설명, 피의자 통지, 서면 항고를 확인한다. |
| petition | 고소권자로서 고소했는지, 고발이면 형법 제123~126조 해당 여부 및 제126조의 피공표자 의사를 확인한다. 항고기각·예외, 신청 취소, 기각 확정 후 소추, 공소제기결정의 효과를 나눈다. |
| charge | 공소장 제출·부본 송달, 공소사실 특정과 효력 범위, 예단 우려와 이의 시점, 이중기소, 공소취소 후 재기소를 확인한다. |
| amendment | 동일성, 서면·구술 변경과 허가·통지, 방어 준비, 변경 없이 사실을 인정할 수 있는지를 구분한다. |

9단계 `investigation.opening`의 고소·고발 구분은 `complaint.kind`와 공유한다. 고소·고발인 지위는 경찰 이의신청과 재정신청에 연결한다. 함정수사에 따른 기소 절차 문제는 `charge.inducement_review`로 구별한다. 각 단계의 `risks`에는 불충족 사항, `periods`에는 기간, `findings`에는 검토 분기가 남는다. 미확인 사실은 `follow_up`에서 확인한다. 보류 사유가 있으면 결합된 자백의 보강 검토도 유보한다.

## 기간과 한계

기간 객체는 `{"start":"2026-11-04","end":"2026-11-16","holidays":[]}` 형식이다. 초일을 제외하고 월은 달력으로 계산한다. `nominal`은 조정 전 말일이며 `weekend_adjusted`는 토·일요일과 입력한 휴일을 반영한 날짜다. `holidays`는 검수자가 확인한 추가 공휴일 목록이다. 빈 배열은 추가 휴일이 없음을 확인했다는 뜻이다. 공휴일 자료를 생략하고 주말 조정일을 넘겼거나 종료일이 없으면 `within_period`는 null이다.

| 기간 | 시작일과 점검 대상 |
| --- | --- |
| complaint.filing | 일반 친고죄에서 범인을 안 날 또는 불가항력이 사라진 날부터 6개월 |
| police.decision_time / disposition.decision_time | 고소·고발 사건의 경찰 수리일과 검사에게 송치·송부한 날을 구별해 각 3개월 |
| police.notice / police.objection | 서류 송부일부터 통지까지 7일, 통지를 받은 날부터 이의신청까지 3개월. 일반 기간 초과가 확인되면 정당한 사유와 실제 연장 여부를 확인하고 송부일부터 6개월 한도를 별도로 비교한다. |
| disposition.notice / reasons / appeal | 처분일부터 통지까지 7일, 청구일부터 이유 설명까지 7일, 통지를 받은 날부터 항고까지 원칙적으로 30일 |
| petition.filing | 항고기각 통지를 받거나 재기 후 재차 불기소 또는 항고 후 3개월 무처분 사유가 발생한 날부터 10일. 시효 임박 경로인 `expiry`는 시효 완성일을 계산하지 않고 별도 요건과 만료 전날까지 제출했는지 확인한다. |
| petition.court_notice / court_decision | 법원이 신청서를 송부받은 날부터 피의자 통지까지 10일과 결정까지 3개월 |

검토 기준일은 2026-10-02부터 2026-12-24까지다. 연결 모듈의 범위가 더 좁으면 그 범위를 함께 적용한다. 기준일이 없거나 범위 밖이면 `date_review`로 보류한다. 시행일 전부터 진행된 기간은 `transition_review`로 남긴다. 따라서 이 버전에서 이미 3개월 또는 6개월을 넘긴 사례는 모두 경과규정 확인이 필요하다. 특별법, 기간 도과의 구제, 공소시효 정지와 완성일, 재항고, 재수사요구의 세부 기한을 자동 판정하지 않는다.

## 근거와 기출 검증

- [형사소송법](https://www.law.go.kr/LSW/lsInfoP.do?lsiSeq=290189) 제66조, 제223~239조, 제245조의5~8, 제246~248조, 제254~266조, 제298조, 제327~329조 중 해당 조문을 단계별로 연결한다.
- [수사준칙 제53조의2](https://www.law.go.kr/LSW/lsInfoP.do?efYd=20261002&lsiSeq=290263), [공소청법 제57조](https://www.law.go.kr/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1035298851), 형사소송규칙 [제118조](https://www.law.go.kr/법령/형사소송규칙/제118조)와 [제142조](https://www.law.go.kr/법령/형사소송규칙/제142조)를 함께 확인한다.
- 판례는 93도1689, 2005도8976, [2009도7436](https://www.law.go.kr/precInfoP.do?evtNo=2009도7436), 2004도6390, 2006도1667을 쟁점별로 연결한다.

[기출 점검](INTEGRATED_EVIDENCE.md#legal-choices-전체-점검)에서는 문제은행 주제에 맞춰 고소·고발과 [자수](PRINCIPLES_REVIEW.md)는 `complaint`, 수사종결·불복은 `petition`, 공소제기는 `charge`, 공소장변경은 `change`로 묶는다. 개발용 주 쟁점 표식은 각각 36개, 20개, 46개, 54개다. 이 표식은 후보 검출의 회귀 점검에만 쓰며 법적 결론이나 정답을 담지 않는다.
