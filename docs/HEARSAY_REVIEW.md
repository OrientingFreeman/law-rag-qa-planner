# 전문법칙 검토 도구

공판 외 진술을 한 가지 입증 목적으로 사용하는 상황을 다룬다. 한 자료가 여러 용도로 쓰이면 각각 입력한다. 참고할 쟁점을 찾는 단계와 검수한 사실을 평가하는 단계를 분리한다. 실행에 모델, 네트워크, 원문 파일은 필요하지 않다. 공개 API나 기존 평가셋, 출제 당시 정답을 바꾸지 않는다.

## 빠른 실행

저장소 루트에서 실행한다.

```bash
python3 -m tools.review_hearsay assess examples/legal_reasoning/hearsay.json
python3 -m tools.review_hearsay assess examples/legal_reasoning/hearsay.json --graph
python3 -m pytest -q tests/test_hearsay.py tests/test_hearsay_documents.py tests/test_legal_reasoning_schema.py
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
| private_document, other, unknown | 기존 입력을 유지하며 쟁점만 표시한다. 세부 유형을 확인하면 document로 검토할 수 있다. |
| document | 문서의 작성 경위와 세부 유형을 확인해 제311·313·315조 중 한 경로를 검토한다. |

## 문서별 검토

```bash
python3 -m tools.review_hearsay assess examples/legal_reasoning/hearsay_document.json
python3 -m tools.review_hearsay assess examples/legal_reasoning/hearsay_document.json --graph
python3 -m pytest -q tests/test_hearsay.py tests/test_hearsay_documents.py
```

예시는 피고인 아닌 사람이 수사과정 밖에서 직접 작성한 진술서다. 작성자가 법정에서 진정성립을 부인한 뒤 객관적 방법으로 진정성립을 증명했다고 가정한다. 작성자 신문 기회가 미확인이라 제313조 제2항에서 질문 하나가 남는다. 최상위 `cross_opportunity`를 true로 바꾸면 `candidate`, false로 바꾸면 `not_met`이다. 두 결과 모두 이 경로에만 한정된다. 실제로 신문했는지와 기회가 보장됐는지는 다르다.

최상위 `form`을 `document`로 지정하고 `document.kind`로 한 가지 경로를 고른다. 아래 항목은 검토자가 확인한 사실과 평가를 입력하는 자리다. 같은 문서의 다른 부분, 문서 속 전문진술, 다른 후보 경로는 별도로 심사한다. 문서 명칭으로 그 내용의 신용성을 추정하지 않는다.

| document.kind | 검토 범위와 문서 내부 필드 |
|---|---|
| trial | 제311조 공판준비·공판기일 진술조서. proper_procedure와 same_case를 각각 확인한다. |
| inspection, preservation, prior_examination | 제311조 법원·법관의 검증조서, 제184조 증거보전, 제221조의2 증인신문 조서 순이다. proper_procedure로 각 절차의 적법성을 확인한다. |
| statement | 제313조 진술서. outside_investigation, formalities, author_response로 수사과정 밖 작성, 형식 요건, 법정 진정성립 증명을 확인한다. |
| reported | 타인이 기록한 진술. 피고인의 진술은 작성자에 의한 증명과 특신상태를 요구하는 제313조 제1항 단서 경로만 검토한다. 피고인 아닌 원진술자는 speaker_authentication으로 원진술자 본인의 증명 경로를 검토한다. |
| tax_interview | 조세범칙조사 담당 세무공무원의 혐의자·참고인 심문조서. reported와 같은 항목을 확인하고 두 경우 모두 특신상태도 검토한다. 일반적인 세무조사 전부로 확대하지 않는다. |
| expert | 제313조 제3항의 감정 경과와 결과를 기재한 서류. formalities와 author_response를 입력한다. |
| certificate | 제315조 제1호. certifiable_duty와 certification_purpose로 직무상 증명 범위와 해당 부분의 증명 목적을 확인한다. |
| business | 제315조 제2호. business_need, routine_recording, independent_of_case로 업무상 필요, 반복 기록, 범죄 입증과의 독립성을 살핀다. |
| equivalent | 제315조 제3호. comparable_trust와 no_cross_needed로 제1·2호에 준하는 신용성과 반대신문 필요성을 검토한다. |
| other_trial | 다른 형사사건 공판조서. proper_procedure와 same_case=false를 확인한다. |
| detention_review | 구속적부심문조서. proper_procedure를 확인한다. 영장 발부 전 심문과 구별한다. |

- `original`은 직접 쓴 진술서·감정서에서는 작성자, 다른 사람의 발언을 기재한 서류에서는 원진술자를 나타낸다. `original`, `reliable`, `cross_opportunity`는 최상위 필드다.
- `outside_investigation`은 조사 개시 시기만으로 정할 수 없다. 수사기관의 실질적 관여와 작성 목적 등을 함께 검토한다. 미확인이면 질문을 남기고 false면 제313조 제1항 검토를 멈춘다. 제312조로 자동 승인하지 않는다.
- `author_response`에는 confirmed, denied, unknown, unavailable 중 하나를 넣는다. 직접 쓴 진술서와 감정서의 denied에서만 `objective_proof`를 제2항의 대체 증명 수단으로 확인한다. 피고인 아닌 작성자에게는 신문 기회도 확인한다. 불출석은 별도로 제314조 해당 여부를 검토한다.
- `provision`은 이번에 검토한 조항이다. 조항 선택에 앞서 날짜, 입증 목적, 증거동의에서 보류하면 null이다. 판례는 쟁점을 찾는 참고 자료이며 원심 사실관계·구법 적용 여부를 함께 확인해야 한다.

## Legal Choices v0.5 연결

두 저장소를 같은 상위 디렉터리에 두었다고 가정한다. 출력은 개인 작업 디렉터리에 둔다.

```bash
workdir=$(mktemp -d)
(cd ../Legal_Choices && bash run.sh export-lr) > "$workdir/questions.jsonl"
(cd ../Legal_Choices && bash run.sh export-concepts) > "$workdir/concepts.jsonl"
python3 -m tools.review_hearsay audit "$workdir/questions.jsonl" "$workdir/concepts.jsonl" --pilot evaluation/datasets/hearsay_review_pilot.json --summary
```

개별 결과는 마지막 인수인 `--summary`를 빼면 보인다. 새 배포본은 `--pilot`과 그 경로를 빼고 실행한다. release와 question_id로 연결하며 primary, ready가 참인 형사소송법 hearsay 문항만 검토한다. 누락, 중복, 해석 불가능한 조합은 오류로 종료한다. ○× 배열은 지문에서 독립된 항목을 꺼내 derived ID를 붙인다. 이 ID는 원래 선지에 대한 쓰기 키로 사용할 수 없다.

출력의 `document_candidates`는 진술별 문서 검토 후보 목록이다. `with_document_candidates`는 후보가 하나 이상인 진술의 수다. 2020년 제15문처럼 취지가 다른 네 문서를 묶어 출제한 경우에도 지문 속 항목별로 비교할 수 있다. 항목별로 비교한 뒤 적합한 유형이 있을 때만 `document.kind`를 지정한다.

후보는 표현 규칙으로 찾는다. 오답 선지에 포함된 법적 주장, 명시적 조문 인용, 함께 제시된 사례는 사실 입력으로 자동 변환되지 않는다. 후보 확인 후 원문과 공통 지문을 함께 검토해 사실 입력을 별도로 작성한다. `as_of`가 없으면 모든 결과에 날짜 검토 표시가 붙는다.

검토용 파일에 담긴 44개 라벨은 개발 중 작성한 임시 주쟁점이다. 37개에 하나씩 지정했으며 7개는 범위 밖이다. 후보 목록에 주쟁점이 포함됐는지 검사한다. 이 샘플에서 나온 오류로 규칙을 수정했으므로 미지 사례 성능, 법률 정답률, 모든 추가 후보의 적합성은 평가되지 않았다.

## 확인한 1차 자료

- [형사소송법 제310조의2](https://www.law.go.kr/lsLinkCommonInfo.do?gt=&lsJoLnkSeq=1008707329), [제311~316조](https://www.law.go.kr/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1034039221), [제318조](https://www.law.go.kr/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1034038921)
- [2020도17109](https://www.law.go.kr/precInfoP.do?precSeq=217009)와 [2010도5948](https://www.law.go.kr/precInfoP.do?precSeq=167266)에서 진술의 실제 사용 목적과 전문의 단계를 확인했다.
- [2009도6788](https://www.law.go.kr/precInfoP.do?precSeq=163896), [2018도13945](https://www.law.go.kr/precInfoP.do?evtNo=2018도13945), [2015도17115](https://www.law.go.kr/precInfoP.do?precSeq=187767)에서 진술 불능 판단의 한계를 확인했다.
- [2008도6985](https://www.law.go.kr/precInfoP.do?evtNo=2008도6985)에서 조사자의 증언과 원진술자의 법정 부인을 검토했다.
- [2024도11314](https://www.law.go.kr/precInfoP.do?evtNo=2024도11314), [2022도8824](https://www.law.go.kr/precInfoP.do?precSeq=233059), [2018도3914](https://www.law.go.kr/precInfoP.do?precSeq=232623)에서 작성 경위와 진정성립을 검토했다. 2018도3914는 구법 사안이므로 현행 제313조 제2항의 근거로 쓰지 않는다.
- [2015도2625](https://www.law.go.kr/precInfoP.do?evtNo=2015도2625), [2007도3219](https://www.law.go.kr/precInfoP.do?precSeq=85243), [2017도12671](https://www.law.go.kr/precInfoP.do?evtNo=2017도12671), [92도1211](https://www.law.go.kr/precInfoP.do?evtNo=92도1211)에서 제315조 제2·3호의 범위를 검토했다. 92도1211은 특정 원자료를 그대로 첨부한 사안이므로 일반적인 수사보고서 전체에 적용하지 않는다.
- [헌재 2011헌바79 등](https://www.law.go.kr/detcInfoP.do?detcSeq=31973)의 적용 사례와 [2004도4428](https://www.law.go.kr/precInfoP.do?evtNo=2004도4428)을 참고해 법원이 작성하는 조서의 유형을 나눴다.
