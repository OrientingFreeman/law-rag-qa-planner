# 압수·수색과 영장주의 검토

사법경찰관의 압수 한 건과 그 자료에서 파생됐다고 주장하는 후속 증거 한 건을 로컬에서 검토한다. `assess`는 검수자가 확인한 사실을 사용한다. `audit`은 기출 선지에서 검토 질문과 근거 후보만 찾는다. 두 기능 모두 정답·적법성·증거능력을 확정하거나 문제은행을 수정하지 않는다.

## 실행

저장소 루트에서 실행한다.

```bash
python3 -m tools.review_search_seizure assess examples/legal_reasoning/search_emergency.json
python3 -m tools.review_search_seizure assess examples/legal_reasoning/search_digital.json --graph
python3 -m pytest -q tests/test_search_seizure.py tests/test_exclusion.py
```

- 긴급체포 예시는 압수가 체포 후 86,400초, 검사의 영장 청구가 172,801초다. 청구가 한도보다 1초 늦어 `risks`에 `request`가 남는다. 발부 여부로 청구 시각을 추정하지 않는다.
- 전자정보 예시는 별건 탐색 전에 별도 영장을 받았지만 그 절차의 참여 기회를 주지 않은 상황이다. `separate_rights`가 표시된다. 예시에 입력한 검수자의 위법·인과관계·실질적 침해 판단으로 `exclusion_review`가 나온다. 후속 증거는 인과관계 희석·단절 판단이 빠져 `needs_link_facts`에 남는다. `collection`을 빼면 최초 수집의 위법 판단도 미확인으로 돌아간다.

## 한 건의 입력

`as_of`는 법 적용 기준일이다. 형사소송법 제22009호의 2026-10-02부터 2026-12-24까지 검토한다. 날짜 누락이나 범위 밖은 `date_review`로 두고 두 단계 모두 근거 적용을 보류한다. 개별 사건의 경과규정과 판례 시점은 별도로 검토한다. 시험 연도로 기준일을 채우지 않는다.

`basis`에는 주장하는 근거 하나를 입력한다. 복수 근거가 경합하면 같은 압수에 대해 따로 실행한다. 불리언은 true, false, null(미확인)을 구분하며 생략하면 미확인이다. 압수 필요성은 `necessary`, 목록의 특정 및 교부는 `inventory`로 기록한다.

| basis | 검토할 사실 |
| --- | --- |
| warrant | 제215조 제2항의 혐의와 발부 절차(issued), 집행 범위(within_scope), 객관적·인적 관련성(objective_link, personal_link), 제시와 사본 교부의 대상 및 예외를 반영한 준수 여부(presentation, copy), 통지(notice)와 참여 기회(participation). 통지하지 않은 때에만 notice_exception을 확인한다. |
| arrest_scene | 제216조 제1항 제2호에 따른 체포·구속의 적법성(lawful_arrest)과 현장 범위(at_arrest). 타인의 주거에서 체포 대상자를 찾는 제1호는 제외한다. |
| emergency_arrest | 제217조 제1항의 긴급체포(lawful_arrest), 물건의 소유·소지·보관(held_by_arrestee), 긴급성(urgent), 체포부터 압수까지 24시간(seizure_seconds). |
| crime_scene | 제216조 제3항의 범행 중·직후 장소(at_crime), 사전영장을 받기 어려운 긴급성(urgent), 지체 없는 사후 절차(post_prompt)와 발부(post_issued). 48시간으로 대체하지 않는다. |
| voluntary | 제218조의 제출 권한(eligible_holder), 임의성(voluntary), 제출 범위 준수(submitted_scope). 체포현장이라도 제출 근거를 따로 검토한다. |
| abandoned | 제218조 유류물의 권리 포기나 객관적 외관(rights_relinquished)을 검토한다. 매체는 digital에 빈 객체만 허용하고 일반적인 선별·참여 판단을 유보한다. |
| unknown | 절차의 근거부터 질문한다. |

체포현장·긴급체포 경로는 계속 압수할 필요(`continued`)가 있을 때 제217조 제2항의 지체 없는 사법경찰관 신청(`prompt_application`), 체포부터 검사의 청구까지 48시간(`request_seconds`), 실제 발부(`post_issued`)를 나눈다. 두 시간 입력은 같은 체포 시점부터 경과한 정수 초다. 경계값은 포함한다. 미발부가 확정되면 `post_issued=false`로 입력하고 즉시 반환(`returned_immediately`)을 검토한다. 심사 중이면 null로 둔다.

### 전자정보와 후속 증거

전자정보를 다루면 `digital`에 객체를 넣는다. 빈 객체는 미확인 상태로 질문을 생성한다. 키를 생략하면 일반 압수만 검토한다.

