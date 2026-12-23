# 자백배제와 자백보강 검토

검사가 유죄 입증을 위해 제출한 진술을 **피고인 한 명, 범죄사실 하나, 진술 한 번** 단위로 검토한다. 같은 사람이 수사와 법정에서 두 번 자백했거나 실체적 경합범 여러 죄가 문제되면 각각 입력한다. 검수자가 확인한 사실을 입력하는 `assess`와 기출 선지에서 쟁점만 찾는 `audit`을 분리했다. 자동 채점, 법적 결론 확정, 외부 전송은 하지 않는다.

## 빠른 실행

```bash
python3 -m tools.review_confession assess examples/legal_reasoning/confession.json
python3 -m tools.review_confession assess examples/legal_reasoning/confession.json --graph
python3 -m pytest -q tests/test_confession.py tests/test_exclusion.py tests/test_hearsay*.py tests/test_legal_reasoning_schema.py
```

예시는 앞선 조사에서 임의성이 문제 됐지만 이후 신문에서는 그 영향이 계속되지 않았고 검사가 의문을 해소했다고 가정한다. 현재 신문의 절차 위반은 보고되지 않았다. 자백을 전해 들은 진술은 같은 자백의 전달로 분류한다. 업무 기록은 다른 범죄사실에만 연결된다. 남은 정황증거가 자백의 진실성을 뒷받침하는지 미확인이라 `corroboration_route=needs_facts`와 질문 하나가 남는다.

| 예시에서 바꿀 값 | 예상 결과 |
| --- | --- |
| 세 번째 자료의 supports_truth를 true로 변경 | combined_weight_review. 자백의 신빙성과 전체 증거의 충분성을 검수한다. |
| 세 번째 자료의 supports_truth를 false로 변경 | no_independent_support. 입력된 자료 중 적합한 후보가 없다. |
| pressure_continues를 true로 변경 | exclusion_review. 임의성 입력과 충돌하더라도 보강 단계는 보류한다. |
| collection.violation을 true로 변경 | collection_review. 절차 위반과 취득의 인과관계를 먼저 확인한다. |

`--graph`는 LegalReasoningSchema에 증거수집 질문, 임의성 질문, 자료별 요건과 판례를 기록한다. `satisfied`는 해당 질문에 대한 긍정 응답이다. 모든 결과는 `review_required=true`, `admissibility=null`이다.

## 입력과 검토 순서

불리언은 true, false, null(미확인)을 구분한다. 별도 언급이 없으면 생략한 불리언은 null이다.

1. `as_of`는 YYYY-MM-DD 형식의 법 적용 기준일이다. 형사소송법 제22009호의 시행일 2026-10-02부터 검토일 2026-12-23까지로 한정한다. 누락되거나 범위를 벗어나면 date_review로 보류한다. 부칙과 개별 사건의 적용 시점은 따로 확인한다.
2. `kind`는 대상 피고인 본인의 자백(own), 다른 공범인 공동피고인의 진술(accomplice), 그 밖의 진술(other), 미확인(unknown) 중 하나다. own은 제309조, 그 외 확인된 진술은 제317조의 임의성을 검토한다. 진술의 주체가 불명확하면 분류부터 요청한다.
3. `pressure`는 none, coercion, deception, prolonged_custody, promise, prior, other, unknown 중 하나다. 현재의 의심 사유와 진술 사이에 인과관계가 없음이 명백하면 `clear_no_link=true`로 입력한다. promise에서는 강요·위계나 이익 교환이 있었는지 `promised_benefit`으로 확인한다. prior는 이전에 임의성 없는 진술이 있었던 경우다. 같은 취지의 후속 진술에 그 심리상태가 계속됐는지를 `pressure_continues`로 검토한다.
4. `voluntary`는 이번 진술의 임의성이 확인되었는지에 관한 검수 결과다. 구체적인 의심 사유가 있으면 `prosecutor_resolved`로 검사가 의문을 해소했는지도 확인한다. 임의성 미확인, 강압의 지속, 증명 실패 등은 보강자료가 있어도 먼저 검토한다.
5. `collection`은 선택 입력이다. [위법수집증거 도구](EXCLUSION_REVIEW.md)의 investigator 및 questioning 조합으로 현재 신문 하나만 연결한다. 내부 기준일은 바깥 값을 상속한다. 다른 기준일이나 derivative를 넣으면 거부한다. 수집에 문제가 남으면 보강 단계로 넘어가지 않는다. 이 항목을 생략해도 `other_requirements_met`으로 수집 적법성과 [전문법칙](HEARSAY_REVIEW.md) 등 나머지 증거능력 요건을 별도로 확인해야 한다.
6. 본인의 자백에 대해 `procedure`가 trial, simplified_trial, summary_order이면 보강 검토를 진행한다. immediate는 즉결심판의 제310조 적용 예외만 표시한다. unknown이면 절차 확인을 요청한다.
7. `support`는 보강자료 목록이다. 누락 또는 null은 목록 미확인, 빈 배열은 제시한 보강자료가 없다는 뜻이다. 각 자료의 `kind`와 아래 요건을 입력한다.

