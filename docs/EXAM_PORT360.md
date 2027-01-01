# 355~360단계 연도별 통합 추론과 문항 해석

[354단계](EXAM_TRIAL354.md) · [최초 예측 고정](https://github.com/OrientingFreeman/law-rag-qa-planner/commit/dcde3e8a45248c93cd4d0a8e745d9afc9955c4e5) · [투영 복원 후 재고정](https://github.com/OrientingFreeman/law-rag-qa-planner/commit/0d4821f0fda459c16095efc5a21a1dcef0643f5d) · [최종 예측 해시](../evaluation/datasets/exam_port360_lock.json) · [채점 결과](../evaluation/datasets/exam_port360_scores.json) · [근거 경로 집계](../evaluation/datasets/exam_port360_paths.json)

**2014년 진단 시험에서 통합 추론기는 20문항을 모두 보류했다.** 354단계 당시 이 시험에는 독립 실행 경로만 적용했다. 이번에는 2019·2020년과 같은 통합 경로를 적용했다. 세 회 모두 과거에 분석한 시험이며 미학습 성능을 추정하는 표본으로 쓰지 않는다. 2017·2018년 봉인시험은 열지 않았다.

## 최종 실측

| 시험 | 전체 정답 | 축소 정답 | 독립 실행 정답 | 전체 명제 확정 | 축소 명제 확정 | 독립 실행 명제 확정 |
|---|---:|---:|---:|---:|---:|---:|
| 2014 진단 | 0/20 | 0/20 | 0/20 | 0/84 | 0/84 | 0/84 |
| 2019 개발 | 19/20 | 1/20 | 1/20 | 78/79 | 32/79 | 23/79 |
| 2020 개발 | 19/20 | 1/20 | 0/20 | 79/80 | 32/80 | 17/80 |
| 개발 합계 | 38/40 | 2/40 | 1/40 | 157/159 | 64/159 | 40/159 |

보류는 정답률 분모에 포함했다. 2014년은 제출한 답이 없으므로 제출한 답 기준의 정확도는 정의되지 않는다. 개발시험의 354단계 대비 명제 판정 추가·손실·반전은 모두 0개다. 복원한 공소장 변경 문항의 네 명제도 정답표와 사후 대조할 수 있게 됐다. 이 차이는 채점 범위 변경이며 추론 성능 향상으로 집계하지 않았다.

## 단계별 변경

| 단계 | 구현 및 검사 |
|---|---|
| 355 | 동일 법령 ID에 시행일이 여러 개인 경우를 구분했다. 통합 경로의 형사소송법 본문과 이력 자료가 같은지 확인한다. |
| 356 | 판례 원자료에서 기준일별 근거를 재검증했다. 시행판에 연결된 개정 기록과 판례 근거 해시가 바뀌면 실행을 중단한다. |
| 357 | 선택 조합과 법적 판단 대상을 분리했다. 부정형 질문에서도 명제 자체의 의미를 유지하고 최종 투영에서만 선택 방향을 적용한다. |
| 358 | 사례에 표시된 증거를 각 사건의 사실관계에 연결한다. 정해진 기호와 문항 구조를 확인할 수 있을 때만 적용하며 누락·중복·모호한 열은 거부한다. |
| 359 | 243개 명제를 각각 기본 경로와 반대 근거 검색 경로에 넣어 정순·역순 결과를 비교했다. 선택지의 번호나 다른 명제의 진위를 전달하지 않는다. |
| 360 | 전체·축소·독립 실행 경로를 비교하고 정순·역순의 예측, 채점 및 경로 집계를 검증했다. 하나라도 근거가 없거나 판단이 충돌하면 문항의 답을 내지 않는다. |

## 해석과 한계

- 2014년에는 형사소송법 2014년 5월 14일 시행판을, 2019년과 2020년에는 각각 2018년 1월 7일과 2019년 12월 31일 시행판을 사용했다. 보유 자료 내 최신 판본을 대조했다. 모든 관련 법령의 모든 연혁을 망라한다는 의미는 없다.
- 2014년의 기존 미해석 7문항 중 6개는 질문의 술어와 선택 조합을 분리했다. 나머지 1문항은 종전의 ○·× 조합 4개를 실제 증거 4개로 교체했다. 이 때문에 명제 수는 84개로 같지만 354단계와 일대일 비교하지 않는다.
- 기본 추론기는 2014년 84개 명제에서 모두 검색 후보를 반환했다. 79개는 규칙과 일치하지 않았고 4개는 사례 맥락, 1개는 복합 판단에서 멈췄다. 별도 사례 적용 경로에서는 규칙 없음 72개, 복합 판단 8개, 사실 연결 보류 4개였다. 두 경로가 같은 84개를 다루므로 합산할 수 없다. 후보가 존재해도 필요한 근거가 검색됐다는 보장은 없다.
- 처음 채점했을 때 2019년의 공소장 변경 문항에서 기존 판단 목표를 최종 선택에 적용하지 않아 1문항을 추가로 보류했다. 공통 목표 변환을 복원하고 양방향 질문과 일부 근거 누락을 테스트했다. 이 수정은 첫 채점 후 이루어졌으며, 수정 전후 명제 판정과 증명 자료를 직접 비교했다.
- 2019년 재실행에서 두 전용 규칙이 추가로 활성화되어 축소 경로에서 제외했다. 등록·전용 규칙을 제외한 축소 경로에도 일부 개발시험에서 설계한 규칙이 남아 있다. 독립 실행은 274단계 기본·대체 경로를 비운 별도 비교 조건이다. 모든 조건에서 명제 독립성은 동일하게 요구한다.

## 재현

[274단계의 판례 자료](EXAM_INTEGRATED274.md)와 [354단계의 입력 및 실행 결과](EXAM_TRIAL354.md)를 준비한다. 아래에서 `$r`은 354단계의 비공개 자료 디렉터리이며 `$paper`는 같은 2014년 원본이다. `$r/forward`에는 354단계의 정순 실행 파일을 둔다. 354단계 절차에서 `fwd` 이름을 썼다면 아래처럼 연결한다. 원본과 개별 명제 예측은 저장소에 추가하지 않는다.

```bash
set -eo pipefail
umask 077
export LAW_RAG_LLM_PROVIDER=deterministic OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2
if [ ! -e "$r/forward" ]; then ln -s fwd "$r/forward"; fi
p="$r/port"
args=("$d" "$prior" "$r")
for year in 2014 2019 2020; do
  python -m tools.prepare_port360 "$d" "$run190" "$p" "$year"
  python -m tools.run_port360 "$d" "$prior" "$run186" "$run190" "$r" "$year"
  python -m tools.freeze_port360 "${args[@]}" "$p/normal" --year "$year"
  python -m tools.freeze_port360 "${args[@]}" "$p/reverse" --year "$year" --backwards
done
python -m tools.freeze_port360 "${args[@]}" "$p/normal" --register "$p/reverse"
cmp "$p/normal/lock360" evaluation/datasets/exam_port360_lock.json
python -m tools.report_dated_paths "$r" "$p/normal"
python -m tools.score_port360 "$d" "$r" "$p/normal" "$paper"
cmp "$p/normal/paths360" evaluation/datasets/exam_port360_paths.json
cmp "$p/normal/scores360" evaluation/datasets/exam_port360_scores.json
```

## 서버 회귀 검사

저장소에서 실행한다. 공통 증거 검사를 실행한 뒤 임시 가상환경 한 곳에서 시험 관련 검사를 모아 실행한다. 두 검사 범위가 겹친다. 선택 의존성이 없는 경우 NumPy·PyTorch 검사 4개는 생략된다. 마지막에 `PASS 355-360`과 대상 커밋 해시가 출력된다.

```bash
(
  set -eo pipefail
  git fetch origin feature/hearsay-review-pilot
  rev=$(git rev-parse FETCH_HEAD)
  git show "$rev:tools/test_port360.sh" | bash -s -- "$rev"
)
```
