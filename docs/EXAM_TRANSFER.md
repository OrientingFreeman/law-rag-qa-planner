# 45~50단계 형사소송법 외부 시험 평가

2024년 군무원 7급 형사소송법 한 회분을 사용했다. 이번 세션의 Codex가 직접 명제를 검토하고 일부 쟁점은 국가법령정보센터 자료를 추가로 확인했다. **목표를 넘은 것은 이 검토를 포함한 경로다.** 아래 결과는 새 모델을 설치하거나 코드만 실행했을 때의 예상 성능으로 사용할 수 없다. 기존 분석 API와 문제은행은 그대로 유지한다.

| 실행 경로 | 전체 명제 판단 | 전체 문항 정답 | 중복 제외 명제 판단 | 중복 제외 문항 정답 |
|---|---:|---:|---:|---:|
| 44단계 | 8/101 | 0/25 | 2/61 | 0/15 |
| 조문 대조 및 문항 추론 추가, 모델 없음 | 8/101 | 0/25 | 2/61 | 0/15 |
| 기존 판단과 검색 후보를 인용한 세션 판단 | 55/101 | 15/25 | 35/61 | 10/15 |
| 세션 검토 전체 포함 | 99/101 | 22/25 | 61/61 | 13/15 |

[평가 대상](../evaluation/datasets/exam_transfer.json) · [채점 전 기록](../evaluation/datasets/exam_transfer_lock.json) · [집계](../evaluation/datasets/exam_transfer_results.json)

- 판단률은 독립 진위를 부여한 명제 수를 전체 명제 수로 나눈 값이다. 진위의 정확도를 뜻하지 않는다. 조합형은 기호별 진술을 센다. 전체 정답률에는 보류도 포함한다. 80%, 70%와 같은 값은 통과로 치지 않는다.
- 객관식 단일 정답을 전제한다. 답의 방향에 맞는 유일한 판단 또는 남은 유일한 후보를 선택한다. 조합형은 판단과 모순되지 않는 조합이 하나여야 한다. 충돌 시 문항을 보류한다. 선택 결과를 선지에 역으로 채우지 않는다. 모든 선지를 판단한 문항의 정답만 남겨도 세션 포함 결과는 전체 20/25, 중복 제외 13/15다.
- 원본은 해설이 붙은 재편집본이다. PDF 해시를 검사하고 문항별 정답 표시 앞의 문제 영역만 추출한다. 접두 문구, 기호 순서, 문항 수, 추출본 해시를 대조한다. 정답표는 별도 PDF의 61번 과목 행이다. 원본 파일의 표기·오탈자나 가안의 변경 가능성이 있다.
- Legal Choices 형사소송법과 기존 7급 6회, 9급 5회 자료에서 한 진술이라도 글자 3개 단위 자카드 유사도 0.85 이상이면 문항 전체를 중복으로 분류했다. 이전 평가 중 2021년 국가직 7급 원문은 다시 확보하지 못했다. 의미상 중복이나 모델 사전학습 노출도 배제할 수 없다. 이 시험은 이제 재검증 자료이며 다음 개선의 미학습 지표로 재사용하지 않는다.
- 새 검색은 2024-07-13까지의 보유 자료만 대상으로 한다. 사건과 조문을 분리하고 같은 조건의 조문 전체가 일치하는지 검사한다. 기존 44단계 판단은 원래 연도 기준을 유지한다. 수록 자료가 시험 당일의 모든 유효 법령·판례를 포괄하지 않는다.
- 세션에서 식별자 순으로 섞은 명제와 후보 요약을 보고 필요한 원문을 조회했다. 발문은 파서 확인에도 사용했다. 같은 대화에서 처리했으므로 독립 실행 모델과 조건이 다르다. 정답 번호와 해설을 추론에 전달하지 않았다. 8건은 기존 규칙, 47건은 검색 후보를 지정한 검토, 44건은 지정하지 않은 검토다. 집계의 `memory`에는 별도 법률 검색도 포함된다. 후보 번호 검사는 인용한 자료가 법률상 결론을 완전히 입증하는지 확인하지 않는다.
- 예측 해시는 채점 전에 커밋했다. 파일의 일치 여부를 검사할 뿐 사전학습 노출이나 검토자의 판단을 검증하지 않는다. 원문, 정답 번호, 개별 검토 응답은 저장소에 넣지 않는다.

## 고정 결과 재채점

Python 3.10 이상과 Poppler의 pdftotext가 필요하다. 저장소 루트에서 실행한다. 평가 대상 JSON의 source와 key_source에서 동일 해시의 PDF를 준비한다. 비공개 기록의 frozen.json을 사용한다. 먼저 등록된 예측과 대조하고 이후 정답표를 읽는다.

```bash
python -m tools.check_transfer paper.pdf frozen.json key.pdf
```

마지막 줄은 `PASS locked transfer`다. 이 검사는 예측 이후의 채점만 재현한다.

## 새 추론 실험

기존 평가용 캐시와 PDF 폴더 구성은 [평가 문서](EXAM_EVALUATION.md)를 따른다. 경로를 지정한 뒤 빈 작업 폴더에서 생성할 파일명을 사용한다. 이전 7급 시험 6개는 exam_holdout_baseline.json, 개발 9급 시험 5개는 exam_authority_baseline.json의 이름과 해시를 사용한다.

```bash
python -m tools.transfer_exam paper.pdf questions.jsonl previous7 development9 batch.json
python -m tools.run_transfer batch.json bank.json cases.json supplement.json plan.json requests.json
python -m tools.transfer_model requests.json --brief
```

새 모델을 시험할 때 로컬 Ollama에 미리 설치한 모델명을 MODEL로 설정한다. 각 명제를 독립 호출한다. 이 경로는 모의 응답으로만 테스트했다. 설치된 모델이 없으면 실행하지 않는다. 실패 응답은 보류로 남는다. 별도 어댑터도 표준 입력 JSON 한 개와 표준 출력 한 줄로 연결할 수 있다.

```bash
python -m tools.transfer_model requests.json --command python -m tools.transfer_ollama "${MODEL:?}" > replies.txt
python -m tools.freeze_transfer batch.json plan.json requests.json replies.txt run.json --model "$MODEL"
python -m tools.score_transfer batch.json run.json key.pdf --lock "${RUN_DIGEST:?}"
```

RUN_DIGEST는 동결 명령이 출력한 값을 키 접근 전에 별도 기록한 것이다. 비공개 세션 응답을 재생하려면 replies.txt를 사용하고 모델명은 exam_transfer_lock.json의 model과 일치시킨다. 모델을 새로 실행하면 해시와 점수가 달라질 수 있다.

다른 시험의 경우 연도 year와 rows를 담은 정답 없는 JSON을 준비한다. 각 행은 물음표를 포함한 발문과 보기 4~5개를 담은 배열이다. 조합형은 물음표 뒤에 ㄱ. ㄴ. 순서로 진술을 둔다. run_transfer에 `--custom --date YYYY-MM-DD`, freeze_transfer에 `--custom`을 추가한다. 이 경로는 입력과 추론을 지원한다. score_transfer의 PDF 채점은 위 한 회분에만 적용한다.