- 허용 범위 선별(`selected_only`)과 무관정보 보호(`safeguarded`)를 확인한다. 임의제출이면 실질적 지배·관리자 등 참여권자 확인 여부(`controller_checked`)도 묻는다.
- 미선별 원본·전체 복제본을 반출했다면 `offsite=true`로 두고 반출 근거(`removal_justified`)와 반출 후 참여 기회(`offsite_participation`)를 검토한다. 현장에서 선별 압수를 마친 파일만 분석하면 `offsite=false`다.
- 별건 정보의 우연한 발견(`unrelated_found`) 후 추가 탐색 중단(`stopped`)과 재개(`resumed`)를 구분한다. 재개했을 때만 별도 영장(`separate_warrant`)과 새 참여 기회(`separate_participation`)를 묻는다. 별도 절차 자체의 상세 검토는 새 건으로 실행한다.

`route`는 절차상 위험(procedure_risk), 위험과 검수자의 위법 부정이 충돌하는 경우(conflict_review), 미확인 사실(needs_facts), 항목 확인 후 검토(criteria_review)를 나눈다. 분기 질문에 대한 부정 응답은 그 자체로 하자가 아니다. 위험 항목은 `risks`, 추가 질문은 `follow_up`에서 본다.

`collection`에는 [위법수집증거 검토](EXCLUSION_REVIEW.md)의 사실만 넣는다. 날짜, 수집 주체, 수집 방법은 상위 입력과 수사기관의 압수·수색으로 고정된다. 위법 여부(`violation`)는 검수자가 직접 입력한다. `exclusion_route`와 `derivative_route`는 각각 최초 수집과 후속 증거의 검토 경로다. 모든 경로에서 `review_required=true`, `admissibility=null`을 유지한다.

## Legal Choices 기출 점검

```bash
(
  set -e
  workdir=$(mktemp -d)
  trap 'rm -f "$workdir/questions.jsonl" "$workdir/concepts.jsonl"; rmdir "$workdir"' EXIT
  (cd ../Legal_Choices && bash run.sh export-lr) > "$workdir/questions.jsonl"
  (cd ../Legal_Choices && bash run.sh export-concepts) > "$workdir/concepts.jsonl"
  python3 -m tools.review_search_seizure audit "$workdir/questions.jsonl" "$workdir/concepts.jsonl" \
    --pilot evaluation/datasets/search_seizure_review_pilot.json --summary
)
```

형사소송법에서 primary와 ready가 참인 search 문항을 배포본과 문항 ID로 연결한다. 다른 배포본은 `--pilot`과 그 경로를 뺀다. 개별 질문은 `--summary`를 빼고 본다. 주거주 참여와 야간집행은 기출 쟁점 후보로만 제공한다.

mpm-15168062-20260928의 14문항 56개 선지 중 49개에서 잠정 주 쟁점이 모두 후보에 포함됐다. [압수물 처리](PRINCIPLES_REVIEW.md) 6개가 포함된다. 강제채혈·공무상 비밀·영장 형식·공소제기 후 압수 등 범위 밖 7개는 null로 표시했고 후보가 나오지 않았다. 기준일이 없어 56개 모두 시점 검토 대상이다. 같은 표본으로 규칙을 개발했으므로 독립 평가나 정답 정확도로 해석할 수 없다. 추가 후보 전체의 타당성도 검증하지 않았다. 저장소에는 선지 ID와 잠정 분류, 배포본 이름만 남긴다.

## 근거

- [형사소송법 제22009호](https://www.law.go.kr/LSW/lsInfoP.do?lsiSeq=290189) 제106조, 제118조, 제121조부터 제123조, 제125조·제126조, 제129조, 제215조부터 제219조, 제308조의2
- [2017도13458](https://www.law.go.kr/LSW/precInfoP.do?evtNo=2017도13458)의 관련성, [2011모1839](https://www.law.go.kr/precInfoP.do?evtNo=2011모1839)의 반출·별건 절차, [2017도13263](https://www.law.go.kr/precInfoP.do?evtNo=2017도13263)의 선별 완료와 목록
- [2016도348](https://www.law.go.kr/LSW/precInfoP.do?evtNo=2016도348)의 임의제출 범위, [2021도11170](https://www.law.go.kr/LSW/precInfoP.do?evtNo=2021도11170)의 실질적 피압수자, [2021도1181](https://www.law.go.kr/LSW/precInfoP.do?precSeq=241201)의 유류물, [2024도10062](https://www.law.go.kr/LSW/precInfoP.do?precSeq=241797)의 사후영장 기각과 반환
