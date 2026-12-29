# 66단계부터의 형사소송법 로컬 LLM 실험

## 평가 설계

[프로젝트에서 처음 평가하는 2025년 군무원 9급](../evaluation/datasets/exam_live.json) 전체 25문항이 주 평가 대상이다. 정답률은 정답 수를 25로 나눈다. 동점과 보류도 분모에 포함한다. 70% 초과에는 18문항 이상이 필요하다. 비교하는 모든 방식 중 **근거 재검토를 마친 grounded**를 채점 전에 주 지표로 선택했다. 정답표는 배포 파일명이 정답가안(최종)인 사본이다. 이후 이의 제기에 따른 변경 여부는 별도 확인 대상이다.

- 프로젝트에서 쓰지 않았던 시험지다. 기반 모델의 사전학습 자료에 포함됐는지는 알 수 없다. 7급과 9급은 과목명이 같아도 난이도와 출제 구성이 다를 수 있다.
- [65단계](EXAM_AUTONOMOUS.md)에서 공개한 같은 해 군무원 7급은 이번 개발용이다. 이 자료로 [가중치](../evaluation/datasets/exam_live_policy.json)와 [유형별 선택 방식](../evaluation/datasets/exam_live_route.json)을 정하고 예외 표현 정렬을 개선했다. 소표본에 맞춘 설정이라 다른 시험에서 개선을 보장하지 않는다.
- Legal Choices 내보내기, 기존 국가직·군무원 PDF 11회, 군무원 7급 2024·2025년과 선지를 비교했다. 3글자 묶음의 자카드 유사도가 0.85 이상이면 문항 전체에 중복 표시를 한다. 4문항을 제외한 21문항 결과를 보조 지표로 둔다. 2021년 국가직 7급과 의미상 중복은 이 검사로 모두 포착할 수 없다.
- 이전 연도 국가직 9급 단순형에서 시험지의 보기와 유사한 문항을 뺀 213문항으로 순위 모델을 학습했다. 순위 모델은 이 과거 기출의 정답과 발문 방향을 이용해 학습한다. 새 시험지의 정답은 입력에 없다. 법령·판례에는 시험일 상한을 적용한다. 원래 수동 지식과 연도별 판본 선택은 시험일의 정확한 법 상태를 보증하지 않는다.

## 판단 흐름

1. SHA-256으로 검증한 [Qwen3.5-9B GGUF](https://huggingface.co/unsloth/Qwen3.5-9B-GGUF/tree/3885219b6810b007914f3a7950a8d1b469d598a5)를 CPU에서 실행한다. 문항마다 캐시를 지우고 발문과 보기 4개를 한 번에 입력한다. 추가 사고 생성을 끈 채 다음 토큰 A~D의 로짓을 비교한다. 네 값만 정규화한 점수는 정답일 확률을 뜻하지 않는다.
2. 규칙으로 판단을 확정한 경우 그 답을 유지한다. 근거가 충돌하면 보류한다. 주체·수치·결론의 변경은 원문 대조용 신호다. 긍정형에서는 개발 성적이 높았던 이전 순위 추정을 우선하고 후보가 없으면 모델 쪽으로 돌아간다. 부정형과 복합형에서는 모델과 근거를 결합한다.
3. 과거 기출 선지의 조건, 예외, 결론과 비교하되 직접 대조 신호가 없을 때만 순위 조정에 반영한다. 이 신호와 모델 추정으로 선지별 진위를 채우지 않는다.
4. 앞선 대조 신호가 없는 단순형에서 두 방식이 불일치하거나 모델의 네 후보 중 최고 점수가 0.6 미만일 때 근거 검색을 시도한다. 날짜와 길이를 통과한 자료만 온전한 단위로 제시한다. 재추론 점수가 0.65 이상이거나, 기존 후보 중 하나와 일치하면서 0.5 이상인 경우 소거되지 않은 답을 반영한다.
5. 문항별 선택은 모두 검토 대상이다. 자동 법률 자문, 기존 학습 기록 갱신, 운영 API 적용은 이 실험에 포함되지 않는다.

## 실행

기존 [65단계 준비 절차](EXAM_AUTONOMOUS.md#재현)의 `work`, `db`, `papers`, `previous7`, 법령·판례 캐시와 7급 입력 두 개를 사용한다. 9급 파일은 평가 설계의 목록에 있는 원본을 `independent/2025-nine.pdf`로 둔다. Poppler와 Python 3.10 이상이 필요하다. 모델 설치에는 별도 환경을 권장한다. 소스 빌드 시 C/C++ 컴파일러가 필요하다.

```bash
set -e
python -m pip install 'llama-cpp-python==0.3.38'
python -m tools.prepare_exam_model "$work/model" --live
weights="$work/model/Qwen3.5-9B-Q4_K_M.gguf"
python -m tools.live_paper independent "$work/questions" previous7 papers "$work/b24" "$work/b25" "$work/nine"
python -m tools.solve_live "$work/nine" "$weights" bank.json cases.json supplement.json "$db" "$work/test" --date 2025-07-05 --threads 8
python -m tools.audit_live "$work/test" "$work/nine" bank.json cases.json supplement.json "$db" --date 2025-07-05
python -m tools.score_live "$work/test" --lock
```

다른 시험은 `{"year":2025,"rows":[["발문?","보기1","보기2","보기3","보기4"]],"overlaps":[]}` 형태의 비채점 JSON과 해당 시험일을 사용한다. 한 문항에 물음표가 하나인 기존 형사소송법 파서 범위에서 사용한다. 결과 폴더는 새로 생성한다. `decisions.json`에는 문항별 선택과 출처가 있다. `inference.json`에는 1차 모델 점수, `features.json`에는 기존 판단과 순위 정보, `report.json`에는 각 판단 방식의 답과 재검토 근거 ID가 담긴다.

## 재채점

[채점 전 고정 기록](../evaluation/datasets/exam_live_lock.json)은 예측 자료 전체와 각 방식의 선택을 따로 고정한다. CPU나 빌드가 다르면 로짓 소수점 차이만으로도 전체 해시가 달라질 수 있다. 이 경우 방식별 선택 해시를 먼저 비교한다. 다음 명령은 **기록 당시의 예측 파일**에 사용한다. 모델 설치 없이 압축을 푼 기록의 test 폴더와 원본 정답표 PDF로 검증할 수 있다.

```bash
python -m tools.score_live test --lock --check
python -m tools.score_live test --key key25.pdf --check
```

`audit_live`는 입력, 선지 대조, 검색 자료, 프롬프트 해시, 각 단계의 선택을 다시 계산한다. 모델 실행 자체를 다시 확인하려면 별도 출력 경로로 `solve_live`를 실행한다. 정답표를 이용한 평가는 원래의 9급 고정 기록에 한정한다. 같은 시험을 다시 사용한 결과는 회귀 평가로 분류한다.
