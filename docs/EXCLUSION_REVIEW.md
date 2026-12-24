# 위법수집증거 검토

유죄 인정에 사용하려는 1차 자료 하나와 그로부터 얻었다고 주장하는 자료 하나를 검토한다. 같은 자료를 여러 단계에서 얻었다면 두 단계씩 나누어 입력한다. `assess`에는 검수한 사실만 입력한다. `audit`은 기출 선지의 표현에서 쟁점 후보를 찾는다. 둘 사이에 자동 변환은 없다. 공개 서비스와 정답 데이터는 변경하지 않는다.

## 예시 실행

저장소 루트에서 실행한다.

```bash
python3 -m tools.review_exclusion assess examples/legal_reasoning/exclusion.json
python3 -m tools.review_exclusion assess examples/legal_reasoning/exclusion.json --graph
python3 -m pytest -q tests/test_exclusion.py tests/test_hearsay*.py tests/test_legal_reasoning_schema.py
```

예시에서는 피의자신문 절차상 위반이 첫 진술을 얻는 데 영향을 미쳤고 적법절차의 실질적 침해도 있었다고 가정했다. 이후 별도 조사에서 두 번째 진술을 자발적으로 했고 증거 사용에 동의했다. 이때도 첫 진술에 대해서는 배제 원칙을 검토한다(`route=exclusion_review`). 두 번째 진술은 첫 진술에 의존했으므로 인과관계의 희석·단절을 확인하는 질문이 남는다(`derivative_route=needs_link_facts`).

검수자가 전체 경위를 검토한 뒤 `derivative.attenuated_or_broken`을 true로 바꾸면 `attenuation_review`, false로 바꾸면 `continuing_link_review`가 된다. 첫 진술의 검토 결과는 그대로다. 각 경로는 검토할 쟁점을 뜻한다. 모든 결과에서 `review_required=true`, `admissibility=null`을 유지한다. `--graph`는 기존 LegalReasoningSchema 형식으로 질문, 사실, 근거를 연결한다. 각 질문의 satisfied는 질문에 대한 긍정 응답을 뜻한다. 예를 들어 violation이 satisfied이면 위반이 있다는 입력이다.

## 입력 기준

기준일은 YYYY-MM-DD 형식의 `as_of`로 입력한다. 형사소송법 제22009호와 통신비밀보호법 제21989호의 시행일인 2026-10-02부터 검토일인 2026-12-23까지로 한정한다. 단, 수사기관의 [압수·수색](SEARCH_SEIZURE_REVIEW.md), [체포·구속·신문](CUSTODY_REVIEW.md), [수사 경계](INVESTIGATION_REVIEW.md)(`collector=investigator`, `method`가 search, arrest, questioning, investigation 중 하나) 단건 검토는 2026-12-24까지 확인했다. 기준일이 없거나 범위 밖이면 두 단계 모두 보류한다(`date_review`). 시행일과 경과규정, 사건별 적용 법률은 따로 확인한다. 불리언은 true, false, null(미확인)을 구별한다. 생략한 불리언은 null이다.

| 입력 | 검토할 내용 |
| --- | --- |
| collector | investigator 수사기관, private 사인, court 법원, unknown 미확인. 법원은 발부와 집행의 주체를 구분하도록 안내한다. |
| method | investigation 수사 개시·검문·유인·신체 조치, search 압수·수색, arrest 체포·구금, questioning 신문, recording 대화 녹음·청취, other 기타, unknown 미확인 |
| violation, caused_collection | 수사기관이 절차를 위반했는지와 그 위반으로 자료를 얻었는지를 구분한다. |
| substantial_infringement, exclusion_defeats_justice, exception_proved | 수사기관의 위반과 인과관계가 있는 경우 차례로 실질적 침해, 배제가 형사사법 정의 실현에 반하는 사정, 검사의 예외 사유 증명을 검토한다. 각각 false, true, true인 경우만 예외 검토로 보낸다. |
| privacy_reviewed, public_interest_reviewed | 사인의 수집에서 사익 침해와 공익을 각각 검토했는지 표시한다. 이익의 우열은 사람이 판단한다. |
| private_conversation_of_others, statutory_authority | recording일 때 비공개 타인 간 대화인지, 법정 허용 근거와 절차가 있는지 확인한다. 전자가 true이고 후자가 false이면 특별법상 사용 금지를 먼저 검토한다. 전기통신 감청 등은 별도 검토한다. |
| evidence_consent | 수집 후 증거 사용 동의가 있으면 주의를 표시한다. 수집 당시의 동의와 구분한다. |
| derivative | 생략하면 첫 자료만 검토한다. 빈 객체를 주면 다음 단계의 질문을 생성한다. |

