# 86~90단계 형사소송법 모델 비교와 자동 선택

[85단계의 2025년 군무원 9급 25문항](EXAM_LIVE.md)을 다시 푼 **회귀 실험**이다. 독립 시험 성적으로 해석할 수 없다. 이전에 개발한 유형별 선택 및 과거 문항 점수는 모델 비교에서 제외한다. 이번 실험에서는 같은 문항에 같은 검색기를 적용해 모델의 답이 어떻게 바뀌는지 본다.

## 비교 결과

| 로컬 설정 | 단독 정답 | 검색 결합 정답 | 오답 → 정답 | 정답 → 오답 | 단독 평균 | 검색 결합 평균 |
|---|---:|---:|---:|---:|---:|---:|
| Qwen3.5-9B 기본 | 10/25 | **15/25** | 6 | 1 | 23.9초 | 32.5초 |
| Qwen3.5-2B 기본 | 6/25 | 4/25 | 0 | 2 | 2.4초 | 3.1초 |
| Qwen3.5-9B 사고 모드와 단계별 지시 | 8/25 | 13/25 | 5 | 0 | 54.9초 | 56.1초 |
| Gemma 3 4B IT | 7/25 | 6/25 | 2 | 3 | 9.2초 | 11.9초 |

[실행별 해시와 집계 결과](../evaluation/datasets/exam_comparison.json)를 기록했다. 추가 API 비용은 없었다. CPU 스레드 8개로 각 설정을 차례로 실행했다. 각 설정에서 12문항에만 검색 근거가 붙었다. 따라서 실제 모델 입력은 25개와 추가 12개로 총 37개씩 148개다. 사고 모드를 켠 37개 입력 모두 96토큰 한도에 도달했다. 자연스럽게 사고를 끝낸 경우의 성능은 이 실험으로 알 수 없다.

기본 조건에서 Qwen3.5-9B 검색 결합이 선택됐다. P95는 90.5초였다. 한 문항씩 빼고 모델을 선택한 25번 모두 이 방식을 골랐고 총 15문항을 맞혔다. 성능만 보면 이 구성이 앞섰지만 작은 시험 하나에서 측정한 수치다. 처리시간은 공유 CPU 부하에 민감하다. 85단계의 최종 13/25는 별도의 혼합 방식으로 얻은 결과여서 이 표의 단독 성능과 직접 비교하기 어렵다.

외부 API는 키가 없어 실제 호출하지 않았다. 요청 형식과 응답 파싱, 오류 시 보류는 모의 응답으로 검증했다. OpenAI·Gemini는 실제 비교와 추천 대상에서 제외했다. Gemma 3는 Gemini 비교를 대신하지 않는다.

## 해석 기준

- `direct`는 근거 없는 원문 입력, `rag`는 동일한 발문과 보기에 시험일 이전 검색 자료를 추가한 입력이다. 모든 모델에 같은 검색 결과를 제공한다. 검색 결과가 없으면 같은 입력의 응답과 시간 기록을 재사용한다. 근거가 붙은 문항은 원문과 검색 입력을 각각 실행한다.
- 로컬 모델은 SHA-256을 확인한 Qwen3.5 또는 Gemma 3 Q4_K_M GGUF를 사용한다. 모델별 대화 구분자에 맞추고 Gemma 3에는 시스템 지시와 사용자 입력을 첫 사용자 메시지에 함께 담는다. A~D의 다음 토큰 로짓에서 하나를 고른다. 동점이면 보류한다. `--think-tokens`는 Qwen3.5에서 사고 모드를 켜고 생성 토큰 수를 제한한다. 한도에 닿으면 종료 구분자를 붙여 네 후보를 비교한다. `--steps`는 발문 방향, 요건과 예외, 보기별 적용, 부정 표현 검토를 지시한다. 두 옵션을 함께 바꾼 결과에서는 두 효과를 분리할 수 없다.
- 실행 기록에는 입력 해시, 근거 ID, 선택, 종료 상태, 토큰 수와 시간만 남기며 모델의 사고 본문을 저장하지 않는다. 외부 모델은 완결된 응답이 한 글자일 때만 선택한다. 추론 도중 실패한 요청, 거절, 복수 답변, 시간 초과는 정답률 분모에 남는다. 설정 오류는 실험 전에 거부한다.
- 비교 시간은 각 모델 호출의 경과시간이다. 토큰화와 응답 해석 및 외부 호출의 네트워크 시간을 포함한다. 모델 로딩, 공통 검색과 채점 시간은 제외한다. P95는 시간을 정렬해 95% 순위에서 올림한 값이다. CPU 부하와 모델 실행 순서에 따라 달라지므로 배포 장비에서 재측정한다.
- 비용 지표는 추가 API 요금의 추정치다. 로컬은 0달러로 두며 전력·하드웨어·서버 사용료는 포함하지 않는다. 외부 모델은 응답 사용량과 사용자가 지정한 입력·출력 단가를 곱한다. 캐시·할인·과금 구간은 별도 보정하지 않는다. 응답 사용량 또는 단가가 없으면 비용을 알 수 없으므로 해당 방식을 추천하지 않는다.

## 준비와 실행