| 자료 종류 | 확인할 사항 |
| --- | --- |
| repeated_confession, retelling | 본인의 자백 반복, 그 내용을 그대로 전해 들은 진술. 직접 관찰한 별도 사실은 분리한다. |
| accomplice | 공범인 공동피고인의 진술. 대법원은 상호 보강 가능성을 인정한다. 공범이 책임을 전가할 위험 때문에 독립성을 부정하는 견해도 있어 신빙성을 별도로 검토한다. |
| business_record | 업무상 계속 작성한 기록과 범행을 사후에 인정한 문서를 구분한다. |
| observation, registration | 직접 목격한 내용이나 등록 사실이 해당 자백과 연결되는 경위를 확인한다. |
| circumstantial, other | 간접증거나 그 밖의 독립된 자료도 개별 검토한다. |

단순 반복·전달을 제외한 각 자료에 대해 증거능력(usable), 독립성(independent), 이 범죄사실과의 연결(same_charge), 자백의 진실성을 뒷받침하는지(supports_truth)를 입력한다. 하나라도 false이면 해당 후보를 제외한다. 미확인 자료가 남으면 이미 후보가 있더라도 추가 질문을 표시한다. 후보의 수로 전체 증명력을 판단하지 않는다.

## Legal Choices 검증

같은 상위 폴더에 기출 데이터를 준비한 Legal_Choices가 있을 때 실행한다.

```bash
(
  set -e
  workdir=$(mktemp -d)
  trap 'rm -f "$workdir/questions.jsonl" "$workdir/concepts.jsonl"; rmdir "$workdir"' EXIT
  (cd ../Legal_Choices && bash run.sh export-lr) > "$workdir/questions.jsonl"
  (cd ../Legal_Choices && bash run.sh export-concepts) > "$workdir/concepts.jsonl"
  python3 -m tools.review_confession audit "$workdir/questions.jsonl" "$workdir/concepts.jsonl" \
    --pilot evaluation/datasets/confession_review_pilot.json --summary
)
```

형사소송법에서 primary와 ready가 참이고 concept_id가 confession인 문항만 연결한다. 다른 배포본이면 `--pilot`과 그 경로를 뺀다. 선지별 질문을 확인하려면 `--summary`를 뺀다.

mpm-15168062-20260928에서 2012·2014·2015·2016·2022·2025년 6문항 24개 선지의 잠정 주 쟁점이 모두 후보에 포함됐다. 해당 표본을 보고 작성한 규칙이며 독립적인 정확도 평가, 추가 후보의 오탐 평가, 정답 검증에는 사용할 수 없다. 기준일이 모두 비어 있어 법 적용은 전부 보류한다. 평가 파일에는 배포명과 선지 ID별 임시 분류만 포함한다.

## 법령·판례

- [형사소송법 제309조](https://www.law.go.kr/법령/형사소송법/제309조), [제310조](https://www.law.go.kr/법령/형사소송법/제310조), [제317조](https://www.law.go.kr/법령/형사소송법/제317조), [즉결심판에 관한 절차법 제10조](https://www.law.go.kr/LSW/lsInfoP.do?ancYnChk=0&chrClsCd=010202&efYd=20261002&lsiSeq=290641)
- [2012도9879](https://law.go.kr/LSW/precInfoP.do?precSeq=181034), [2010도3029](https://law.go.kr/LSW/precInfoP.do?evtNo=2010도3029), [2010도14720](https://www.law.go.kr/LSW/precInfoP.do?evtNo=2010도14720), [2004도7900](https://www.law.go.kr/LSW/precInfoP.do?evtNo=2004도7900)에서 강압의 지속과 임의성 증명을 확인했다.
- [84도2252](https://www.law.go.kr/precInfoP.do?precSeq=99921), [83도712](https://www.law.go.kr/precInfoP.do?evtNo=83도712)에서 인과관계와 약속의 구체적 경위를 확인했다.
- [90도1939](https://law.go.kr/LSW/precInfoP.do?precSeq=601791), [2007도10937](https://www.law.go.kr/precInfoP.do?precSeq=85556), [2017도17628](https://www.law.go.kr/LSW/precInfoP.do?precSeq=193122)에서 공범 진술, 자백 전달, 경합범과 보강 정도를 확인했다.
- [94도2865](https://www.law.go.kr/LSW/precInfoP.do?evtNo=94도2865), [2019도13290](https://www.law.go.kr/LSW/precInfoP.do?precSeq=210557), [2000도2365](https://www.law.go.kr/LSW/precInfoP.do?precSeq=79940)에서 업무 기록, 직접 목격, 자동차등록증의 사례를 확인했다.
