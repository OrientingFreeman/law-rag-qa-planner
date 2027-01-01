# 349~354단계 외부 시험 전이와 독립 명제 검증

[348단계](EXAM_SPAN348.md) · [채점 전 고정 커밋](https://github.com/OrientingFreeman/law-rag-qa-planner/commit/b1f6136e9a6c168cff5f64b91f75914379f1eaf3) · [예측 해시](../evaluation/datasets/exam_trial354_lock.json) · [채점 집계](../evaluation/datasets/exam_trial354_scores.json) · [보류 집계](../evaluation/datasets/exam_trial354_stops.json)

**2014년 국가직 7급 형사소송법 별도 시험에서 독립 실행 경로가 20문항을 모두 보류했다.** 같은 경로의 2019·2020년 개발시험 성적은 1/40이다. 개발시험의 전체 통합 경로는 38/40을 유지했다. 2014년에는 전체 통합 경로를 실행하지 않았다. 미학습 시험에서 80%를 달성했다고 볼 수 없다.

## 실측

모든 명제에 독립적인 근거와 진위 판정이 있고 정답이 하나로 정해져야 답한다. 보류한 문항도 분모에 넣었다. 모든 조건에서 제출한 답 중 오답은 없었다. 전부 보류한 경우 제출 답안의 정확도는 정의되지 않는다.

| 시험 | 실행 조건 | 정답 | 보류 | 명제 확정 | 정답표로 비교 가능한 확정 명제 중 일치 |
|---|---|---:|---:|---:|---:|
| 2014 외부 | 독립 실행 | 0/20 | 20 | 0/84 | 비교 대상 없음 |
| 2019 개발 | 독립 실행 | 1/20 | 19 | 23/79 | 19/19 |
| 2020 개발 | 독립 실행 | 0/20 | 20 | 17/80 | 17/17 |
| 2019·2020 개발 | 348 전체 → 354 전체 | 38/40 → 38/40 | 2 → 2 | 157 → 157 / 159 | 153/153 |
| 2019·2020 개발 | 348 축소 → 354 축소 | 2/40 → 2/40 | 38 → 38 | 61 → 64 / 159 | 60/60 |

전체 조건에는 274단계의 기존 통합 경로가 포함된다. 축소 조건은 이 경로에서 등록·전용 규칙을 제외한다. 독립 실행은 세 시험 모두에서 274단계의 저장된 추론 결과를 공급하지 않고 이후 판정기와 날짜별 자료를 사용한다. 축소와 독립 실행은 서로 다른 실험이다. 각 명제의 진위는 다른 선지나 정답 번호를 사용하지 않고 판단한다. 정답표에서 유도한 명제별 비교값은 사후 평가에만 사용한다. 명제 확정 수와 정답 수는 구분한다.

## 단계별 변경과 한계

- **349**. [2014년 시험 자료](https://alltests.ai.kr/gong7/2014-국가직-7급-형사소송법/)에서 정답 표시를 제거하고 20문항, 84개 명제를 고정했다. 2015년 후보는 18번의 표준 문항 경계가 누락되어 채점 전 제외했다. 2014년 7급 자료는 기존 시험 분할표에 없고 2019·2020 개발시험과 동일 문항 및 공백 제거 후 동일 명제가 각각 0개다. 유사 지문, 다른 기출 자료나 과거 개발 노출 전부를 배제할 수는 없다. 정답표와 본문 표시가 일치함을 확인했으며 둘 다 같은 사이트에서 왔다. 2017·2018년 봉인시험은 열지 않았다.
- **350**. [시험일](https://www.mois.go.kr/frt/bbs/type010/commonSelectBoardArticle.do?bbsId=BBSMSTR_000000000008&nttId=30034)인 2014년 7월 26일 기준으로 판결과 법령을 제한했다. 기존 통합 경로의 일부 법령 자료로는 2012년 판본이 선택된다. 독립 실행은 2014년 5월 14일 시행판을 확인한다. 판본 검사를 통과하지 않으면 중단한다.
- **351**. 문항 형식과 공통 사실을 분리하고, 검사 대상 명제 이외의 선지와 번호를 바꿔도 요청이 같은지 확인한다. 정순·역순 예측과 채점 결과가 일치했다. 독립 실행의 2014년 보류 중 7문항 32개 명제는 문항 형식을 처리하지 못했다. 나머지 13문항 52개는 근거 미확정이다. 이 52개에 대해 구문 분석기 한 경로의 상태는 검토 32개, 분석 실패 17개, 분석 준비 완료 3개였다. 이 구분은 추론 실패의 단일 원인을 입증하지 않는다.
- **352**. 348단계의 예측 해시를 복원한 뒤 축소 조건에서 기존 출처를 모두 찾고도 보류한 38개를 사후 대조했다. 주의 대상 1개, 겹치는 어휘가 충분한 문단 없음 11개, 최상위 문단이 법리나 조문이 아닌 경우 11개, 주체·조건·예외 표현 차이 15개였다. 이 순서로 하나씩 분류했다. 문단 간 유사도를 법적 근거로 채택하지 않는다.
- **353**. [기록 일부에 관한 판결](https://www.law.go.kr/LSW/precInfoP.do?precSeq=67549)과 [접견 제한 사유에 관한 결정](https://www.law.go.kr/LSW/precInfoP.do?precSeq=68452) 등에서 판시사항, 법리 문단, 조문 이력을 대조한다. 조건이 바뀌면 보류한다. 개발시험에서 발견한 두 구조에 맞춘 제한적인 규칙이다. 기존 축소 조건에 새 규칙이 포함되므로 범용 성능 증가로 해석할 수 없다.
- **354**. 개발시험 축소 조건에서 38개 중 2개, 집단 밖 1개를 추가로 확정했다. 전체·축소 조건의 기존 확정 손실과 반전은 모두 0건이다. 새 근거 5건에 대해 동치 표현, 반대 효과, 예외, 시점, 참여자 변형을 각 5회 검사했다. 동일 명제에 복수 판결이 있으므로 25개 검사는 서로 독립된 시험문항 수가 아니다.

## 재현

[348단계 준비 절차](EXAM_SPAN348.md#재현과-검증)를 따른다. 원본, 정답, 문항별 결과 및 중간 파일은 저장소 외부의 비공개 경로에 보관한다. 아래에서 `paper`는 별도로 준비한 2014년 HTML 파일 경로다. 첫 실행에 비어 있는 `$trial/trial354`를 쓴다.

```bash
set -eo pipefail
umask 077
r="$trial/trial354"
mkdir -p "$r"
ln -s "$(realpath "$run194")" "$r/court"
ln -s "$(realpath "$run244")" "$r/extra"
ln -s "$(realpath "$run262/source")" "$r/ground"
ln -s "$(realpath "$run226")" "$r/run226"
ln -s "$(realpath "$trial/editions328")" "$r/run328"
ln -s "$(realpath "$trial/applications348")" "$r/supp"
ln -s "$(realpath "$trial/forward")" "$r/a"
ln -s "$(realpath "$trial/reverse")" "$r/b"
python -m tools.prepare_trial354 "$paper" "$r/input"
args=("$d" "$prior" "$r")
for year in 2019 2020; do
  cp "$trial/run348/span$year" "$r/"
done
for year in 2014 2019 2020; do
  python -m tools.run_trial354 "${args[@]}" "$r/fwd" --year "$year"
  python -m tools.run_trial354 "${args[@]}" "$r/rev" --year "$year" --backwards
  cmp "$r/fwd/trial$year" "$r/rev/trial$year"
done
python -m tools.run_trial354 "${args[@]}" "$r/fwd" --freeze "$r/rev"
cmp "$r/fwd/lock354" evaluation/datasets/exam_trial354_lock.json
python -m tools.report_transfer_stops "$prior" "$r" "$r/fwd"
python -m tools.score_trial354 "$d" "$r" "$r/fwd" "$paper"
cmp "$r/fwd/scores354" evaluation/datasets/exam_trial354_scores.json
cmp "$r/fwd/stops354" evaluation/datasets/exam_trial354_stops.json
```

## 서버 회귀 검사

저장소 루트에서 실행한다. 성공하면 마지막 줄에 `PASS 349-354`와 해당 커밋 해시가 출력된다. 비공개 시험 자료를 사용한 재측정은 위 절차에서 별도로 수행한다.

```bash
(
  set -eo pipefail
  git fetch origin feature/hearsay-review-pilot
  rev=$(git rev-parse FETCH_HEAD)
  git show "$rev:tools/test_trial354.sh" | bash -s -- "$rev"
)
```

다음에는 2014년 자료를 진단용으로만 사용하고, 문항 형식 처리와 날짜별 통합 자료 재구성을 먼저 검증한다. 새로운 시험에 적용하기 전에는 동일한 통합 경로로 개발시험을 재현해야 한다.
