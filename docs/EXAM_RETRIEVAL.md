# 91~97단계 형사소송법 근거 검색과 새 시험 평가

## 새 시험 결과

[채점 전 예측 고정 커밋](https://github.com/OrientingFreeman/law-rag-qa-planner/commit/7d71c311586bedcd24d3ba66568e3e2ba7a34356) · [예측 해시](../evaluation/datasets/exam_grade7_lock.json) · [채점 집계](../evaluation/datasets/exam_grade7_metrics.json)

| 방식 | 국가직 7급 전체 | 유사 문항 제외 |
|---|---:|---:|
| Qwen3.5-9B 단독 | 4/20 (20%) | 4/17 (23.53%) |
| 검색 결합 | 11/20 (55%) | 10/17 (58.82%) |
| 검색 후 규칙 검증 | 11/20 (55%) | 10/17 (58.82%) |

검색으로 정답 8개가 늘고 1개가 줄어 순증은 7개였다. 단일형 8/15, 조합형 3/4, ○×형 0/1이었다. 20문항 모두 답을 선택했고 기존 목표인 70% 초과에 4문항 부족했다. 80개 명제 중 규칙이 지지한 것은 2개였고 반증한 것은 없었다. 나머지 78개는 진위를 보류했다. 규칙으로 보기를 확정한 문항이 없어 이번 성적 차이는 검색 자료를 덧붙인 모델 추론에서 발생했다. 표본이 작고 한 시험의 결과이므로 다른 시험에서도 같은 폭으로 개선된다고 볼 수 없다.

채점 후 [CBTNow의 나책형](https://cbtnow.kr/시험/7급-국가직-형사소송법/2020년/)과도 대조했다. 발문 앞부분에서 한글·숫자 15자를 비교한 문항 순서와 정답 번호가 20개 모두 일치했다. 두 사이트가 같은 자료를 사용했을 수 있다. 이 시험은 이후 회귀용으로만 사용한다.

## 무엇을 측정했나

문항에 시험일 기준의 검색 자료가 하나 이상 붙으면 아래 표에서 1건으로 센다. 검색 자료의 법적 적합성, 선지별 판단 가능성, 문항 정답률은 각각 따로 평가해야 한다.

| 평가 대상 | 기존 검색 | 판례 추가 | 개념 검색·재순위화 | 명제 분해·공통 조문 포함 |
|---|---:|---:|---:|---:|
| [2025 군무원 9급 회귀](../evaluation/datasets/exam_retrieval_regression.json) | 12/25 | 13/25 | 23/25 | 25/25 |
| [2020 국가직 7급 새 시험](../evaluation/datasets/exam_retrieval_grade7.json) | 9/20 | 9/20 | 12/20 | 17/20 |

기존 9급에서 마지막 열의 2문항은 발문에 대응하는 공통 조문만 찾았다. 이 시험은 검색 방식을 조정하는 데 사용했다. 90단계의 15/25는 이전 검색기로 얻은 성적이다. 새 검색기로 9급의 모델 정답률은 다시 측정하지 않았다. 7급에서는 개별 명제 80개 중 44개에 1순위 자료가 첨부됐다. 33개는 유사도가 부족했고 3개는 지문 길이 또는 건수 제한으로 제외됐다. 새 판례가 사용된 문항은 4개다.

## 단계별 동작

- **91** 기존 검색기의 짧은 입력, 공통 문자열 부족, 임계치 미달, 긴 근거, 날짜·의견 제한, 프롬프트 예산 초과를 구분한다. 9급 선지 100개 중 60개가 임계치 미달, 12개가 짧은 입력, 2개가 긴 근거로 검색되지 않았다. 별도로 2개는 예산에서 제외됐다. 원문과 정답은 진단 파일에 저장하지 않는다.
- **92** 기존 299건과 보충 17건에 [별도 목록](../evaluation/datasets/exam_expansion.json)의 대법원 형사판례 103건을 더했다. 추가분은 판시사항·요지 195쌍과 인용 291개를 포함한다. 기존 수집본에서 출처 ID, 선고일, 사건번호와 추출 자료의 해시를 고정했다. 중복 사건번호·불완전한 캐시·해시 불일치가 있으면 로딩을 거절한다. 시험일 이후 자료와 변경 경고 대상, 분리 의견 등은 검색 단계에서 제외한다. 기계 검증만 거친 법리에는 사람의 검토가 필요하다.
- **93** 기존 법률 표현 사전과 개념군, 두세 글자 단위에 문서 빈도 가중치를 적용한다. 코사인 유사도 상위 24개를 발문과의 관계, 주체·조건·수량의 일치로 다시 정렬한다. 독립적인 신경망 임베딩 모델은 사용하지 않는다. 자료 하나는 최대 480자, 한 문항은 최대 4개·본문 합계 540자다. 예외 문구를 잘라서 넣지 않는다.
- **94** ㄱ·ㄴ, 피고인 甲·乙, 개수, 조합, ○×형을 구분한다. 개별 명제를 검색하고 원래 발문과 보기는 모델에 그대로 보낸다. 명제별 진위와 정답 배열의 대응이 불명확하면 규칙으로 답을 결정하지 않는다. 짧은 사례에서 발문이 조문 제목의 핵심어를 모두 포함하고 사례와도 유사하면 공통 조문을 최대 두 개 제시한다.
- **95** 주체·조건·예외·행위·법적 효과·수량·절차의 차이를 기록한다. 검증된 규칙이나 근거 전체와의 대조로 결론을 낼 때만 진위를 부여한다. 허용과 금지, 의무와 의무 없음의 결론을 반대로 바꿔 별도 근거가 있는지도 검사한다. 반대 근거를 찾지 못해도 참을 부여하지 않는다. 근거가 충돌하면 보류한다. 확인된 명제 두 개 이상으로 한 보기만 남을 때 규칙을 우선하고 나머지는 모델 추정값을 유지한다. '가장'을 묻는 발문에는 단일정답 소거를 적용하지 않는다.
- **96** 두 제공사의 호출 수와 인증 설정을 먼저 점검한다. 실제 호출에는 명시적인 원격 허용, 모델 ID, 두 API 키, 충분한 호출 한도가 필요하다. 이번 9급 사전 점검 결과는 모델당 50회다. 키가 없어 실제 외부 호출은 0회였다. 응답 처리와 호출 제한은 모의 테스트로 확인했다.
- **97** 2020년 국가직 7급 형사소송법 20문항을 Qwen3.5-9B Q4_K_M 기본 모드로 평가한다. 주 지표는 규칙 검증을 거친 검색 결합 선택인 `integrated`의 전체 정답률이다. 보류도 분모에 넣는다. `direct`와 `rag`도 함께 기록한다. 검색 자료가 없는 3개 문항은 단독 추론 결과를 재사용한다. 모든 선택은 검토용이다.

## 시험 자료와 한계

[올테스트의 2020년 국가직 7급 형사소송법 보관본](https://alltests.ai.kr/gong7/2020-국가직-7급-형사소송법/)과 [인사혁신처의 시험 일정](https://www.mpm.go.kr/mpm/comm/newsPress/newsPressRelease/?boardId=bbs_0000000000000029&cntId=3028&mode=view)을 사용한다. 자료가 갱신되어 바이트가 달라지면 등록된 해시와 일치하지 않아 처리를 멈춘다. 원본 HTML에 정답이 함께 있다. 추출기는 발문과 보기 본문만 별도 파일로 내보낸다. CSS 정답 표시, 문제별 주제, 해설, 정답표는 추론 입력에 넣지 않는다. 예측 고정 후 채점기가 같은 자료의 표와 보기별 정답 표시가 일치하는지 검사한다. 둘은 독립 출처가 아니다.

기존 Legal Choices 내보내기, 이전 시험 11회와 군무원 3회에 있는 문장과 대조한다. 3글자 묶음 자카드 유사도가 0.85 이상인 명제가 하나라도 있으면 문항 전체를 보조 평가에서 제외한다. 해당 문항은 7·8·14번이다. 프로젝트가 새로 평가하는 시험이라는 의미이며 사전학습 노출이나 의미상 중복을 전부 배제할 수 없다. 시험일 이전 자료만 허용해도 당시의 모든 유효 법령과 판례를 확보했다는 보장은 없다.

## 재현

[65단계](EXAM_AUTONOMOUS.md#재현)와 [85단계](EXAM_LIVE.md#실행)의 자료와 가중치를 준비한다. 아래 명령은 저장소 루트에서 실행한다. `work`는 해당 절차의 저장소 밖 작업 폴더다. 보관본 HTML은 `$work/grade7.html`로 둔다. 원문, API 키, 가중치, 개인 DB는 커밋하지 않는다.

```bash
set -eo pipefail
python -m tools.prepare_exam_precedents "$work/extra" --expansion --download
python -m tools.prepare_grade7 "$work/grade7.html" "$work/questions" previous7 papers \
  "$work/b24" "$work/b25" "$work/nine" "$work/grade7"
bank=(bank.json cases.json supplement.json)
python -m tools.audit_retrieval "$work/grade7" "${bank[@]}" "$work/audit7" \
  --expansion "$work/extra" --date 2020-09-26 --stages
python -m tools.audit_retrieval "$work/nine" "${bank[@]}" "$work/audit9" \
  --expansion "$work/extra" --date 2025-07-05 --stages
weights="$work/model/Qwen3.5-9B-Q4_K_M.gguf"
python -m tools.live_exam "$work/grade7" "$weights" "$work/direct7" --threads 8
common=("$work/grade7" "$work/direct7" "${bank[@]}" "$work/extra")
python -m tools.verify_exam "${common[@]}" "$work/run7" --date 2020-09-26 --weights "$weights"
python -m tools.verify_exam "${common[@]}" "$work/lock7" --date 2020-09-26 --replay "$work/run7"
python -m tools.score_grade7 "$work/grade7" "$work/run7" "$work/lock7" "$work/grade7.html" "$work/score7"
```

예측 재검사는 모델을 호출하지 않고 검색 결과, 프롬프트 해시, 규칙 판단, 로짓에서 계산한 선택을 대조한다. 예측 파일의 변조 여부는 별도 보관한 고정 기록과 비교한다. CPU와 빌드에 따라 로짓이 달라질 수 있으므로 다른 환경에서는 방식별 선택 해시도 확인한다. 기존 HTML을 갖고 있으면 추가 판례 다운로드 대신 `--html-dir`에 p번호.html 형식의 폴더를 지정한다.

### 외부 비교

기본 사전 점검은 시험지를 전송하지 않는다.

```bash
hosted=("$work/nine" "${bank[@]}" "$work/extra" --date 2025-07-05)
python -m tools.compare_hosted "${hosted[@]}"
```

아래 명령은 외부 전송과 과금을 허용할 때만 실행한다. `OPENAI_API_KEY`와 `GEMINI_API_KEY`는 프로세스 환경에 지정한다. 두 모델의 사용 가능한 ID와 [단가 파일](EXAM_COMPARISON.md#채점-및-선택)을 준비한다. 호출 횟수 상한은 금액 상한과 다르다.

```bash
python -m tools.compare_hosted "${hosted[@]}" --openai-model "$OPENAI_MODEL" \
  --gemini-model "$GEMINI_MODEL" --allow-remote --max-calls 100 --output "$work/hosted"
python -m tools.score_comparison "$work/nine" "${bank[@]}" "$work/hosted-score" \
  --expansion "$work/extra" --date 2025-07-05 --key key25.pdf --rates rates.json \
  --lock "$work/hosted/lock.json" --runs "$work/hosted/openai.json" "$work/hosted/gemini.json"
```

단일 모델은 `tools.compare_exam`에 같은 `--expansion`을 지정한다. 로컬과 외부 실행을 합칠 때는 [비교 절차](EXAM_COMPARISON.md#채점-및-선택)대로 전체 실행 목록의 고정 기록을 새로 만든다. 모델 선택 후 새 시험을 풀 때도 같은 검색 방식을 지정해야 한다.
