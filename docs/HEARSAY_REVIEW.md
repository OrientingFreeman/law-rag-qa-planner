# 전문법칙 검토 도구

공판 외 진술을 한 가지 입증 목적으로 사용하는 상황을 다룬다. 한 자료가 여러 용도로 쓰이면 각각 입력한다. 참고할 쟁점을 찾는 단계와 검수한 사실을 평가하는 단계를 분리한다. 실행에 모델, 네트워크, 원문 파일은 필요하지 않다. 공개 API나 기존 평가셋, 출제 당시 정답을 바꾸지 않는다.

## 빠른 실행

저장소 루트에서 실행한다.

```bash
python3 -m tools.review_hearsay assess examples/legal_reasoning/hearsay.json
python3 -m tools.review_hearsay assess examples/legal_reasoning/hearsay.json --graph
python3 -m pytest -q tests/test_hearsay.py tests/test_legal_reasoning_schema.py
```

예시는 사법경찰관이 작성한 참고인 진술조서에 다른 사람의 말이 들어 있는 경우다. 처음에는 어떤 말을 들었다는 점을 보이기 위해 냈지만 최종적으로 그 말이 사실이라는 추론에 쓴다. 조서 쪽 요건을 갖추어도 인용된 말의 원진술자가 진술할 수 있는지 모르면 `needs_facts`와 질문 하나가 남는다. 이때 `availability`를 `available`로 바꾸면 해당 경로는 `not_met`, `unavailable`로 바꾸면 `candidate`가 된다. `reused_for_truth`를 false로 바꾸면 같은 자료라도 이 용도에서는 `outside_rule`이 된다.

`--graph`는 기존 LegalReasoningSchema의 요건, 사실, 보충 질문, 법적 근거 노드를 사용한다. 모든 노드는 검수 대기 상태다. 법령 링크는 현행 조문으로 이동할 수 있어 적용 시점과 부칙을 따로 확인한다. 검토 범위는 법률 제22009호 시행일 2026-10-02부터 검토일 2026-12-23까지로 고정했다. 시점이 없거나 범위를 벗어나면 `date_review`로 보류한다. 종전 검사 작성 조서에 현행 사법경찰관 규정을 대입하지 않는다.

## 사실 입력

| 필드 | 입력 의미 |
|---|---|
| as_of | 검토 기준일 YYYY-MM-DD. 출제연도나 사건일로 임의 대체하지 않는다. |
| purpose | truth는 내용의 진실성, utterance는 발언의 존재, circumstance는 진실성과 독립된 정황, unknown은 미확인 |
| reused_for_truth | 최종 추론이 진실성에 의존하면 true. 정황으로만 쓰면 false. 누락하면 판단을 유보한다. |
| form | 아래 표에서 검토할 경로를 하나 고른다. |
| original | accused는 해당 피고인 본인, other는 그 외 사람. 공범 관계나 특수한 지위가 다투어지면 unknown으로 둔다. |
| availability | available, denied_in_court, refused, abroad_only, unavailable, unknown. unavailable은 법정 사유를 별도로 검토해 입증된 경우에만 쓴다. |
| exceptional_refusal | 제314조 증언거부 관련 특별한 사정이 없음을 확인한 경우 false. true여도 자동 충족되지 않는다. |
| lawful, contents_accepted | 조서 작성의 적법성, 내용 인정. 단순히 진술대로 기록됐다는 확인과 구분한다. |
| accurate, cross_opportunity | 법에서 정한 방식으로 기록의 동일성이 증명됐는지, 실질적 신문 기회가 있었는지 |
| record_reliable, reliable | 사법경찰관 조서상 진술의 특신상태, 전달되는 원진술 또는 제314조 대상 진술·작성의 특신상태. 각각 독립적으로 입력한다. |
| consent | 동의가 있으면 별도 검토. 미확인 시 제318조를 표시하고 동의에 의존하지 않는 경로만 확인한다. |

불리언은 true, false, null을 구분한다. 법적 평가가 필요한 입력은 검수자가 판단한다. 일반 증거능력, 증명력, 임의성, 위법수집, 탄핵 목적은 자동 판단하지 않는다.