`derivative` 내부에서 `independently_lawful`은 후속 절차 자체의 적법성이다. false이면 그 위반을 별도 사건으로 검토한다. `later`는 문제 된 수집 이후의 취득인지, `relied_on_primary`는 실제로 첫 자료를 이용했는지다. 이전에 이미 얻은 자료와 별개 경로로 취득한 자료를 구별한다. 실제 의존했다면 개입 사정(`intervening_events`), 진술 여부(`statement`), 진술인 경우 자발성(`voluntary`), 종합 평가(`attenuated_or_broken`)를 기록한다. 시간 경과나 별도 영장만으로 희석 여부를 계산하지 않는다. 진술 내용의 사용 목적과 전문법칙은 [별도 도구](HEARSAY_REVIEW.md)에서 검토한다.

## Legal Choices 연동

두 저장소가 같은 상위 디렉터리에 있고 Legal Choices에 기출 자료가 준비된 경우다. 임시 파일은 명령 종료 시 삭제한다.

```bash
(
  set -e
  workdir=$(mktemp -d)
  trap 'rm -f "$workdir/questions.jsonl" "$workdir/concepts.jsonl"; rmdir "$workdir"' EXIT
  (cd ../Legal_Choices && bash run.sh export-lr) > "$workdir/questions.jsonl"
  (cd ../Legal_Choices && bash run.sh export-concepts) > "$workdir/concepts.jsonl"
  python3 -m tools.review_exclusion audit "$workdir/questions.jsonl" "$workdir/concepts.jsonl" \
    --pilot evaluation/datasets/exclusion_review_pilot.json --summary
)
```

형사소송법에서 primary와 ready가 참이고 concept_id가 illegal인 문항만 release와 question_id로 연결한다. `--summary`를 빼면 선지별 쟁점, 확인 질문, 참고 근거 후보가 나온다. 다른 배포본에서는 `--pilot`과 그 경로를 빼고 실행한다. 기출 정답이나 사용자 풀이 기록은 평가에 쓰지 않는다.

mpm-15168062-20260928의 6문항 24개 선지 중 22개에 주 쟁점을 하나씩 임시로 지정했다. 최초 21개에서 일치했고 명문 규정 표현을 보완한 뒤 22개 모두 후보에 포함됐다. 국외 형사사법공조와 진술 임의성 2개는 별도 검토로 남겼다. 같은 표본에서 규칙을 조정했으므로 독립 평가나 정답률로 해석할 수 없다. 복수 후보의 오탐도 별도 검토가 필요하다. 24개 모두 기준일이 없어 해당 시점의 법 적용을 보류한다.

## 근거 확인

- [형사소송법 제308조의2](https://www.law.go.kr/LSW/lsSideInfoP.do?docCls=jo&joBrNo=02&joNo=0308&lsiSeq=290189&urlMode=lsScJoRltInfoR), [2007도3061 전원합의체](https://law.go.kr/precInfoP.do?precSeq=163971), [2009도10412](https://law.go.kr/LSW/precInfoP.do?evtNo=2009도10412)에서 배제 원칙, 절차 위반의 평가와 예외 사유 증명을 확인했다.
- [2008도11437](https://www.law.go.kr/LSW/precInfoP.do?evtNo=2008도11437), [2008도7471](https://www.law.go.kr/LSW/precInfoP.do?precSeq=124972), [2010도2094](https://www.law.go.kr/precInfoP.do?evtNo=2010도2094)에서 후속 진술, 선행 지문 채취, 위법한 강제연행 후 음주측정과 증거동의의 사례를 확인했다.
- [2010도12244](https://www.law.go.kr/precInfoP.do?evtNo=2010도12244)와 통신비밀보호법 [제14조](https://www.law.go.kr/lsLinkCommonInfo.do?lsJoLnkSeq=1035328205), [제4조](https://www.law.go.kr/lsLinkCommonInfo.do?lsJoLnkSeq=1035328195)를 참고해 사인의 수집과 비공개 타인 간 대화 녹음 문제를 구분했다.
