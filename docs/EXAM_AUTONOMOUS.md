# 51~65단계 형사소송법 자동 평가

목표는 보류를 분모에 남긴 전체 정답률 95%다. **2025년 군무원 7급 독립 시험에서는 목표에 미달했다.** 이 실험은 공개 API 및 기존 50단계 평가와 분리한 오프라인 CLI다. 모델 API 호출이나 세션에서 작성한 선지별 답변 파일 없이 실행한다.

| 데이터 | 규칙과 소거법 | 순위 추정까지 포함 | 진위를 부여한 단위 |
|---|---:|---:|---:|
| 개발용 9급 5회 일부 | 44/46 | 미실시 | 161/184 |
| 회귀용 2024년 군무원 7급 | 24/25 | 25/25 | 54/101 |
| 독립 2025년 군무원 7급 | 0/25 | 12/25 | 8/100 |
| 독립 시험 중 기존 자료와 겹치지 않은 문항 | 0/24 | 12/24 | 7/96 |

[시험지와 정답표의 출처·해시](../evaluation/datasets/exam_independent.json) · [채점 전 해시](../evaluation/datasets/exam_auto_lock.json) · [집계 기록](../evaluation/datasets/exam_auto_metrics.json)

## 결과를 읽는 방법

- 2024년 시험과 개발용 기출의 문장을 보면서 법령 및 판례에 근거한 문장 패턴을 만들었다. 이 두 집단에는 개발 중 노출된 표현이 많다. 2024년 기출의 이전 세션 보조 결과는 별도 실험이다.
- 독립 시험은 문제 PDF와 별도 정답표 사본을 준비하고 입력과 중복 범위를 먼저 고정했다. 예측을 고정한 [64단계 커밋](https://github.com/OrientingFreeman/law-rag-qa-planner/commit/46148a133677176dfc49463787da41fdaf79d22a) 이후에 정답표로 채점했다. 이 시험은 이후 회귀 검증에만 사용한다.
- 중복은 Legal Choices 내보내기, 기존 7급 6회·9급 5회, 2024년 군무원 7급과 비교해 정규화한 글자 3개 묶음의 자카드 유사도가 0.85 이상인 선지를 포함한 문항이다. 2021년 국가직 7급 원본과 의미상 중복까지 모두 확인하지는 못했다. 시험 연도 이후의 기존 자료도 중복 검사에 포함한다.
- 44단계 판단에 전체 문장 대조와 조건별 근거 검사를 추가했다. 단일 정답을 전제로 요구 방향의 판단이 하나이거나 소거 후 하나만 남을 때 선택한다. 조합형은 알려진 진위에 맞는 유일한 조합을 선택한다. 선택 결과로 미판단 선지를 채우지 않는다. 수동 규칙에는 판결의 해석과 표현 선택이 반영돼 있다. 근거가 있어도 다른 사안의 결론을 보장하지 않는다.
- 새 시험 25문항 가운데 20개는 진위 판단이 전혀 없고 5개는 일부 선지만 판단했다. 개수형과 분류형은 별도 전제가 필요해 문항 전체를 보류했다. 해당 두 문항은 각각 보기 4개를 분모에 유지했으며 실제 법률 명제 개수와 다를 수 있다. 선지 판단률은 선지 진위의 정확도가 아니다.
- 선택적인 순위 모델은 이전 연도 국가직 9급의 단일 정답과 발문 방향에서 상대적 선호를 학습한다. 시험과 유사한 선지를 가진 학습 문항은 제외한다. 2025년용 214문항, 2024년용 187문항을 사용했다. 글자 묶음, 종결 표현, 법령과 판례의 유사도는 후보 추천에만 쓴다. 새 시험에서 23개를 추천해 12개가 일치했다. 추천이 1순위여도 법적 근거로 취급하지 않는다.
- 기준일을 넘는 판례를 새 검색에서 제외한다. 기존 엔진의 연도 단위 판본 비교와 기존 수동 지식은 그대로 사용한다. 개발용은 각 연도 4월 1일로 통일했다. 시험일 당시 모든 개정·판례 변경의 유효성을 보증하지 않는다.

## 재현

Python 3.10 이상과 Poppler의 pdftotext를 사용한다. [기존 평가](EXAM_EVALUATION.md)의 법령·판례 캐시, PDF, Legal Choices v0.5.2 자료가 필요하다. 저장소 외부의 빈 작업 폴더를 사용한다. 아래 명령은 저장소 루트에서 실행한다. papers에는 개발용 5회 문제와 정답표를, previous7에는 기존 7급 6회를 둔다. 새 PDF는 independent/2025-military.pdf와 key25.pdf로, 2024년 자료는 paper24.pdf와 key24.pdf로 둔다. 입력 해시를 확인하므로 다른 편집본은 사용할 수 없다.

```bash
set -e
work=$(mktemp -d)
lc=../Legal_Choices
db="$lc/instance/choices.sqlite3"
(cd "$lc" && bash run.sh export-lr) > "$work/questions"
python -m tools.transfer_exam paper24.pdf "$work/questions" previous7 papers "$work/b24"
python -m tools.exam_independent independent "$work/questions" previous7 papers "$work/b24" "$work/b25"
python -m tools.auto_exam "$work/b24" bank.json cases.json supplement.json "$work/replay.json" --date 2024-07-13 --historical-db "$db"
python -m tools.auto_exam "$work/b25" bank.json cases.json supplement.json "$work/test.json" --date 2025-07-05 --historical-db "$db"
python -m tools.auto_development papers "$work/questions" bank.json cases.json supplement.json "$work/dev.json"
python -m tools.score_autonomous "$work" papers key24.pdf key25.pdf --check
```

파일명은 실제 경로에 맞게 바꾼다. 다른 시험은 정답을 제외한 year와 rows를 담은 JSON으로 auto_exam을 실행한다. 각 행은 물음표가 있는 발문과 보기 문자열의 배열이다. 학습 DB를 생략하면 규칙만 실행한다. score_autonomous는 위에 등록된 예측만 채점한다. 별도의 원문 대조는 국가법령정보센터 판례를 일련번호.html 형식으로 저장한 뒤 `python -m law_rag.reasoning.exam_auto_spans 판례폴더`로 실행한다.
