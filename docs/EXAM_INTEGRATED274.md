# 269~274단계 독립 추론 통합

[채점 전 고정 커밋](https://github.com/OrientingFreeman/law-rag-qa-planner/commit/d7f425691581c223cfee1160c8e3462cbe3515a6) · [입력 및 예측 해시](../evaluation/datasets/exam_integrated274_lock.json) · [채점 집계](../evaluation/datasets/exam_integrated274_scores.json)

## 결과

2019·2020년 국가직 7급 형사소송법 개발 시험에서 과거 명제 판정 파일을 읽지 않고 누적 경로의 확정 146개를 모두 재현했다. 정답률 분모에는 보류도 포함한다.

| 실행 경로 | 2019 | 2020 | 정답률 | 오답 | 보류 | 독립 근거로 확정한 명제 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 268 독립 | 4/20 | 6/20 | 25.0% | 0 | 30 | 108/159 |
| 268 누적 | 15/20 | 17/20 | 80.0% | 0 | 8 | 146/159 |
| 274 통합 독립 | 15/20 | 17/20 | 80.0% | 0 | 8 | 146/159 |

추가로 답한 22문항은 모두 기존 누적 경로에서 풀던 문항이다. 268 독립 경로가 놓쳤던 범위 제한 8개와 근거 미연결 30개 전부에서 누적 진위가 재현됐고, 각 명제에 동일 자료 식별자와 해시가 적어도 한 쌍 있었다. 과거 근거와 전체 증명 과정이 동일하다는 의미는 아니다. 새로 연결된 38개의 경로는 판례 12개, 기본 추론 6개, 적용 요건 검증 6개, 조문 4개, 근거 문단 4개, 범주 4개, 구별 1개, 개정 이력 1개다. 아래 재현 절차의 비공개 gaps274에서 routes의 값이 양수인 항목을 집계했다.

진위를 공식 정답으로부터 유도할 수 있는 155개 중 확정한 146개가 모두 일치했다. 명제별 독립 전문가 검수는 수행하지 않았다. 미확정 13개 중 4개는 사건 동일성 판단에서, 9개는 나머지 경로에서 보류됐다. 한 명제만 남은 문항이 5개, 두 개가 남은 문항이 2개, 네 개가 남은 문항이 1개다.

이번 검증은 기존 검색 자료, 연도별 검토 링크, 법령 이력과 개발 시험을 참고해 만든 문형 및 규칙에 의존한다. 개발 자료의 재현성 개선을 측정했다. 2017·2018년 봉인 시험은 열지 않았으며 미학습 성능은 미측정이다.

## 단계별 변경

- **269** 단일 명제, 기준일, 공통 사실과 질문이 정한 판단 대상을 담은 Query를 사용한다. 법령 연혁과 범주 판단을 연결하고 ‘감정허가장’의 일부 글자를 상대 비교 지시로 인식하던 문제를 고쳤다.
- **270** 과거 누적과 독립 경로 사이의 누락을 판정 후 대조한다. 명제별로 이전 중단 사유, 증명 방법, 원자료 해시, 통합 후 경로와 결과를 기록한다. 비교 모듈은 채점기에만 연결한다.
- **271** 사안 적용, 범주 판단, 조문, 판례, 근거 문단과 반대 근거 검색을 명제별로 배정한다. 지문채취 연혁과 반복 자백의 구별은 해당 쟁점에만 적용한다.
- **272** 동일 명제의 같은 방향과 출처를 갖는 증명을 묶고, 상반된 결론이 있으면 보류한다. 시간과 출처, 복합 명제의 하위 근거, 구조화된 추론 단계의 순환 등을 검증한다. 단계명이 문자열뿐인 기존 증명은 하나의 단위로 취급한다.
- **273** 다른 선지를 가리거나 무관한 문구로 교체한 뒤 요청이 유지되는지 검사한다. 40문항에서 명제 배열과 답안 순서를 각각 뒤집고 159개 위치에서 한 번씩 근거를 제거해 보류를 확인했다. 모든 명제의 진위와 증명이 갖춰져야 답안으로 변환한다.
- **274** 정순과 역순을 별도 프로세스에서 실행해 두 경로의 전체 출력 해시를 대조한다. 예측 고정 후에만 이전 결과와 정답표를 읽는다. 두 출력의 순서를 바꿔 다시 조립하고 채점해 예측, 누락 감사, 고정 파일, 집계의 바이트 일치를 확인했다.

단일 질의는 Integrated.decide에서 두 검색기를 호출한다. 일괄 실행은 메모리 사용을 줄이기 위해 두 검색기를 순차 실행하고 같은 resolve 함수로 결합한다. 시험 도구에 적용했으며 서비스의 기본 응답 경로는 유지했다.

## 재현

[268단계의 외부 자료](EXAM_TRIAL268.md#재현)를 준비한다. prior는 181단계 입력 폴더, run190은 catalog와 check19·check20도 포함하는 폴더, run226은 tools.prepare_structure226으로 검증한 법령 판본 폴더다. previous에는 268단계의 trial2019와 trial2020이 들어 있는 final 폴더를 지정한다. previous는 채점할 때만 사용한다. 원문과 명제별 출력은 Git 밖에 보관한다.

```bash
set -eo pipefail
umask 077
export LAW_RAG_LLM_PROVIDER=deterministic OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2
trial=$(mktemp -d)
core=("$d" "$prior" "$run186" "$run190" "$run194" "$run244" "$run262/source")
extra=("$d" "$prior" "$run190" "$run194" "$run226" "$run244" "$run262/source")
python -m tools.collect274 "${core[@]}" "$trial/forward"
python -m tools.collect274 "${core[@]}" "$trial/reverse" --reverse
python -m tools.routes274 "${extra[@]}" "$trial/forward"
python -m tools.routes274 "${extra[@]}" "$trial/reverse" --reverse
python -m tools.run_integrated274 "$prior" "$trial/forward" "$trial/reverse" "$trial/final"
cmp "$trial/final/lock274" evaluation/datasets/exam_integrated274_lock.json
python -m tools.score_integrated274 "$d" "$previous" "$trial/final"
cmp "$trial/final/scores274" evaluation/datasets/exam_integrated274_scores.json
```

## 서버 검사

[공통 검사](INTEGRATED_EVIDENCE.md#서버에서-작업-브랜치-검증)와 단계별 검사를 임시 환경에서 실행한다. 위 원자료 재추론은 별도 절차다.

```bash
set -eo pipefail
git fetch origin feature/hearsay-review-pilot
rev=$(git rev-parse FETCH_HEAD)
git show "$rev:tools/test_integrated274.sh" | bash -s -- "$rev"
```

마지막에 `PASS 269-274 <커밋 해시>`가 출력된다.