| form | 검토 범위 |
|---|---|
| oral | 피고인 아닌 사람이 법정에서 직접 들었던 말을 전하는 상황. 제316조 제1항과 제2항 구별 |
| police_record | 사법경찰관이 작성한 해당 피고인의 피의자신문조서 또는 참고인 진술조서. 제312조 제3항과 제4항 구별 |
| record_of_oral | 사법경찰관이 참고인의 전문진술을 기록한 경우만 지원. 바깥 조서와 안쪽 진술을 각각 검토한다. original은 안쪽 말의 주체다. |
| document_314 | 제312·313조의 적용 대상이고 다른 기초 요건을 검토한 서류에 한해 진술 불능과 특신상태를 별도 검토한다. |
| repeated_oral, record_of_repeated_oral | 재전문진술과 이를 기재한 조서. 개별 예외 반복 적용을 막고 보류한다. |
| private_document, other, unknown | 사인 작성 문서, 법원 조서, 특수 자료 등은 쟁점만 표시하고 개별 검토한다. |

## Legal Choices v0.5 연결

두 저장소를 같은 상위 디렉터리에 두었다고 가정한다. 출력은 개인 작업 디렉터리에 둔다.

```bash
workdir=$(mktemp -d)
(cd ../Legal_Choices && bash run.sh export-lr) > "$workdir/questions.jsonl"
(cd ../Legal_Choices && bash run.sh export-concepts) > "$workdir/concepts.jsonl"
python3 -m tools.review_hearsay audit "$workdir/questions.jsonl" "$workdir/concepts.jsonl" --pilot evaluation/datasets/hearsay_review_pilot.json --summary
```

개별 결과는 마지막 인수인 `--summary`를 빼면 보인다. 새 배포본은 `--pilot`과 그 경로를 빼고 실행한다. release와 question_id로 연결하며 primary, ready가 참인 형사소송법 hearsay 문항만 검토한다. 누락, 중복, 해석 불가능한 조합은 오류로 종료한다. ○× 배열은 지문에서 독립된 항목을 꺼내 derived ID를 붙인다. 이 ID는 원래 선지에 대한 쓰기 키로 사용할 수 없다.

후보는 표현 규칙으로 찾는다. 오답 선지에 포함된 법적 주장, 명시적 조문 인용, 함께 제시된 사례는 사실 입력으로 자동 변환되지 않는다. 후보 확인 후 원문과 공통 지문을 함께 검토해 사실 입력을 별도로 작성한다. `as_of`가 없으면 모든 결과에 날짜 검토 표시가 붙는다.

검토용 파일에 담긴 44개 라벨은 개발 중 작성한 임시 주쟁점이다. 37개에 하나씩 지정했으며 7개는 범위 밖이다. 후보 목록에 주쟁점이 포함됐는지 검사한다. 이 샘플에서 나온 오류로 규칙을 수정했으므로 미지 사례 성능, 법률 정답률, 모든 추가 후보의 적합성은 평가되지 않았다.

## 확인한 1차 자료

- [형사소송법 제310조의2](https://www.law.go.kr/lsLinkCommonInfo.do?gt=&lsJoLnkSeq=1008707329), [제311~316조](https://www.law.go.kr/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1034039221), [제318조](https://www.law.go.kr/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1034038921)
- [2020도17109](https://www.law.go.kr/precInfoP.do?precSeq=217009)와 [2010도5948](https://www.law.go.kr/precInfoP.do?precSeq=167266)에서 진술의 실제 사용 목적과 전문의 단계를 확인했다.
- [2009도6788](https://www.law.go.kr/precInfoP.do?precSeq=163896), [2018도13945](https://www.law.go.kr/precInfoP.do?evtNo=2018도13945), [2015도17115](https://www.law.go.kr/precInfoP.do?precSeq=187767)에서 진술 불능 판단의 한계를 확인했다.
- [2008도6985](https://www.law.go.kr/precInfoP.do?evtNo=2008도6985)에서 조사자의 증언과 원진술자의 법정 부인을 검토했다.