[기존 준비 절차](EXAM_LIVE.md#실행)에 따라 저장소 바깥에 시험지 JSON, 근거 캐시, 가중치를 준비한다. `work`는 작업 폴더다. Python 3.10 이상, 로컬은 llama-cpp-python 0.3.38을 사용한다. 예시는 Bash 명령이다.

```bash
set -e
python -m tools.prepare_exam_model "$work/model" --compare 2b
python -m tools.prepare_exam_model "$work/model" --compare 9b
python -m tools.prepare_exam_model "$work/model" --compare gemma3-4b
paper=("$work/nine" bank.json cases.json supplement.json)
common=(--date 2025-07-05 --directory "$work/model" --threads 8)
python -m tools.compare_exam "${paper[@]}" "$work/9b.json" "${common[@]}" --model 9b
python -m tools.compare_exam "${paper[@]}" "$work/2b.json" "${common[@]}" --model 2b
python -m tools.compare_exam "${paper[@]}" "$work/think.json" "${common[@]}" --model 9b --think-tokens 96 --steps
python -m tools.compare_exam "${paper[@]}" "$work/gemma3-4b.json" "${common[@]}" --model gemma3-4b
```

Gemma 3는 로컬 모델이며 Gemini API와 별도다. [Gemma 3 모델 정보](https://huggingface.co/ggml-org/gemma-3-4b-it-GGUF)와 [입력 형식](https://ai.google.dev/gemma/docs/core/prompt-structure)을 참고한다. 모델 파일은 이 저장소에 포함되지 않는다.

### 외부 모델 선택 사항

기본 실행에서는 시험지가 외부로 나가지 않는다. `--allow-remote`를 켜면 시험 문제와 검색 근거가 해당 서비스로 전송되고 요금이 발생할 수 있다. [OpenAI Responses](https://developers.openai.com/api/docs/guides/text)와 [Gemini generateContent](https://ai.google.dev/api/generate-content) 각각의 환경변수 `OPENAI_API_KEY`, `GEMINI_API_KEY`를 프로세스에 설정한다. API 키를 인수나 파일에 기록하지 않는다. 이 실험 CLI는 기존 서버의 기본 LLM과 별개로 작동한다.

```bash
python -m tools.compare_exam "${paper[@]}" "$work/openai.json" --date 2025-07-05 \
  --provider openai --model "$OPENAI_MODEL" --allow-remote
python -m tools.compare_exam "${paper[@]}" "$work/gemini.json" --date 2025-07-05 \
  --provider gemini --model "$GEMINI_MODEL" --allow-remote
```

`OPENAI_MODEL`과 `GEMINI_MODEL`은 이용 가능한 실제 모델 ID로 지정한다. 외부 실행은 기본 출력 한도 512토큰, 호출당 제한시간 90초이며 `--max-output`, `--timeout`으로 조정한다. 자동 재시도는 하지 않는다. 인증 오류·요청 제한 등으로 추가 요청을 멈추면 남은 문항은 보류한다.

## 채점 및 선택

```bash
runs=("$work/9b.json" "$work/2b.json" "$work/think.json" "$work/gemma3-4b.json")
python -m tools.score_comparison "${paper[@]}" "$work/lock.json" --date 2025-07-05 --runs "${runs[@]}"
python -m tools.score_comparison "${paper[@]}" "$work/comparison.json" --date 2025-07-05 \
  --key key25.pdf --lock "$work/lock.json" --runs "${runs[@]}"
python -m tools.select_exam "$work/comparison.json" --directory "$work/model"
```

외부 모델도 비교한다면 두 명령의 runs 배열에 실행 기록을 같은 순서로 넣는다. 채점 명령에 `--rates rates.json`을 추가한다. 파일은 `{"openai/example":[1.0,4.0],"gemini/example":[1.0,4.0]}` 형태다. 예시의 모델명과 단가는 형식 설명용이다. 실제 ID와 100만 토큰당 미국 달러 단가를 순서대로 입력한다. 비교용 각 방식의 예상 비용은 전체 문항을 기준으로 계산하고, 실험 전체의 API 비용은 실제로 요청한 입력만 한 번씩 합산한다.

- 기본 선택 기준은 응답률 100%, 정답률 우선, 동률이면 문항당 비용과 P95가 낮은 순이다. 선택할 때 설치되지 않은 로컬 모델, 명시적으로 허용하지 않은 외부 모델, 인증키가 없는 모델은 제외한다. 가능한 모델이 없으면 실행을 멈춘다.
- `--max-usd`는 문항당 평균 API 비용 상한, `--max-p95-ms`는 응답시간 P95 상한이다. 둘 다 기존 측정치에 적용한다. 실제 과금액의 강제 한도가 아니다. `--tolerance-points 4`는 최고 정답률에서 4%p까지 낮은 후보 사이에서 비용과 시간을 우선한다. `--min-coverage`는 0 초과 1 이하 비율이다. 채점과 선택 두 명령에서 같은 옵션을 사용하면 같은 기준을 적용한다.
- 채점 보고서의 `leave_one_out`은 매번 1문항을 제외한 나머지 24문항의 결과만으로 모델을 정하고 제외한 문항의 답을 평가한다. 후보 모델과 검색기를 새로 학습하지 않는다. 다른 연도에 대한 일반화 검증과는 구별한다.
- 자동 실행에는 새 시험 배치와 해당 시험일을 준다. 한 시험에 한 가지 방식을 고르고 그 방식만 실행한다. 아래 명령은 로컬 후보로 한정한다. 기존 85단계 규칙과 합치는 별도 실험에는 `tools.solve_live`를 사용한다.

```bash
python -m tools.select_exam "$work/comparison.json" --directory "$work/model" \
  --batch "$next_paper" --date "$next_exam_date" --output "$work/next.json" \
  --bank bank.json --cases cases.json --supplement supplement.json
```
