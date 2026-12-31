# 형사소송법 기출 정답 평가

[211~215단계 판례의 적용 범위와 명제별 포섭 검증](EXAM_RATIO215.md)

[205~210단계 조건문 해석과 법령 참조 검증](EXAM_LOGIC210.md)

[195~204단계 명제별 포섭과 다단계 증명](EXAM_INFERENCE204.md)

[191~194단계 판례 법리와 미확정 명제 재검증](EXAM_DOCTRINE194.md)

[187~190단계 독립 증명 통합과 복합문 검증](EXAM_JOINT190.md)

[182~186단계 독립 명제 구조화와 근거 기반 규칙 등록](EXAM_RULES186.md)

[178~181단계 응답 편향·반증 검색·예외 검증](EXAM_REBUTTAL181.md)

[176~177단계 규칙 의존도와 단일 명제 모델 실험](EXAM_ISOLATION177.md)

[171~175단계 명제별 근거 검증과 조건·예외 추론 실측](EXAM_PROOF175.md)

[163~170단계 전 명제 검증과 근거별 재측정](EXAM_AUTHORITIES.md)부터는 모든 명제를 독립적으로 입증한 경우에만 정답을 확정한다. 177단계 계획에서 일부 명제만으로 답을 선택하는 방식을 제외했다.

[155~162단계 모델 비교·법리 추론과 사례 적용 재측정](EXAM_TRANSFER162.md)

[149~154단계 근거별 판단·독립 표본 검사와 기출 재측정](EXAM_READINESS.md)

[141~148단계 자동 법리 추출·판결이유 연결과 기출 재측정](EXAM_SYNTHESIS.md)

[132~140단계 근거 연결·표현 변형 검사와 기출 재측정](EXAM_GENERALIZATION.md)

[124~131단계 사례 적용·판례 범위 검증과 기출 재측정](EXAM_APPLICATION.md)

[116~123단계 근거 적합성·구성별 기여도와 독립 명제 평가](EXAM_CONTRIBUTION.md)

[105~115단계 명제 판단·조합형 추론과 기출 재평가](EXAM_REASONING.md)

[98~104단계 판례·법령 확장, 복합 검색과 재정렬 평가](EXAM_HYBRID.md)

[91~97단계 검색 누락·명제 분해와 국가직 7급 평가](EXAM_RETRIEVAL.md)

[86~90단계 모델 비교와 자동 선택](EXAM_COMPARISON.md)

[66단계 이후 로컬 LLM 평가](EXAM_LIVE.md)

[51~65단계 자동 추론 및 독립 시험 검증](EXAM_AUTONOMOUS.md)

[45~50단계 외부 시험의 모델 보조 평가 및 재채점](EXAM_TRANSFER.md)

[쟁점 검출](INTEGRATED_EVIDENCE.md), 선지 판단, 문항 선택, 정답표 대조를 분리한다. 결과는 검토용이며 학습 기록이나 원본 정답을 바꾸지 않는다. 서버의 공개 응답과도 분리한다.

## 검토한 요건과 법적 효과의 대조

`analyze` 또는 `probe`에서 `--authorities`, `--precedents`와 함께 `--reviewed-rules`를 지정한다. 32단계까지 판단된 선지는 그대로 둔다. 33단계 모델 경로는 별도로 선택할 수 있다. 37단계의 `--supplement`는 `--reviewed-rules`를 켜고 검토 단계에만 별도 판례 17건(29개 항목)을 제공한다. 기본 299건의 검색 순위는 유지한다. 아래 회귀 측정은 모델을 생략하고, 32단계의 전체 근거 추적 및 33단계 실제 모델의 예측 해시와 일치하는지 먼저 검사한다.

- 검토자가 개발용 문장을 보고 등록한 규칙이다. [규칙](../law_rag/reasoning/exam_reviewed.py)은 주체, 전제, 법적 효과를 문장 전체와 대조한다. 허용된 대립 표현만 모순으로 분류한다. 표현을 벗어나면 보류한다. 근거가 여러 개이면 모두 있어야 한다.
- 판본은 해당 연도까지의 최신 등록본을 사용한다. 두 판본 사이 연도에 과거 변경 이력이 있으면 앞뒤 판본의 해당 행 전체가 같고 등록 규정과 충돌하지 않는 경우도 허용한다. 뒤 판본에서 새로 생긴 조문은 소급 적용하지 않는다. 등록본 사이의 일시적인 개정은 별도 검토가 필요하다.
- 검증된 원문에서 필수 인용 구간의 위치와 해시를 계산한다. `analyze`는 `proposition.reviewed`에 원문 구간을 표시하고 `probe --authority-trace`는 위치와 해시만 기록한다. 실제 날짜 및 예외의 적용은 검토가 필요하다.
- [평가 기록](../evaluation/datasets/exam_reviewed_baseline.json)에 정답표를 사용하지 않고 생성한 예측과 추가 근거를 고정한다. 시험지와 내보내기 파일은 아래 32단계와 같다. 개발용 결과는 미학습 시험의 정확도를 측정하지 않는다.

```bash
python -m tools.evaluate_choices analyze '변호인은 소송계속 중의 관계 증거물을 열람할 수 있다.' \
  --year 2024 --authorities "$kb" --precedents "$cases" --reviewed-rules
extra="$HOME/.cache/legal-choices/reviewed37.json"
python -m tools.prepare_exam_precedents "$extra" --supplement --download
python -m tools.check_exam_reviewed "$kb" "$cases" papers /tmp/lc-questions.jsonl --supplement "$extra" --check
```

| 단계 | 범위 | 판단 / 184 | 응답 / 46 |
|---|---|---:|---:|
| 33 | 로컬 모델 기준 | 46 | 4 |
| 34 | 절차상 권리와 증거보전·심판 요건 | 54 | 4 |
| 35 | 증거개시와 증인신문·구속 절차의 예외 | 68 | 6 |
| 36 | 성명모용·공소장 변경과 전자정보 압수 범위 | 77 | 6 |
| 37 | 별도 판례 보강과 공소·재심·항소의 요건 확인 | 87 | 6 |
| 38 | 녹음·전자정보와 재심·불이익변경금지 | 93 | 6 |

38단계 최초 고정 결과는 94/184였다. 추가 판단 48개 중 47개가 정답표와 간접 일치했다. 군무원 9급 11번 ②에서 고지 요건의 생략을 모순으로 처리한 규칙(`oath_exceptions`)을 제외했다. 정답으로 바꾸지 않고 보류했다. 34~37단계 수치는 각 커밋 당시의 결과로, 35~37단계에는 제외 전 규칙이 포함돼 있다.

38단계 최종 판단은 93/184(50.54%)다. 기존 판단 46개와 최초 고정한 나머지 추가 판단 47개, 선택한 답 6개는 그대로다. 추가 판단 47개는 발문 방향과 최종 정답으로 유도한 진위에 모두 부합했다. 선지별 독립 검수나 미학습 평가로 해석할 수 없다. 응답한 6문항은 군무원 9급에서 모두 맞혔고 전체 기준은 6/46(13.04%)이다. 나머지 40문항은 보류했다.

위 재현 명령에 `--keys keys`를 붙이면 고정된 예측과 일치한 때만 정답표를 읽는다. 아래에서 설명한 정답표에 [2023년 국가직 9급 나형 최종정답 사본](https://gosi24.com/wp-content/uploads/2026/09/2023-국가공무원9급-필기-최종정답.pdf)을 `keys/2023-key.pdf`로 추가한다. 2023년 사본의 해시는 이번에 내려받은 파일을 기준으로 고정했다. 정답표는 검증에만 사용한다.

## 문항 제약과 추가 근거

39단계부터 검토 규칙을 실행할 때 기존 판정이 불완전하면 단일 정답을 전제로 후보를 좁힌다. 최소 두 선지의 독립 판단이 필요하다. 미판단은 충돌·자료 누락 등이 없는 경우만 허용한다. 옳은 것 또는 옳지 않은 것을 묻는 발문에서는 원하는 진위가 이미 하나 확인되거나, 반대 판단을 제외한 후보가 하나일 때만 선택한다. 비교형은 후자만 허용한다. 조합형은 모든 기호와 선택지 구성을 검증한 뒤 알려진 진위와 일치하는 선택지가 하나 남아야 한다. 미판단 선지의 진위를 채우지 않는다. 단일 정답 가정이 틀리면 결과가 달라질 수 있다.

| 단계 | 범위 | 판단 / 184 | 응답 / 46 |
|---|---|---:|---:|
| 39 | 단일정답형과 조합형 소거 추론 | 93 | 16 |
| 40 | 구속·소환·공판 출석과 압수물 처분 | 101 | 19 |
| 41 | 대법원 판결 이유·요지의 원문 구간과 법적 효과 대조 | 125 | 25 |
| 42 | 불심검문·공소장 변경·위법수집·재심 범위 | 144 | 33 |
| 43 | 국민참여재판·형사소송규칙과 판본별 조문 교차 확인 | 156 | 36 |
| 44 | 진술불능 요건과 조합형 문항의 공유 발문 결합 | 159 | 37 |

41단계부터 [검토 구간](../evaluation/datasets/exam_excerpts.json)을 사용한다. 대법원 판결요지(yo)나 판결 이유(jun)의 문단과 시작 위치는 모두 0부터 시작한다. `python -m law_rag.reasoning.exam_excerpts`로 국가법령정보센터에서 원문을 다시 읽어 문단 해시, 발췌문, 날짜와 사건번호를 확인한다. `--directory DIR`로 같은 이름의 원문(p번호.html)을 제공할 수도 있다. 예측 자체는 오프라인으로 실행한다. 시험 연도에 선고된 판결, 확인된 판례 변경, 비주류 의견은 근거로 쓰지 않는다. 선별된 문단과 개발용 표현을 직접 검토한 결과이며 법령이나 판례의 모든 변경을 탐지하지는 못한다.

42단계 최초 고정 결과는 145/184, 응답 34개였다. 군무원 23번에서 특별사면 후 재심의 실체판단 근거를 형 선고 의무로 잘못 확장한 규칙이 정답표와 어긋났다. 해당 규칙 전체를 제거하고 선지도 문항도 보류했다. 수정 뒤 144개 판단, 33개 응답, 33개 정답이다. 같은 개발 세트에서 오류를 확인하고 수정한 점에 유의한다.

43단계는 형사소송법, 형사소송규칙과 국민의 형사재판 참여에 관한 법률의 여섯 판본에서 [검토한 항목](../evaluation/datasets/exam_provisions.json)을 읽는다. `python -m law_rag.reasoning.exam_provisions`로 원문과 비교한다. `--directory DIR`로 원문(l번호.html)을 제공할 수도 있다. 앞선 판본의 조문을 사용하고, 두 판본에서 결론에 필요한 구절을 확인한다. 조문 전체가 동일할 필요는 없다. 예를 들어 부당한 신문방법에 대한 변호인의 이의권을 판단해도 수사 주체가 달라진 규정을 다른 명제에 그대로 적용하지 않는다. 연도 사이의 개정 및 경과규정은 수동 검토가 필요하다.

44단계는 제314조의 진술불능 사유를 긍정형으로 묻는 조합형 발문에서만 개별 사실에 그 요건을 결합한다. 진술불능과 특신상태는 별개의 요건이다. 예를 들어 질병명과 기억력 장애만 적힌 경우는 판단을 보류한다. 소거로 답을 결정해도 누락된 사실이나 선지 진위를 보충하지 않는다.

### 44단계 개발용 결과

38단계와 같은 46문항, 184개 판단 단위에서 선지 판단은 93개에서 159개(86.41%)로 증가했다. 기호형은 ㄱ, ㄴ 등 개별 진술을 센다. 정답을 선택한 문항은 6개에서 37개로 늘었다. 37개 응답은 정답표와 일치했고 전체 정답률은 80.43%다. 남은 25개 단위와 9문항은 보류했다. 국가직은 76/84개 판단, 19/21문항 정답이고 군무원은 83/100개 판단, 18/25문항 정답이다.

38단계 이후 추가된 66개 판단은 발문과 정답표로 유도한 진위에 모두 부합했다. 재현 명령의 `new_options`는 33단계 이후 누적 113개다. 각 단계 예측을 고정한 뒤 채점했고 개발 과정에서 같은 기출과 채점 결과를 반복 검토했다. 수동으로 등록한 문장 패턴은 어순과 표현에 민감하다. 이 결과로 미학습 기출, 다른 과목, 또는 선지별 독립 검수의 정확도를 추정할 수 없다. 33단계 모델은 재실행하지 않았고 저장된 예측 해시와 대조했다.

## 33단계 로컬 LLM을 이용한 판례와 선지의 요건 대응

`analyze`와 `probe`에서 `--case-llm-dir`을 지정하면 판례 검색과 32단계 포섭까지 실행하고, 앞에서 판단하지 못한 단일 명제만 추가로 검토한다. 별도 지문, 복합 명제, 기존 근거 충돌과 보호된 보류는 해제하지 않는다. 26단계의 `--llm-dir`은 별도 옵션이다. 두 옵션에 같은 경로를 주면 모델을 한 번만 읽는다.

1. 검색된 판례의 판시사항과 판결요지 문장 중 선지와 겹치는 세 글자 묶음을 기준으로 후보를 최대 3개 추린다. 검색 순위는 이 단계에만 쓰인다.
2. 고정한 로컬 Qwen3-0.6B가 대응하는 판례 구간을 선택한다. ‘경우’나 ‘때’로 끝나는 조건절을 감지하면 선지에서 전제 전체도 따로 선택한다. 허용된 번호 한 개씩만 받으며 0, 형식 오류, 길이 초과, 조건 일부 선택은 모두 보류한다.
3. [검증 코드](../law_rag/reasoning/exam_case_llm.py)가 선택된 구간의 원문과 등록 해시, 사건번호, 연도, 판례 변경 경고, 별개 의견 및 결론 충돌을 점검한다. 검토된 판시사항 12개와 판결요지 4개만 진위 제안에 쓸 수 있다. 긴 요지의 한 문장만 맞거나, 다른 판례가 같은 전제에 반대 결론을 제시하면 보류한다.
4. 같은 의미로 허용한 표현을 통일하고 전제와 결론의 서술어 앞부분 전체를 대조한다. 주체나 요건이 달라지면 반대 결론도 추론하지 않는다. 법적 효과가 같은 유형이고 종결부의 긍정·부정만 다르면 모순을 제안한다. 모델은 진위나 사건번호를 직접 작성할 수 없다.

`proposition.case_llm`에서 보류 사유, 판례 항목, 원문 해시 및 위치를 확인할 수 있다. `offset`은 해당 판시사항 또는 판결요지 안의 시작 위치다. `source_ranges`와 `claim_ranges`는 각각 표시된 구간과 선지의 원문 기준이며 0부터 시작하고 끝 위치는 제외한다. `probe --authority-trace`는 원문을 저장하지 않는다. `case_llm.resolved`는 후속 검증도 통과한 추가 판단 수다.

### 실행과 검증

아래 26단계의 모델 환경과 32단계의 캐시를 준비한다. 모델 추론에는 외부 API 호출이 없다.

```bash
dir="$HOME/.cache/legal-choices"
kb="$dir/authorities27.json"
cases="$dir/precedents31.json"
llm="$dir/qwen3-0.6b"
export OMP_NUM_THREADS=3
python -m tools.evaluate_choices analyze '구속영장의 발부가 전심관여에 해당하지 아니한다.' \
  --year 2026 --authorities "$kb" --precedents "$cases" --case-llm-dir "$llm"
python -m tools.check_exam_case_contrasts "$kb" "$cases" "$llm"
python -m tools.check_exam_case_llm "$kb" "$cases" papers grade7 /tmp/lc-questions.jsonl "$llm"
```

첫 예문은 판시사항 [89도612](https://www.law.go.kr/LSW/precInfoP.do?precSeq=105617)에 근거한 `truth=true`를 기대한다. [대조 실험](../tools/check_exam_case_contrasts.py)은 직접 만든 문장 16개를 사용한다. 결론의 극성만 바꾼 4쌍에서 참과 거짓을 구분했고, 영장 종류·증거조사 여부·제출 주체·사유 포함 여부를 바꾼 8개는 보류했다. 이 실험은 검토한 판례의 표현을 변형한 검사이므로 기출 정확도로 해석할 수 없다.

[33단계 회귀 기준](../evaluation/datasets/exam_case_llm_baseline.json)은 시험지별 기존 예측 해시와 32단계의 근거 추적 해시를 확인한 뒤 생성했다. Legal Choices 중복 제외와 시험지 분리는 32단계와 같다. 추가 판단이 없어 정답표를 새로 읽지 않았다.

| 평가 집합 | 선지 | 추가 검토 가능 | 모델 호출 | 구간 선택 | 추가 판단 | 최종 판단 | 응답 문항 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 개발용 시험 5개 | 184 | 135 | 29 | 25 | 0 | 46 | 4 / 46 |
| 별도 2021년 국가직 7급 | 96 | 84 | 20 | 17 | 0 | 1 | 0 / 24 |

모델이 선택한 구간 중 37건은 자동 판단용으로 검토된 범위 밖이었고 4건은 선택한 전제와 조건절 전체가 일치하지 않았다. 나머지 1건은 판시사항 묶음 또는 의견 구분에 대한 추가 검토가 필요했다. 모델 자체가 선택을 보류한 선지는 7개였다. 두 집합 모두 기존 판단 수와 응답 문항 수가 그대로다. 같은 법리를 다른 표현으로 쓴 기출까지 적용하려면 보류된 후보의 조건과 예외를 먼저 검토해야 한다.

## 32단계 판례 사실관계 대응과 법률 요건 포섭

`analyze`와 `probe`에 `--apply-cases`를 추가하면 31단계가 보류한 선지를 다시 검토한다. 법령과 판례 캐시가 모두 필요하다. 검토된 판시사항과 판결요지에 한해 주체, 행위, 시점, 조건, 예외 및 결론을 비교한다. 검색 순위와 사실관계 유사도는 진위의 근거로 쓰지 않는다. 옵션을 생략하면 기존 평가 경로를 유지한다.

### 실행

```bash
dir="$HOME/.cache/legal-choices"
kb="$dir/authorities27.json"
cases="$dir/precedents31.json"
# 이미 캐시를 준비했다면 두 수집 명령은 생략할 수 있다.
python3 -m tools.prepare_exam_authorities "$kb" --download
python3 -m tools.prepare_exam_precedents "$cases" --download
python3 -m tools.evaluate_choices analyze \
  '검사가 피의자 A를 신문하면서 A에게 사전에 진술거부권을 고지하지 않은 경우 진술의 임의성이 인정되더라도 A의 진술은 증거능력이 없다.' \
  --year 2026 --authorities "$kb" --precedents "$cases" --apply-cases
```

위 예시에서는 [92도682](https://www.law.go.kr/LSW/precInfoP.do?precSeq=122291)와 [2008도8213](https://www.law.go.kr/LSW/precInfoP.do?precSeq=138989)의 공통된 요건을 대조해 `truth=true`를 제안한다. 같은 명칭의 반복은 한 사람으로 연결한다. `A에게`를 `B에게`로 바꾸면 인물 대응이 불명확하므로 보류한다.

- `proposition.application.proofs`에는 판례의 항목 번호와 적용한 규칙, 대응한 요건이 기록된다. 상세 분석의 `source_ranges`와 `claim_ranges`는 각각 `normalized_source`와 `normalized_claim`에서 0부터 시작하며 끝 위치는 제외한다. `source_field`는 판시사항과 판결요지를 구분한다.
- 주체·조건 등이 충족된 채 결론만 뒤집히면 모순을 제안한다. 전제가 달라지면 원래 결론을 반대로 적용하지 않는다. 상세 분석에서 나머지 요건과 결론이 일치하면 `differences`로 한 구간의 누락·변경 후보를 보여 준다. 부분 일치는 증명에 사용하지 않는다.
- 한 선지 안의 사실 문장과 ‘이 경우’로 이어지는 결론은 허용한 연결 표현에 한해 하나의 조건문으로 대조한다. 별도 지문, 미지원 복합문, 여러 인물의 자유로운 지시어는 자동 적용 범위에서 제외한다.
- [2004도7900](https://www.law.go.kr/LSW/precInfoP.do?precSeq=84842)의 직권조사와 증명책임처럼 서로 다른 요지에 의존하는 결합 명제는 양쪽을 모두 확인한다. 한쪽만 인용할 수 있으면 보류한다.
- 판례 변경 경고, 동일 연도, 연도 미상, 충돌, 선행 판단의 보호 사유를 검사한다. 의견이 갈린 [2009도6788](https://www.law.go.kr/LSW/precInfoP.do?precSeq=163896)은 다수의견 구간 안에서만 대조한다. 모델이 뒤에서 거부한 판단은 해소 수에 포함하지 않는다.
- `probe --authority-trace`에는 선지와 판례 원문을 넣지 않는다. `application.resolved`는 최종 판단까지 남은 32단계 추가분이다. 기존 `precedents.resolved`와 구분한다.

### 측정 범위와 재현

[검토 규칙](../law_rag/reasoning/exam_holding_patterns.py)은 개발용 선지를 보고 구성했다. 판결요지의 특정 문구와 요건을 연결하는 규칙, 원문 문장에서 직접 추출한 구간, 기존에 검토한 판시사항 8개의 종결형 변환을 사용한다. 판례 299건 모두의 법리를 자유롭게 적용하는 기능은 아니다. 새 판례와 법 개정, 개별 사실의 법적 중요성은 검토가 필요하다.

| 평가 집합 | 선지 수 | 31단계 판단 | 32단계 판단 | 보류 해소 | 응답 문항 |
|---|---:|---:|---:|---:|---:|
| 개발용 5개 시험 | 184 | 33 | 46 | 13 / 151 | 4 / 46 |
| 별도 2021년 국가직 7급 | 96 | 1 | 1 | 0 / 95 | 0 / 24 |

개발용 선지 판단 비율은 17.9%에서 25.0%로 늘었다. 추가 13개 중 9개는 단일 선택형의 정답과 발문 방향을, 4개는 정답 조합에 해당 기호가 포함되는지를 대조했고 모두 일치했다. 이는 정답표를 통한 간접 검증이다. 독립적인 법률가 검토나 미학습 시험 정확도를 의미하지 않는다. 문항 응답 수에는 변화가 없다.

31단계와 같은 시험지, 29단계의 정답표 폴더 및 문제은행 내보내기 파일을 사용한다. 기존 판단과 근거 추적 해시를 대조하고 [32단계 회귀 기준](../evaluation/datasets/exam_application_baseline.json)이 일치한 후에만 정답표를 읽는다. `--keys`를 생략하면 정답 대조 없이 실행한다.

```bash
(cd ../Legal_Choices && bash run.sh export-lr) > /tmp/lc-questions.jsonl
python3 -m tools.check_exam_case_application "$kb" "$cases" papers grade7 \
  /tmp/lc-questions.jsonl --keys keys
```

## 31단계 대법원 판례와 사실관계 검색

기존 형사소송법 근거 30건을 포함해 대법원 형사 판례 299건을 등록했다. [등록 목록](../evaluation/datasets/exam_precedents.json)에는 국가법령정보센터 판례 ID, 사건번호, 선고일과 추출 결과의 SHA-256을 저장한다. 원문 HTML, 당사자 목록, 로컬 캐시와 시험지는 커밋하지 않는다. 원문은 `https://www.law.go.kr/LSW/precInfoP.do?precSeq=` 뒤에 ID의 숫자 부분을 붙여 확인한다.

### 준비와 사용

Python 3.10 이상에서 저장소 루트를 기준으로 실행한다. 기존 27단계 캐시를 재사용할 수 있다. 최초 준비 시 두 명령은 국가법령정보센터에 접속한다. 준비 후에는 로컬 검색만 수행한다.

```bash
dir="$HOME/.cache/legal-choices"
kb="$dir/authorities27.json"
cases="$dir/precedents31.json"
python3 -m tools.prepare_exam_authorities "$kb" --download
python3 -m tools.prepare_exam_precedents "$cases" --download
python3 -m tools.evaluate_choices knowledge --reference 2019도13290 \
  --year 2026 --authorities "$kb" --precedents "$cases"
python3 -m tools.evaluate_choices search '임의동행 중 피내사자의 변호인 접견' \
  --year 2026 --limit 3 --authorities "$kb" --precedents "$cases"
python3 -m tools.evaluate_choices analyze '임의동행된 피의자와 피내사자에게 변호인의 접견교통권이 인정된다.' \
  --year 2026 --authorities "$kb" --precedents "$cases"
```

- `knowledge`는 해당 연도까지의 집계와 지정한 사건의 상세 내역을 반환한다. `--reference`는 사건번호, 판례 ID 또는 판시사항 ID를 받는다. 입력하지 않으면 집계만 표시한다.
- `search`의 `precedents`에는 판시사항, 판결요지, 조건과 결론 후보, 참조조문, 인용 관계, 사실 후보와 원문 위치가 담긴다. 판시사항과 요지는 쟁점별로 대응한다. 사실 후보는 **사건 전체**에서 찾은 문장이므로 해당 쟁점의 전제인지 별도로 검토한다.
- `analyze`와 `probe`는 `--precedents`를 주면 30단계까지 실행하고 보류된 선지에 판례 검색을 추가한다. 위 분석 예시의 근거는 `p113826.1`이다. `--passage`의 별도 사실관계는 유사 문장 검색에만 쓴다. `probe --authority-trace`는 문장 대신 원문 위치와 해시 및 근거 ID를 기록한다. 새 옵션을 생략하면 기존 동작이 유지된다.

### 수집과 검토

기존 인용망과 저장소의 사건번호·판례 ID를 출발점으로 삼았다. 27단계 미등록 인용 사건 62건 중 43건이 이번 목록에 포함됐다. 299건의 선고일은 1971-07-06부터 2026-03-19까지다. 형사소송법 외 쟁점도 포함하며 특정 기간의 전수 수집 자료가 아니다.

`--download`는 완성된 캐시가 있으면 검증 후 재사용한다. 새 파일에 수집할 때에는 최대 세 건씩 요청하며 중단 시 같은 경로로 재실행하면 검증한 중간 파일을 재사용한다. 로컬 HTML 폴더가 있으면 `--html-dir`로 `p숫자.html`을 읽는다. 사건번호·선고일·법원·섹션 확인에 실패하거나 등록된 해시가 달라지면 완성본을 교체하지 않는다. 해시는 정규화한 판결 이유의 해시와 추출 결과를 포함하며 사이트 화면 장식의 변경은 허용한다.

```bash
# 다운로드 없이 미등록 사건번호 확인
python3 -m tools.discover_exam_precedents "$kb" "$dir/pending31" --precedents "$cases"
# 필요할 때만 등록 판례가 인용한 사건을 최대 두 건 수집
python3 -m tools.discover_exam_precedents "$kb" "$dir/pending31" --precedents "$cases" --download-limit 2
# 별도 보관 중인 HTML 한 건의 추출 결과와 등록 후보 해시 확인
python3 -m tools.prepare_exam_precedents "$dir/pending31/p123456.html" --inspect
```

마지막 명령의 파일명은 실제 수집한 파일명으로 바꾼다. 미등록 인용 사건은 674건이다. 후보는 기존 27단계용 보류 폴더와 구분해 저장한다. 원문, 인용 위치, 중복, 판시사항 대응, 변경 여부를 검토하고 등록 목록에 반영한 후 별도 캐시를 만든다. 신규 사건은 검색 후보로만 사용한다. 자동 판단용 근거는 별도 코드 검토와 대조 시험을 거친다.

### 추출 범위와 판단 제한

- 판시사항·판결요지 747개 항목 중 5개는 구형 기호의 순서나 대응이 불명확해 묶음으로 보존했다. `[1]`과 `[2]` 등 숫자 번호가 어긋나면 등록에서 제외한다. 단일 적극·소극 표시 210개, 조건 구간 후보 520개를 검출했다. 단서와 의견 구분은 표현에 의존하므로 누락될 수 있다.
- 218건에서 기록 서술 후보 300개와 원심 판단 후보 254개를 추출했다. 주문·당사자 칸을 제외하고 판결 이유의 줄바꿈을 기준으로 문단을 세며 공백을 정규화한다. 문단은 1부터, 문단 안 문자 위치는 0부터 세고 끝 위치는 제외한다. 인물·시점·행위 언급의 좌표는 추출 문장 내부 기준이다. 언급만으로 행위자나 사실의 진위를 확정하지 않는다.
- 참조판례와 이유에서 인용 기록 1,399개를 찾았다. 같은 사건쌍은 변경 경고 여부별로 첫 위치를 보존한다. 21개 경고는 확인이 필요한 인용으로, 변경 범위나 법리 폐기 판정이 아니다. 연도 이후 사건은 검색에서 제외한다. 같은 해, 연도 미지정, 변경 경고, 반대 방향의 동일 명제, 별개의견과 보호된 보류는 새 판단을 막는다. 전체 판례 변경 이력이나 현재 법령의 유효성을 보증하지 않는다.
- 검토한 8개 판시사항에만 표시 방향과 전체 문장의 일치를 요구한다. 긍정·부정 종결형을 바꿔 대조하며 주체나 조건 생략, 한정어 추가, 유사도 점수로 판단을 확대하지 않는다. 30단계의 기존 결론은 유지한다.

### 재현 결과

아래 경로는 30단계와 같은 시험지 및 제외 목록이다. [회귀 기준](../evaluation/datasets/exam_precedent_baseline.json)에 판례 집계, 후보 수, 판단 결과와 추적 해시를 기록했다.

```bash
python3 -m tools.check_exam_precedents "$kb" "$cases" papers grade7 /tmp/lc-questions.jsonl
```

| 시험 집합 | 문항 / 선지 | 판례 검색 선지 | 사실 후보 포함 | 전체 판단 선지 | 응답 문항 | 추가 판단 |
|---|---:|---:|---:|---:|---:|---:|
| 개발용 5개 시험 | 46 / 184 | 151 | 135 | 33 | 4 | 0 |
| 별도 2021년 국가직 7급 | 24 / 96 | 91 | 81 | 1 | 0 | 0 |

검색한 242개 선지 모두에 후보가 있었다. 이 수치는 후보의 적합도나 정답률을 측정하지 않는다. 작성한 검색 예시 8개에서 목표 판례가 모두 1위였다. 검토한 8개 판시사항에서 동일 문구를 합친 7개 명제의 긍정·부정 14개가 기대 방향과 일치했다. 그중 4개는 기존 경로가, 10개는 새 경로가 판단했다. ‘항상’을 추가한 14개는 전부 보류했다. 원문에서 생성한 대조 시험으로 미학습 선지에 대한 일반화 성능은 별도 평가가 필요하다.

## 30단계 쟁점별 검색과 복수 근거 결합

`--authorities`와 `--discover`를 같이 사용한다. `search`에서는 기존 검색과 재정렬한 후보를 나란히 반환한다. `analyze`와 `probe`에서는 29단계까지의 판단을 유지하고 보류된 선지에만 추가 탐색을 적용한다. 기존 `--expand`와 기본 채점 경로도 계속 쓸 수 있다. 캐시를 준비한 뒤에는 외부 검색이나 유료 모델 호출이 없다.

### 사용 예시

```bash
kb="$HOME/.cache/legal-choices/authorities27.json"
# 캐시가 없는 경우에만 실행
python3 -m tools.prepare_exam_authorities "$kb" --download
python3 -m tools.evaluate_choices search '증거를 미리 확보하는 절차' \
  --year 2026 --limit 8 --authorities "$kb" --discover
python3 -m tools.evaluate_choices analyze '공판준비기일에는 피고인의 출석이 필수적인 요건이 아니다.' \
  --year 2024 --authorities "$kb" --discover
```

첫 번째 예에서 `discovery.issues`는 증거보전이고, `discovered_sources`에 제184조가 포함된다. 두 번째 예에서는 [제266조의8](https://www.law.go.kr/법령/형사소송법/제266조의8) 제1항과 제5항을 함께 대조해 `attendance`를 기록한다. 일반적인 출석 요건에 관한 검토용 판단이다. 피고인이 이미 소환됐다는 조건을 추가하면 이 규칙을 적용하지 않는다.

### 근거가 선택되는 과정

1. [쟁점 검색](../law_rag/reasoning/exam_issue_search.py)은 29개 형사절차 쟁점의 관련 표현과 기존 개념 어휘를 활용한다. 원문과 최대 5개 절을 별도로 검색한다. ‘수사기록을 보여 달라’ 같은 표현을 증거개시 쟁점에 연결할 수 있다. 검색용 표현 확장은 진위 판단에 쓰는 선지 원문을 바꾸지 않는다.
2. 최초 후보가 다루지 못한 연속 세 글자 조각이 3개 이상이면 최대 30개 조각으로 한 번 더 조회한다. 상위 후보 10개에서 같은 조의 앞뒤 항, 조문 참조와 사건번호를 한 단계 따라간다. 후보는 중복을 제거해 128개로 제한한다.
3. 원문·절별 순위, 명시 인용, 쟁점 경로, 이미 고른 근거가 설명하지 못한 문구를 함께 고려한다. 25자를 초과하는 선지에서 재정렬로 문구 중복률이 떨어지면 기존 상위 목록을 보존한다. 화면의 상위 목록 밖에서도 검증용 후보군의 자료가 쓰일 수 있다.
4. [근거 결합](../law_rag/reasoning/exam_issue_inference.py)은 최대 4개 절의 요건을 모두 확인한다. 조문의 사용 가능 상태, 주체, 상대방, 적용 조건과 법적 효과를 비교한다. 제266조의8 제1항은 등록 기준의 주어와 기일 어순만 바뀌었는지 두 문장 전체를 대조한다. 다른 범위 검토 대상 조문은 이 예외를 통과할 수 없다.
5. 근거가 충돌하거나 일부 절을 검증할 수 없으면 새 결론을 보류한다. 공유 지문, 인용문, 불명확한 단서, 기존 모델의 거부를 검색 점수로 해제하지 않는다. 절별 판단 결과가 모두 있고 하나 이상이 모순인 연언은 거짓을 제안한다. 새 판단이 포함된 문항은 모든 선지를 판단해야 답을 선택한다.

`analyze`에서 `proposition.discovery`의 `initial`, `ranked`, `support_paths`는 최초 후보, 재정렬한 목록, 실제 근거의 유입 경로다. `alignment.steps`에서 적용한 조항과 판본, 조건, 근거별 비교값을 확인한다. `probe --authority-trace`는 문제 원문 없이 검색 내역과 선지별 최종 보류 여부를 남긴다. `discovery.combined`는 서로 다른 근거 ID가 최소 두 개인 추가 판단 수다. 같은 조문의 서로 다른 항도 별도 근거로 센다.

### 평가 결과

| 자료 | 29단계 선지 | 30단계 선지 | 29단계 응답 | 30단계 응답 |
| --- | ---: | ---: | ---: | ---: |
| 개발용 국가직 9급 개론 2023~2026 | 6/84 | 7/84 | 0/21 | 0/21 |
| 개발용 군무원 9급 2026 | 18/100 | 26/100 | 3/25 | 4/25 |
| 개발용 합계 | 24/184 | 33/184 | 3/46 | 4/46 |
| 별도 국가직 7급 2021 | 1/96 | 1/96 | 0/24 | 0/24 |

개발용 160개 보류 중 9개를 추가로 판단했고, 7개에 복수 근거를 사용했다. 군무원 9번은 ①과 ②의 서류 송달·송부 및 제출 명령·설명 요구, ③의 기일 지정 신청·변호인 선정·출석 요건을 대조했다. 기존에 판단한 ④와 결합해 ③을 선택했다. 응답한 네 문항은 정답표와 일치했다. 새 선지 9개도 발문 방향과 단일 정답에서 추정한 값과 일치했다. 간접 일치도는 선지별 독립 정오 검증을 대신할 수 없다. 별도 시험의 응답 수가 늘지 않아 미학습 자료에 대한 성능 개선은 아직 확인되지 않았다.

- 자체 작성 쟁점 질의 16개에서 지정한 조문 또는 사건번호가 상위 8개에 포함된 경우는 10개에서 16개로 늘었다. 개발 중 확인한 검색 예시이며, 항 단위의 법적 적합성과 새로운 질의의 성능을 보장하지 않는다.
- 29단계에서 단일 근거와의 문구 중복이 낮았던 123개를 고정했다. 상위 8개 근거를 합쳐 선지의 고유한 연속 세 글자 조각을 얼마나 포함하는지 측정했다. 평균은 36.39%에서 41.70%로, 45% 이상인 선지는 35개에서 44개로 늘었다. 91개가 개선됐고 15개는 기존 목록을 보존했다. 이 집단의 실제 추가 판단은 3개다.
- 법령은 기존 시행본 4개, 판례는 기존 30건 범위다. 시험 연도 기준 판본 선택과 한정된 검토 규칙을 사용한다. 모든 시험 시행일의 법령이나 개별 판례의 전체 사실관계까지 검증한 결과는 아니다.

### 재현 방법

29단계와 동일한 디렉터리 구조를 사용한다. [검증 도구](../tools/check_exam_discovery.py)는 29단계의 입력·예측·근거 기록과 기존 선지 판단이 유지되는지 확인한다. 복수 근거 판단은 인용한 항을 하나씩 후보군에서 제외해 결론을 재검증한다. [30단계 회귀 기준](../evaluation/datasets/exam_discovery_baseline.json)과 일치한 후에만 선택적으로 정답표를 읽는다.

```bash
(cd ../Legal_Choices && bash run.sh export-lr) > /tmp/lc-questions.jsonl
python3 -m tools.check_exam_discovery "$kb" papers grade7 /tmp/lc-questions.jsonl --keys keys
```

정답표를 준비하지 않은 경우에는 `--keys keys`를 생략한다. 정상 종료 시 `PASS issue discovery`가 출력된다. 원본 시험지와 정답표, 근거 원문 캐시는 Git에 저장하지 않는다.

## 29단계 미판단 사유 진단과 추가 근거 대조

### 실행 방법

`--diagnose`는 28단계의 판단을 유지하고 미판단 사유를 분류한다. `--expand`는 진단 후 근거가 충분한 선지만 다시 판단한다. 두 옵션은 `analyze`와 `probe`에서 `--align`을 포함하며 검증된 `--authorities` 캐시가 필요하다. 기존 옵션과 원본 DB, 공개 API는 그대로다.

```bash
kb="$HOME/.cache/legal-choices/authorities27.json"
# 캐시가 없을 때만 실행
python3 -m tools.prepare_exam_authorities "$kb" --download
claim='공판준비절차에서 법원은 증거신청을 하도록 할 수 있고, 증거조사의 순서 및 방법을 정할 수 있다.'
python3 -m tools.evaluate_choices analyze "$claim" --year 2026 --authorities "$kb" --diagnose
python3 -m tools.evaluate_choices analyze "$claim" --year 2026 --authorities "$kb" --expand
```

예제에서 최초 분류는 `compound_review`다. [형사소송법 제266조의9](https://www.law.go.kr/법령/형사소송법/제266조의9)의 같은 절차·같은 주체가 가진 두 권한을 각각 확인하면 `listed_power`와 `truth=true`가 나온다. 두 번째 권한을 확인할 수 없다면 결론을 보류한다. 목록에 없는 행위의 금지는 추론하지 않는다.

- [진단 코드](../law_rag/reasoning/exam_coverage.py)는 기존 판단이 없는 선지에 `proposition.diagnosis`를 붙인다. `category`는 우선 점검 사유, `next_check`는 후속 검토 항목이다. `prior_hold`, `rules`, `outcome`, `final_hold`로 재검토 경로를 추적한다. 실제 적용 근거는 `alignment.steps[].sources`에 있다.
- `probe`의 `diagnostics`는 최초 분류, 추가 판단 수, 남은 사유와 검토 항목을 집계한다. `--authority-trace`를 함께 사용하면 원문 없이 단위별 진단을 남긴다. 진단용 후보는 상위 8개 중 정규화한 선지의 고유한 연속 세 글자 조각을 가장 많이 포함한 근거다. 단일 후보가 45% 미만이면 `weak_overlap`으로 분류하고, 8개를 합쳤을 때 45% 이상이면 여러 근거의 결합 가능성을 먼저 점검한다. 이 기준은 검토 순서를 정하는 휴리스틱이다. 실제 근거 누락을 확정하거나 참·거짓을 정하지 않는다.
- [추가 대조 규칙](../law_rag/reasoning/exam_projections.py)은 양태와 어순의 제한적 변형, 같은 조건과 주체가 있는 두 근거의 생략 복원, 같은 판본의 조문 표제와 앞 항 참조, 열거된 행위, 조건이 보존된 중첩 단서를 처리한다. `compound_review`는 전체 절과 예외를 모두 확인한 지정 규칙만 해제할 수 있다. 지문 의존, 판본 불확실성, 충돌과 모델의 거부는 유지한다. 새 판단이 포함된 문항은 모든 선지의 판단이 필요하다.
- 추가 판례는 [98도2111](https://www.law.go.kr/LSW/precInfoP.do?precSeq=117090), [2017도17628](https://www.law.go.kr/LSW/precInfoP.do?precSeq=193122), [2006모646](https://www.law.go.kr/LSW/precInfoP.do?precSeq=84875), [2007도10937](https://www.law.go.kr/LSW/precInfoP.do?precSeq=85556), [92모21](https://www.law.go.kr/LSW/precInfoP.do?precSeq=604753)의 검토한 쟁점만 지원한다. 사건번호, 판시사항·요지 해시, 주체와 사실 전제가 일치해야 한다. 15개 자체 작성 대조 예제로 해당 규칙을 직접 확인한다. 미등록 사실관계나 다른 판례에 자동 적용하지 않는다.

### 재현 결과

| 평가 자료 | 28단계 선지 | 29단계 선지 | 29단계 응답 |
| --- | ---: | ---: | ---: |
| 개발용 국가직 9급 개론 2023~2026 | 0/84 | 6/84 | 0/21 |
| 개발용 군무원 9급 2026 | 15/100 | 18/100 | 3/25 |
| 개발용 합계 | 15/184 | 24/184 | 3/46 |
| 별도 국가직 7급 2021 | 1/96 | 1/96 | 0/24 |

기존 46문항은 이번 규칙 개발에 활용했다. 169개 보류 중 9개를 추가로 판단했다. 최종 정답표와 발문 방향에서 간접 추정한 값과 새 판단 9개가 일치했다. 개별 선지의 독립적인 정오 검증이나 미학습 정확도로 볼 수 없다. 응답한 군무원 세 문항은 그대로다. 남은 160개 중 단일 후보와 문구 중복이 낮은 123개는 8개를 합쳐도 낮은 88개와 여러 후보로 분산된 35개다. 다른 37개는 복합문 16개, 주체 5개, 판본 등 출처 상태 4개, 열거 4개, 조건 3개, 판례 3개, 참조와 예외 각 1개다.

별도 시험은 [2021년 국가직 7급 가책형](https://cbtnow.kr/시험/7급-국가직-형사소송법/2021년/pdf/)이다. 기존 문제은행, 9급 5개 시험지 및 종전 7급 6개 시험지와 세 글자 조각의 자카드 유사도가 0.85 이상인 선지가 하나라도 있는 문항을 제외했다. 25문항 중 1문항을 제외했다. 새 판단이 없어 다른 시험에 대한 일반화 개선은 확인되지 않았다. 해당 연도는 2012년 시행본만 후보로 쓸 수 있어 판본 제한도 있다.

### 검증 절차

28단계의 문제지 다섯 개를 `papers`에, [7급 자료 목록](../evaluation/datasets/exam_holdout_baseline.json)의 여섯 PDF와 `2021.pdf`를 `grade7`에 준비한다. [검증 도구](../tools/check_exam_coverage.py)가 문제지 해시, 종전 예측과 판단 근거 보존, 단위별 결과 및 [회귀 기준](../evaluation/datasets/exam_coverage_baseline.json)을 검사한다.

```bash
(cd ../Legal_Choices && bash run.sh export-lr) > /tmp/lc-questions.jsonl
python3 -m tools.check_exam_coverage "$kb" papers grade7 /tmp/lc-questions.jsonl
```

정상 종료 표시는 `PASS coverage diagnostics`다. 선택적으로 `--keys keys`를 추가하면 예측과 근거 기록 검증을 마친 후에만 정답표를 연다. `keys` 폴더에 28단계의 `military-key.pdf`와 [2024 가](https://gosi24.com/wp-content/uploads/2026/09/2024-국가공무원9급-필기-최종정답.pdf), [2025 나](https://gosi24.com/wp-content/uploads/2026/09/2025-국가공무원9급-필기-최종정답.pdf), [2026 가](https://gosi24.com/wp-content/uploads/2026/09/2026-국가공무원9급-필기-최종정답.pdf) 정답표를 각각 `2024-key.pdf`, `2025-key.pdf`, `2026-key.pdf`로 둔다. 원문, 정답표 및 모델 파일을 저장소에 넣지 않는다.

## 28단계 검색 근거와 선지의 요건별 함의·모순 판단

`--authorities`에 `--align`을 추가하면 검증된 법령·판례가 선지의 주장을 뒷받침하는지 확인한다. 결과는 검토용이다. 기존 평가와 비교할 수 있도록 옵션을 생략하면 27단계 경로를 유지한다. 원본 DB, 정답표, 공개 API와 기존 `freeze`·`score`의 스키마를 바꾸지 않는다.

### 한 선지 분석하기

```bash
kb="$HOME/.cache/legal-choices/authorities27.json"
python3 -m tools.prepare_exam_authorities "$kb" --download
python3 -m tools.evaluate_choices analyze '약식명령은 정식재판을 청구한 때에 효력을 잃는다.' \
  --year 2026 --authorities "$kb" --align
python3 -m tools.evaluate_choices analyze '약식명령은 정식재판의 청구가 있는 때에 그 효력을 잃는다.' \
  --year 2026 --authorities "$kb" --align
```

두 표현 모두 ‘청구’를 기준 시점으로 인식한다. [형사소송법 제456조](https://www.law.go.kr/법령/형사소송법/제456조)의 효력 상실 시점과 선지의 시점을 대조한다. `proposition.alignment.steps`의 `effective_event`에 청구에 의한 판결과 청구 자체가 각각 표시되고 `contradiction`을 제안한다.

### 결과 읽기

- `proposition.authority.candidates`는 27단계 검색 결과다. [요건 대조](../law_rag/reasoning/exam_requirement_alignment.py)는 상위 8개까지 별도로 검사한다. `nearest`는 가장 가까운 후보와의 차이이며 실제 판정에 쓰인 자료는 `steps[].sources`에서 확인한다. 관련 조문을 연결하면 순위 밖 근거도 포함될 수 있다.
- `requirements`는 주체, 조건, 예외, 행위, 양태, 수치와 절차를 비교한다. `same`, `missing`, `added`, `different`는 표현의 차이를 가리킨다. 예를 들어 권한을 부여받은 사람 목록에 이름이 없다는 이유만으로 금지를 추론하지 않는다.
- [비교 규칙](../law_rag/reasoning/exam_evidence_frames.py)은 전체 적용 범위를 확인한 뒤 `scope`에 공통 전제, `basis`에 비교 기준, `expected`와 `asserted`에 근거와 선지의 값을 남긴다. 허용·금지·의무·의무 없음은 방향에 따라 대조한다. 기간은 대상과 단위가 같은 고정 기간에 한정한다. 절차상 동시 이행과 이후의 기한, 청구와 판결, 예외적 구술 허용과 일반적 서면 의무 등을 구별한다.
- 두 독립된 문장 또는 한 조문에서 전항을 받는 후속 절을 결합할 수 있다. [제448조](https://www.law.go.kr/법령/형사소송법/제448조)처럼 후속 항이 전항을 지시할 때는 동일 조문의 바로 앞 항이 확인되어야 한다. [제250조](https://www.law.go.kr/법령/형사소송법/제250조)의 형 선택 기준은 제249조의 시효표와 함께 확인한다. 일부 절만 대응되면 `partial`로 보류한다.
- 판례는 [대법원 2000도5701](https://www.law.go.kr/LSW/precInfoP.do?precSeq=81638)과 [2002모81](https://www.law.go.kr/LSW/precInfoP.do?precSeq=191889)의 첫 번째 요지 중 검토한 긴급체포 쟁점에 한정한다. 상황의 기준시점·판단 주체·재량·위법성의 전제를 대조한다. 다른 판례와 미등록 인용 후보는 검색용이다.
- 27단계에서 판본 차이로 보류한 조문도 해당 시험 연도까지 확보한 최신 두 시행본의 항 전체가 동일하고 그중 앞선 판본이 시험 연도 전에 시행됐으면 대조할 수 있다. 주의 주석과 등록 기준의 충돌은 제외한다. 일부 시행본만 비교하므로 실제 시험일의 시행법이나 모든 경과규정을 보증하지 않는다.
- `entailment`는 참, `contradiction`은 거짓을 제안하고 `neutral`은 새 결론을 내리지 않는다. 기존 판단과 충돌하면 보류한다. 지문이 필요한 사례형이나 별도 속성을 묻는 발문은 새 경로로 확정하지 않는다. 새 판단이 포함된 문항은 모든 선지의 결론이 있어야 답한다. `--align`은 로컬 규칙으로 실행하며 LLM을 필수로 요구하지 않는다.

### 예측 고정과 재현

27단계의 [원본 PDF 목록](../evaluation/datasets/exam_authority_baseline.json)에 맞춰 별도 디렉터리에 `2023-intro.pdf`부터 `2026-intro.pdf`, `2026-military.pdf`를 준비한다. 마지막 파일은 군무원 **9급**이다. [28단계 회귀 기준](../evaluation/datasets/exam_requirements_baseline.json)의 `key_source`는 2026년 7월 4일 시행 일반군무원 최종 정답표다.

```bash
(cd ../Legal_Choices && bash run.sh export-lr) > /tmp/lc-questions.jsonl
python3 -m tools.check_exam_requirements "$kb" /path/to/papers /tmp/lc-questions.jsonl \
  --military-key /path/to/military-key.pdf
pdftotext -raw /path/to/papers/2026-military.pdf /tmp/military28.txt
python3 -m tools.evaluate_choices probe /tmp/military28.txt --year 2026 --raw-paper \
  --exclude-export /tmp/lc-questions.jsonl --authorities "$kb" --align --authority-trace
```

[평가 도구](../tools/check_exam_requirements.py)는 원본 해시와 중복 제외 후 입력 해시를 확인한다. 다섯 시험의 모든 예측과 근거 기록을 고정하고 회귀 기준과 대조한 후에만 선택적으로 정답표를 읽는다. `--military-key`를 생략하면 예측과 근거 재현만 확인한다. 정상 종료 표시는 `PASS requirement alignment`이다.

| 자료 | 27단계 판단 | 28단계 판단 | 28단계 응답 | 정답표 일치 |
| --- | ---: | ---: | ---: | ---: |
| 군무원 9급 2026년 진단용 | 0/100 | 15/100 | 3/25 | 3/3 |
| 국가직 9급 개론 2023~2026년 별도 평가 | 0/84 | 0/84 | 0/21 | 산출 불가 |
| 전체 | 0/184 | 15/184 | 3/46 | 3/3 |

군무원은 규칙 개발에 활용했다. 1번 ③, 4번 ①, 24번 ②를 선택했다. 25번은 세 선지를 판단했지만 나머지 한 선지의 요건이 충분히 대응되지 않아 답하지 않았다. 15개 판단은 단일 정답과 발문 방향에서 간접 추정한 값과 일치했다. 가장 적절한 선지 등을 고르는 문제라 개별 진위가 독립적으로 검증됐다는 뜻은 아니다. 별도 평가한 개론에서는 80문항 중 기존 자료와 겹치는 59문항을 제외했다. 남은 21문항의 84개 단위 중 5개는 일부만 대응됐고 79개는 미해결이다. 새 시험에 대한 일반화 성능은 아직 확인되지 않았다.

## 27단계 법령·판례 명제 추출과 미학습 선지의 근거 검색

기존 620개 기준과 별도로 국가법령정보센터 자료를 읽고 형사소송법 조항과 대법원 판시사항·판결요지를 색인한다. `--authorities`를 지정할 때만 확장 경로를 쓴다. 모델이나 유료 API가 필요 없다. 원본 DB, 채점용 `freeze`·`score`, 공개 API는 바뀌지 않는다.

### 준비와 실행

저장소 루트에서 실행한다. 최초에만 등록된 34건을 요청한다. 법령만 준비하려면 첫 명령에 `--statutes-only`를 추가한다. 나중에 같은 캐시 경로에 이 옵션 없이 실행하면 빠진 판례를 채운다.

```bash
kb="$HOME/.cache/legal-choices/authorities27.json"
python3 -m tools.prepare_exam_authorities "$kb" --download
python3 -m tools.evaluate_choices knowledge --year 2026 --authorities "$kb"
python3 -m tools.evaluate_choices search '긴급체포 요건의 충족을 판단하는 기준 시점' \
  --year 2026 --authorities "$kb" --limit 3
python3 -m tools.evaluate_choices analyze '증언을 거부하는 자는 거부사유를 소명하지 않아도 된다.' \
  --year 2026 --authorities "$kb"
```

전체 자료에서 `paragraphs=1212`, `holdings=50`, `eligible_paragraphs=209`를 확인한다. 마지막 예시는 [제150조](https://www.law.go.kr/법령/형사소송법/제150조)의 주체와 행위에 대응하고 의무를 부정하여 `authority_binding`, `truth=false`가 나온다. 선택적으로 26단계의 `--llm-dir`을 같이 쓰면 양태 충돌 시 새 판단을 보류한다. 실제 Qwen 실행에서 이 예문의 '의무 없음'을 '금지'로 읽어 보류했다.

- [원문 목록](../evaluation/datasets/exam_authorities.json)에 있는 법령 ID·시행일과 판례 ID를 사용한다. 형사소송법 [2012년](https://www.law.go.kr/LSW/lsInfoP.do?lsiSeq=115729)·[2022년](https://www.law.go.kr/LSW/lsInfoP.do?lsiSeq=242053)·[2025년](https://www.law.go.kr/LSW/lsInfoP.do?lsiSeq=265773)·[2026년](https://www.law.go.kr/LSW/lsInfoP.do?lsiSeq=290189) 시행본을 포함한다. 판례는 대법원 형사사건 중 판시사항과 판결요지가 짝을 이루는 30건이다. 법령·판례 HTML과 문제지 원문은 Git에 저장하지 않는다.
- [수집기](../tools/prepare_exam_authorities.py)는 자료를 읽어 정규화한 후 등록된 SHA-256과 대조한다. 원문 변경, 파싱 오류, 통신 장애가 생기면 기존 파일을 보존한다. 검색할 때도 해시를 검사한다. 캐시가 변조됐으면 다른 경로에 다시 준비한다. 오프라인에서는 `--download` 대신 `--html-dir /path/to/pages`를 사용한다. 파일명은 목록의 ID에 `.html`을 붙인다. 법령은 `lsInfoR.do` 본문, 판례는 `precInfoP.do` 페이지다.
- [추출기](../law_rag/reasoning/exam_sources.py)는 호와 목을 소속 항의 본문에 유지한다. 개정 주석과 부칙은 명제에 넣지 않는다. 위헌·헌법불합치·시행일 주의 문구가 있는 조는 별도 검토한다. 판례는 번호가 맞는 쟁점과 요지의 쌍을 유지하며, 여러 논점이 한 요지에 들어 있을 수 있다.
- [검색기](../law_rag/reasoning/exam_authorities.py)는 한국어 문자 조각, 기존 개념 사전, 제목 가중치, 조항·사건번호를 사용해 BM25 방식으로 순위를 매긴다. 원문과 주체·요건·행위·양태·예외·수량 후보, 다른 판본의 ID, 기존 관련 명제를 제공한다. `search`의 `candidates`와 `authorities`는 각각 기존·확장 순위다. 두 점수의 척도는 다르며 확률이 아니다. `analyze`의 `proposition.authority`에서 대조 결과와 보류 사유를 본다.
- 해당 시험 연도 말까지 확보된 마지막 시행본을 검색한다. 해당 연도 내 개정 전후를 포함하여 네 판본에 차이가 있으면 새 판단을 보류한다. 연도 미입력, 주석 주의, 중복·반대 양태, 타 조문 참조나 단서, 목록, 지문이 있는 사례형도 새로 확정하지 않는다. 단일 조항의 전체 문구 또는 동일한 본문에 등록된 양태 변화가 확인되어야 한다. 일부 시점의 판본만 대조하므로 중간 개정이나 정확한 시험일의 시행법을 보증하지 않는다. 기존 경로의 판단은 별도다.
- 조문 1,212개 중 기존 170개와 같은 ID에서 본문·양태 중복 154개, 범위 검토 16개였다. 서로 다른 조항 간 같은 본문은 추가 16건이었고, 같은 본문에서 정반대 양태가 나온 집단은 0개였다. 여러 판본과 대조하고 보류 조건을 적용한 후 새로 전 문장 대조가 가능한 조문은 209개다. 이 수는 기출 정답 수나 독립적인 신규 법리 수가 아니다. 판례는 구체적 사실관계·적용 범위·후속 판례를 사람이 검토해야 하므로 검색 근거로만 사용한다.

### 인용 판례 자동 탐색

```bash
pending="$HOME/.cache/legal-choices/pending27"
python3 -m tools.discover_exam_precedents "$kb" "$pending"
python3 -m tools.discover_exam_precedents "$kb" "$pending" --download-limit 1 --docket 2018도13792
python3 -m tools.evaluate_choices search '2018도13792' --year 2026 \
  --authorities "$kb" --pending-dir "$pending"
```

등록 판결의 참조판례에서 이미 수록된 사건을 빼면 62개가 남는다. 첫 명령은 목록만 만든다. 두 번째 명령에서 사건번호를 생략하면 인용한 판결 수가 많은 순으로 아직 없는 사건을 탐색한다. 한 번에 최대 20개를 요청하며 새 후보에서 다시 링크를 따라가지 않는다. 사건번호, 재판일, 판시사항과 요지의 대응을 확인하고 원문을 별도 디렉터리에 저장한다. [예시 판결](https://www.law.go.kr/LSW/precInfoP.do?precSeq=225457)에서는 5개 쟁점을 추출했다. `pending_review`는 등록 자료의 해시 검증을 받지 않은 로컬 후보이며 판정에 사용하지 않는다. 실패 목록과 나머지 후보는 별도 출력한다.

### 별도 시험과 회귀 평가

```bash
(cd ../Legal_Choices && bash run.sh export-lr) > /tmp/lc-questions.jsonl
python3 -m tools.check_exam_authorities "$kb" /path/to/papers /tmp/lc-questions.jsonl
pdftotext -raw /path/to/papers/2026-military.pdf /tmp/military27.txt
python3 -m tools.evaluate_choices probe /tmp/military27.txt --year 2026 --raw-paper \
  --exclude-export /tmp/lc-questions.jsonl --authorities "$kb" --authority-trace
```

[검증 기준](../evaluation/datasets/exam_authority_baseline.json)의 source에서 내려받은 PDF를 `2023-intro.pdf`부터 `2026-intro.pdf`, `2026-military.pdf`로 준비한다. 마지막 파일은 군무원 **9급**이며 25단계의 7급 PDF와 다르므로 디렉터리를 구분한다. PDF 해시·입력·예측과 [검색 평가](../tools/check_exam_authorities.py)의 순위를 확인한다. `--authority-trace`에는 문제 원문을 복사하지 않고 선지 ID, 상위 근거의 출처·순위·차이·보류 사유를 담는다.

| 시험 | 중복 제외 | 남은 문항 | 검토 단위 | 응답 |
| --- | ---: | ---: | ---: | ---: |
| 국가직 9급 형사소송법개론 2023 | 17 | 3 | 12 | 0 |
| 2024 | 14 | 6 | 24 | 0 |
| 2025 | 14 | 6 | 24 | 0 |
| 2026 | 14 | 6 | 24 | 0 |
| 군무원 9급 형사소송법 2026 | 0 | 25 | 100 | 0 |

국가직 개론은 새 비교 자료다. 기존 320문항과 선지 단위 3글자 묶음 Jaccard 유사도 0.85 이상인 항목이 있으면 그 문항 전체를 제외했다. 군무원은 26단계에도 사용한 진단용이다. 그중 첫 선지의 주요 관련 조문이나 사건을 사전에 지정한 11개에서 기존 검색은 1위 5개, 상위 5위 6개였고, 확장 검색은 각각 10개였다. 관련 조항 수준의 수작업 소표본이며 일부 판례 선정에 사용한 자료다. 모든 요건에 대한 정답 근거를 확인한 수가 아니다. 다섯 시험에서 기존과 확장 경로의 예측 해시는 같았다. 정답표를 사용하지 않았고 정답률 개선은 확인되지 않았다.

## 26단계 로컬 LLM을 이용한 명제·사실 구조화와 포섭

`analyze`와 `probe`에서 `--llm-dir`을 지정하면 로컬 모델을 사용한다. 이 옵션 없이 실행하는 경로와 `freeze`·`score`, 공개 API, 문제은행 DB는 그대로 유지한다. 결과는 사람이 검토할 후보에 한정한다.

### 실행

기존 서비스와 분리된 가상환경에서 저장소 루트를 작업 폴더로 사용한다. CPU에서 확인한 조합은 Python 3.12, torch 2.8.0+cpu, transformers 4.57.6, tokenizers 0.22.2이다. 최초 준비 명령만 모델 파일 약 1.5GB를 내려받는다. 추론 시에는 별도 API 키나 네트워크가 필요 없다.

```bash
python3 -m venv .venv-exam26
source .venv-exam26/bin/activate
python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.8.0
python -m pip install 'python-dotenv>=1,<2' transformers==4.57.6 tokenizers==0.22.2 'safetensors>=0.4.3,<1'
llm="$HOME/.cache/legal-choices/qwen3-0.6b"
python -m tools.prepare_exam_model "$llm" --llm
export OMP_NUM_THREADS=4
python -m tools.evaluate_choices analyze 'A는 변호인을 선임할 수 있다.' \
  --passage 'A는 이 사건의 피의자이다.' --year 2026 --llm-dir "$llm"
python -m tools.check_exam_llm "$llm" --check
```

예시 실행에서는 `proposition.llm.topic=cpa.30.1`, `resolved_actor=피의자`, `reason=verified`, `truth=true`가 나왔다. 지문의 A만 B로 바꾸면 동일인 요건을 확인할 수 없어 보류한다. 모델 점수의 근소한 차이에 따라 다른 환경에서 선택이 달라질 수 있다. `--check`를 빼면 각 예문에서 어느 판단이 달라졌는지 볼 수 있다.

### 모델의 역할과 검증

1. [후보 생성](../law_rag/reasoning/exam_llm.py)은 원문에서 주체, 행위, 조건, 예외, 어미와 지문의 문장 경계를 찾는다. `proposition.llm.pointers`의 `source`는 선지 또는 지문이고 `span`은 0부터 시작하는 원문 문자 구간으로 끝 위치를 제외한다. `selected_by`는 문법과 모델의 선택을 구별한다. `events`는 문장별 인물·행위·부정 표현·시간의 위치 후보와 모델 선택 여부를 담는다. 이 표시는 사실 확정이나 날짜 계산 결과를 뜻하지 않는다.
2. [Qwen3-0.6B](https://huggingface.co/Qwen/Qwen3-0.6B/tree/c1899de289a04d12100db370d81485cdf75e47ca)는 허용·금지·의무·의무 없음, 지문의 관련 문장 및 검색 상위 최대 4개 규정 중 한 후보를 고른다. 문법상 분명한 단일 구간은 보존하고, 복수 구간이나 미등록 어미는 모델에 선택을 요청한다. [로컬 실행기](../law_rag/reasoning/exam_llm_model.py)는 해시로 확인한 파일만 불러오고 필드별 숫자 토큰 점수만 대조한다. 0은 미선택이다. 프롬프트에 정답표나 판정값을 제공하지 않는다. 별도 Python 연동용 `ProviderSelector`를 직접 지정하면 해당 제공자에게 원문이 전달된다. CLI에서는 이 어댑터를 호출하지 않는다.
3. [포섭](../law_rag/reasoning/exam_llm_binding.py)은 모델이 고른 항목을 원문에서 다시 읽어 인물, 조건, 행위, 어미를 대조한다. 명시된 소송상 지위, 공판조서 독해 불능, 선임 불능과 선정 청구, 법정대리인의 상소 취하에 대한 동의 등 지원하는 문형에서만 사실을 연결한다. 두 문장 결합은 동일인의 지위와 독해 불능 또는 선임 불능과 청구 조합에 한정한다. [형사소송법 제30조](https://www.law.go.kr/법령/형사소송법/제30조), [제33조](https://www.law.go.kr/법령/형사소송법/제33조), [제55조](https://www.law.go.kr/법령/형사소송법/제55조), [제351조](https://www.law.go.kr/법령/형사소송법/제351조)와 기존 조문 대응표를 사용한다. 기준 연도는 2013~2026년 중 조문별 지원 구간이다. 시행일별 법률 검토는 지원하지 않는다.
4. 전체 문장과 단일 조문이 대응하고 기존 함의·모순 판정이 가능할 때만 `llm_binding`이 추가된다. 근거와 대조 결과는 `requirements`와 `comparison`에 남긴다. 예외나 미해결 문장, 인물 불일치, 모델의 번호 오류, 토큰 한도 초과 등은 새 판단을 만들지 못한다. 기존 판단은 모델의 기권만으로 취소하지 않는다. 양태나 진위가 충돌하면 보류한다. 새 포섭 또는 충돌이 포함된 문항은 모든 선지의 판단이 있어야 선택할 수 있다. 사례형에서는 모든 선지에 지문 근거도 필요하다.
5. `analyze`는 등록되지 않은 문장도 구조화 후보를 반환한다. 일괄 `probe`는 지원 양태·주체·행위가 있는 기본 명제에 모델을 적용하고 나머지는 `filtered`로 집계한다. 입력은 선지 1,500자, 지문 3,000자, 필드당 후보 9개, 로컬 프롬프트당 1,024 토큰까지다. 무제한 자연어의 예외·인과·복수 사건을 자동으로 판정하지 않는다.

### 검증 결과

- [직접 작성한 18개 예문](../tools/check_exam_llm.py)에서 판단 대상 10개 중 기본 경로가 1개, 모델 연결 경로가 7개에 답했고 제안값은 모두 기대값과 일치했다. 양태 충돌 3개는 보류했고 보류 대상 8개에는 답하지 않았다. 이 중 일부는 개발 과정에 사용한 예문이다. 모델 단독의 효과나 일반화 정확도를 나타내지 않는다.
- [2026년 군무원 9급 형사소송법](https://gosi24.com/wp-content/uploads/2026/09/형사소송법_9급최종.pdf) 25문항 100개 선지에서 개발 자료와 중복으로 제외한 문항은 0개였다. 모델 적용 전후 모두 0문항에 응답했다. 57개 선지는 모델 호출 전 제외했다. 호출한 43개 중 규정 미연결 23개, 양태 충돌 9개, 원문 전체 대응 실패 7개, 조건 검토 2개, 주체 검토 1개, 필수 구간 누락 1개였다. 모델 사용 전후 예측 해시가 같다. 정답표는 사용하지 않았고 정확도는 산출할 수 없다.
- [회귀 기준](../evaluation/datasets/exam_llm_baseline.json)은 원본 PDF와 입력·예측 해시 및 집계치, 예문의 결과만 기록한다. 시험지 원문과 모델 가중치는 포함하지 않는다. 아래 명령은 같은 PDF와 정답 없는 Legal Choices 내보내기, `pdftotext`가 필요하다. 개발 자료 320문항의 기본 평가 및 메모 포함 평가와 기존 7급 여섯 시험은 25단계 절차로 별도 검증한다.

```bash
(cd ../Legal_Choices && bash run.sh export-lr) > /tmp/lc-questions.jsonl
python -m tools.check_exam_llm "$llm" --paper /path/to/military-grade9.pdf \
  --exclude-export /tmp/lc-questions.jsonl
```

## 25단계 사례의 사실관계와 복수 근거 대조

공통 지문을 선지와 분리해 입력한다. 결과는 시험 문장에 대한 검토용 판단이다. 사실이 빠졌거나 문장 해석이 여러 가지이면 `truth=null`로 남긴다.

```bash
python3 -m tools.evaluate_choices analyze '乙의 자백만으로 유죄를 인정할 수 있다.' \
  --passage '일반공판에서 피고인 乙은 임의로 자백하였다. 자백이 유일한 증거이다.' --year 2026
python3 -m tools.evaluate_choices analyze '검사는 감정에 참여할 수 있고, 변호인은 증인신문에 참여할 수 없다.' --year 2026
python3 -m tools.evaluate_choices analyze '공소시효 기간은 7년이다.' \
  --passage '법정형은 6년 이하의 징역이다. 일반 공소시효를 적용한다.' --year 2026
```

첫 예문은 일반공판의 보강 요건에 따라 거짓을 제안한다. 절차만 즉결심판으로 바꾸면 단독 유죄 인정은 보류한다. 둘째 예문은 두 조문의 결과를 각각 계산해 결합한다. 셋째는 지문에서 주어진 법정형의 장기로 일반 시효기간을 계산한다.

### 무엇을 검증하는가

- [사실과 요건](../law_rag/reasoning/exam_subsumption.py)은 `proposition.case.facts`에 인물·절차·행위·기간 등의 값과 지문 원문에서의 위치를 남긴다. `span`은 0부터 시작하는 문자 인덱스이며 끝은 제외한다. 원문 전체를 예측 스냅샷에 넣지 않는다.
- `steps`는 입력 사실 또는 앞선 판단의 ID, 참조 근거, 판단값을 기록한다. 선지와 대조할 때는 `claim`과 `matched`, 일치·불일치·미확인을 뜻하는 `status`를 함께 기록한다. `assumption`은 해당 선지에 한정한 가정이다. `holds`가 있으면 중간 결과가 있어도 최종 판단은 보류한다. 지문에서 부정·상충·정보 누락을 잡는 범위는 문형에 한정된다.
- [증거 판단](../law_rag/reasoning/exam_case_rules.py)은 검사의 분석 의뢰와 진술분석관 면담 영상, 소지자의 임의제출과 사후영장, 진술서 작성자와 출석 불능, 절차별 자백배제·보강을 구분한다. 특정 항에 의한 인정 여부만 검토하며 영상의 모든 증거 사용 가능성을 결정하지 않는다. 앞 선지 참조는 같은 문항의 선행 문장에서 쟁점과 작성자만 가져온다.
- [공소시효](../law_rag/reasoning/exam_case_time.py)는 기존 [기간 계산](../law_rag/reasoning/judgment.py)을 재사용한다. 유기징역의 장기, 최종행위일, 공범, 국외도피의 주체와 목적을 따로 확인한다. 복역 사실만으로 회피 목적 소멸을 단정하지 않는다. 특수절도 또는 일반 규정 적용이 명시된 지원 문형에 한해 시험에서 제시한 온전한 연 단위 기간을 달력 연수로 더한다. 미기재 정지 사유가 없다는 전제를 표시한다. 복수 범죄·복수 출입국·특별법·부칙·일자별 중복 정지까지 계산할 수 없다.
- 독립된 2~4개 절이 모두 확인된 경우에 한해 `all` 또는 `any`로 결합한다. 일반 명제는 각 절에 명시적 주체와 독립된 구조 대응을 요구한다. 조건이 어디까지 적용되는지 불분명한 경우, 혼합 연결과 일부 미해결 절은 새 결합 경로에서 제외한다. 사례형은 모든 선지가 지문에 근거한 결론을 갖고 목표 극성에 해당하는 선택지가 하나일 때만 답한다. 메모나 NLI 점수가 빈 요건을 대신할 수 없다.
- 사례 규칙 버전은 `kr.criminal.case.25`, 예측 형식은 `law_rag.exam_predictions.v7`이다. 구버전 예측은 다시 생성한다. 기본 지식 기준은 기존 620개다. 시험 연도는 2013~2026년, 면담 영상은 2025년부터, 임의제출 사후영장은 2017년부터, 특신상태 증명 정도는 2015년부터 보수적으로 적용한다. 이는 평가용 범위다. 법령의 정확한 시행일이나 모든 개정 경과를 판정하지 않는다.

관련 근거는 국가법령정보센터의 [형사소송법](https://www.law.go.kr/LSW/lsInfoP.do?lsiSeq=290189) 제66조, 제216~218조, 제249~253조, 제308조의2, 제309~314조, [형법 제331조](https://www.law.go.kr/법령/형법/제331조), [즉결심판법 제10조](https://www.law.go.kr/LSW/lsInfoP.do?lsiSeq=290641) 및 대법원 [2023도15133](https://www.law.go.kr/LSW/precInfoP.do?precSeq=239999), [2015도13726](https://www.law.go.kr/LSW/precInfoP.do?evtNo=2015도13726), [2012도725](https://www.law.go.kr/LSW/precInfoP.do?evtNo=2012도725), [2008도4101](https://www.law.go.kr/LSW/precInfoP.do?evtNo=2008도4101)이다.

### 재현과 결과

| 자료 | 검토 단위 중 판단 | 응답 / 문항 | 응답 중 정답표 일치 |
| --- | ---: | ---: | ---: |
| 9급 개발용 자동 | 535 / 1,285 | 134 / 320 | 134 / 134 |
| 9급 개발용 메모 포함 | 577 / 1,285 | 161 / 320 | 161 / 161 |
| 2026 국가직 7급 진단용 | 9 / 88 | 2 / 22 | 2 / 2 |
| 2026 군무원 7급 추가 평가 | 1 / 84 | 0 / 20 | 산출 불가 |

- 2019년 9급 7번은 네 선지의 결과가 거짓·거짓·참·거짓이어서 ③을 선택했다. 이전 단계보다 자동 판단 2개, 응답 1문항이 늘었다. 정답표로 간접 비교한 선지 434개 중 433개가 일치했다. 2015년 3번 ④는 기존 검토 대상으로 남긴다. 2018년 1번은 일부 요건만 처리해 응답을 보류했다.
- 2026년 국가직 7급은 25문항 중 개발 자료와 중복된 3문항을 제외했다. 24번 ④, 25번 ③을 예측한 뒤 나책형 최종 정답표와 대조했다. 두 지문을 구현에 사용했으므로 이 시험을 진단용으로 재분류했다. 다른 20문항은 보류했다.
- 군무원 시험은 판정 규칙을 고정한 뒤 처음 적용했다. 25문항 중 중복 5문항 제외, 후보만 제시한 단위는 기본 검색 76개, 혼합 검색 81개다. 최초 실행에서는 발문 20개를 지원하지 않았다. 이후 ‘가장 적절한/적절하지 않은’ 문형을 인식하도록 수정해 17문항은 미완성 비교, 3문항은 발문 미지원으로 분류했다. 선지별 예측과 응답의 해시는 수정 전후가 같다. 이 시험에서 사례 추론으로 추가한 응답은 없었다.
- 2022·2023·2025년 국가직 7급에서 기존 중복 제외 65문항의 응답은 0개다. 2024년 진단 자료를 포함한 기존 4개 시험의 예측은 유지됐다. 새 사례 풀이의 독립적인 일반화 성능은 아직 입증되지 않았다.

[검증 기준](../evaluation/datasets/exam_holdout_baseline.json)의 source를 연도별 PDF 5개와 `2026-military.pdf`로 준비한다. 선택 항목인 key_source는 `2026-key.pdf`로 둔다. 파일의 SHA-256과 입력·예측 해시를 확인하며, 국가직 정답표는 해당 예측 검증을 마친 뒤에만 읽는다. 이 과정에서 PDF와 답안을 저장소에 복제하지 않는다.

```bash
python3 -m pytest -q tests/test_exam_subsumption.py
bash tools/test_choices_evaluation.sh ../Legal_Choices
(cd ../Legal_Choices && bash run.sh export-lr) > /tmp/lc-questions.jsonl
python3 -m tools.check_exam_holdout /path/to/papers /tmp/lc-questions.jsonl --national-key /path/to/papers/2026-key.pdf
```

## 24단계 근거와 선지의 함의·모순 판단

[문장 대조](../law_rag/reasoning/exam_entailment.py)는 첫 문장을 전제로 두고 두 번째 문장이 따라오는지 판정한다. `entailment`는 함의, `contradiction`은 양립 불가, `neutral`은 근거 부족 또는 지원하지 않는 표현이다. `nli`는 주어진 전제가 현행법인지 검증하지 않는다. 모든 출력은 검토 대상이다.

```bash
python3 -m tools.evaluate_choices nli '동의는 공개의 필요조건이다.' '동의가 없으면 공개가 없다.'
python3 -m tools.evaluate_choices nli '동의는 공개의 필요조건이다.' '동의가 있으면 공개가 있다.'
python3 -m tools.evaluate_choices nli '법원은 자료를 요구할 수 있다.' '법원은 자료를 요구해서는 안 된다.'
python3 -m tools.evaluate_choices analyze '검사는 감정에 참여하는 것이 금지된다.' --year 2026
python3 -m tools.evaluate_choices nli-audit
```

앞의 세 예문은 순서대로 함의, 보류, 모순이다. 마지막 선지 분석은 기존 조문 구조 `cpa.176.1`에서 열거한 주체와 행위를 대조해 `method=entailment`, `comparisons[0].relation=contradiction`, `truth=false`를 제시한다.

- 동일한 주체·조건·행위를 전제로 의무는 허용을, 금지는 의무 없음을 함의한다고 가정한다. 허용만으로 의무 유무를 결정하지 않는다. 주체 교체, 기한 변경, 예외 삭제, 절대화 등으로 적용 범위를 확인할 수 없으면 보류한다. 등록된 열거 규정은 허용한 방향으로만 주체를 좁힌다.
- 필요·충분·필요충분조건과 그 명시적 부정, ‘A가 있어야 B가 있다’, ‘A가 없으면 B가 없다’ 같은 단순 조건문을 방향이 있는 관계로 바꾼다. 대우를 허용하되 역은 별도 근거가 필요하다. 두 사건명은 단일 명사 형태를 가정한다. 임의의 자연어 조건이나 복합 사례의 사실인정까지 지원하지 않는다.
- `analyze`와 기출 판정에서는 기존 비교로 해결되지 않은 일반 단일 명제에만 새 경로를 적용한다. 170개 조문 구조 중 하나가 전체 문장을 설명하고 연도가 적용 범위 안에 들어야 한다. 620개 기준, 지식 버전과 예측 형식은 유지했다. 정답표를 열기 전 고정하는 채점에는 모델이 개입하지 않는다.
- `--nli-dir`을 지정하면 `nli`는 규칙과 모델의 개별 결과 및 최종 판단 근거를 함께 보여 준다. `analyze`와 `probe`는 단일 조문에 연결한 판단을 교차 확인한다. 규칙이 충분하지 않거나 모델이 동의하지 않으면 보류한다. 미해결 선지에서 검색 상위 3개 중 연도에 맞는 첫 조문과 대조한 값은 검토 참고용이다. 검색 점수나 모델 점수만으로 채점하지 않는다.

### 한국어 모델 비교 재현

기본 실행은 모델이 필요 없다. 선택 실행은 별도 가상환경에서 [Huffon KLUE RoBERTa NLI](https://huggingface.co/Huffon/klue-roberta-base-nli/tree/3778d23ecb30a63babb17f5efb37b1493b08d975)를 CPU로 실행한다. [로더](../law_rag/reasoning/exam_nli_model.py)는 파일 3개의 SHA-256과 라벨 순서를 확인한다. 준비 단계에서만 내려받고 추론은 로컬에서 한다. 두 문장이 합계 4,096자 또는 특수 토큰 포함 510토큰을 넘으면 잘라 쓰지 않고 보류한다. 모델 가중치는 저장소에 포함하지 않는다. 모델 카드에서 사용 허가 범위를 확인하지 못해 상용 이용은 별도 확인이 필요하다.

```bash
python3 -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.8.0
python3 -m pip install 'transformers==4.57.6' 'tokenizers==0.22.1' 'numpy>=1.26,<3'
nli="$HOME/.cache/legal-choices/klue-nli"
python3 -m tools.prepare_exam_model "$nli" --nli
export OMP_NUM_THREADS=3
python3 -m tools.evaluate_choices nli-audit --nli-dir "$nli"
python3 -m tools.evaluate_choices analyze '검사는 감정에 참여하는 것이 금지된다.' --year 2026 --nli-dir "$nli"
# 위 25단계의 문제지 PDF 6개와 정답 없는 개발 자료가 있을 때
python3 -m tools.check_exam_holdout /path/to/papers /tmp/lc-questions.jsonl --nli-dir "$nli"
```

[직접 작성한 대조 문장](../law_rag/reasoning/exam_nli_audit.py) 57쌍은 함의 21, 모순 15, 보류 21쌍이다. 규칙 설계에 사용한 회귀 사례이므로 미학습 기출의 정확도로 해석할 수 없다. ‘함의·모순 일치’는 두 판정 중 하나를 출력한 건에서 기대 라벨과 일치한 수다.

| 방식 | 세 분류 일치 / 전체 | 함의·모순 일치 / 출력 |
| --- | ---: | ---: |
| 규칙 | 57/57 | 36/36 |
| KLUE 모델 | 37/57 | 31/50 |
| 법률 문장으로 학습한 분류기 | 44/57 | 25/28 |
| 규칙과 KLUE 모델의 일치만 채택 | 52/57 | 31/31 |
| 규칙과 법률 분류기의 일치만 채택 | 46/57 | 25/25 |

법률 분류기는 KLUE 가중치를 고정하고 출력 점수, 3글자 중복률, 숫자 변경, 주체·행위와 양태 대응을 이용해 별도의 릿지 분류기를 학습한다. 조문을 변형한 118쌍을 메모리에서 생성하고 평가 쌍과의 중복을 검사한다. 기출 정답을 사용하지 않는다. 함의·모순으로 맞힌 수가 31개에서 25개로 감소해 이 분류기는 비교 실험에만 둔다. [혼동행렬 및 재현 기준](../evaluation/datasets/exam_nli_baseline.json)을 함께 기록했다.

### 24단계 기출 검증

- Legal Choices v0.5.2의 9급 형사소송법 320문항에서 자동 판단은 1,285개 단위 중 533개, 응답 133문항, 정답표 일치 133문항이다. 검토 메모 포함 시 575개, 160문항, 160문항이다. 두 방식 모두 23단계의 예측 해시와 일치한다.
- 판정 코드를 고정한 후 2026년 국가직 7급 2차 형사소송법 나책형 25문항에서 9급 중복 3문항을 제외했다. 남은 22문항 88개 단위 중 기존 구조 대조로 1개를 판단했고 문항 응답은 0개다. 검토 후보만 제시한 단위는 기본 검색 51개, 혼합 검색 70개다. 두 사례형 문항의 8개 선지는 공통 지문 추론이 필요해 분모에 남기고 `case_context`로 보류한다. 새 입력기를 적용한 23단계와 기본 예측이 같다.
- 기본 검색과 KLUE를 함께 사용하면 1개 판단에 동의했고 검색 후보 18개는 모두 중립으로 분류했다. 나머지 69개는 대조하지 않았다. 정답표를 읽지 않은 범위 측정이므로 정답률은 계산하지 않는다. 모델 사전학습 자료와의 중복 여부는 알 수 없다.

## 23단계 명제 구조화와 별도 시험 평가

9급 기출 320문항과 별도로 7급 문제지에서 검토 후보 수, 자동 판정 수, 응답 수를 구분한다. 새 모듈은 열거된 사람 중 한 사람의 권한, 기한과 재판 형식, 제한된 어순 변경을 다룬다. 이번에 처음 평가한 7급 문항의 응답 수는 늘지 않았다.

### 명제와 근거 확인

```bash
python3 -m tools.evaluate_choices analyze '증인신문에 변호인은 참여할 수 없다.' --year 2025
python3 -m tools.evaluate_choices analyze '기피사유는 신청한 날부터 5일 이내에 서면으로 소명해야 한다.' --year 2025
python3 -m tools.evaluate_choices analyze '피의자는 감정에 참여할 수 있다.' --year 2025
python3 -m tools.evaluate_choices knowledge --reference 163
```

- [문장 분해](../law_rag/reasoning/exam_structure.py)의 `structure`는 문법상 주체, 객체·수신자, 조건 표지, 서술어의 종류와 긍정 여부를 추정한다. `analyze`에서만 조건·행위·어미의 입력 구간도 보여 준다. 긴 인용이나 생략된 주어, 복수 주어에서는 분해가 틀릴 수 있다. `modality=허용`과 `affirmed=false`는 허용 여부를 부정한 진술을 뜻한다.
- 판단에는 별도로 검증한 전체 문장 대응이 필요하다. 기존 규칙에서 처리하지 않은 일반 명제를 대상으로 주체, 조건, 목적어와 서술어의 순서, 조사, 허용·금지·의무를 비교한다. `comparisons[].binding`에는 근거에 연결된 역할, `paragraph`에는 해당 조문의 항을 기록한다. 열거 규정은 명시적으로 허용한 목록에 대해서만 개별 주체로 좁힌다. 첫 예문은 제163조 제1항과 대조하며 마지막 예문은 자동 판단을 보류한다.
- 두 절이 각각 명시적 조건과 근거를 갖는 일부 접속문만 결합한다. 조건을 빼거나 반대로 적용하지 않는다. 정해진 기한 대조는 일 단위 숫자만 바꿀 수 있다. 기산점이나 단위까지 다르면 이 비교를 적용하지 않는다.
- [조문별 구조](../law_rag/reasoning/exam_articles.py) 170개와 지위에 따른 판단 2개를 추가해 기준은 448개에서 620개가 됐다. `cpa.163.1`은 형사소송법 제163조 제1항, 끝의 0은 항 번호 없는 조문이다. 기존 기준과 동일한 조문을 다른 관점에서 다룰 수 있다. 지식 버전은 `kr.criminal.exam.23`, 예측 형식은 `law_rag.exam_predictions.v6`다. 형식이 바뀌어 기존 스냅샷은 다시 생성한다.
- 국가법령정보센터 형사소송법 [2012.8.5.](https://www.law.go.kr/LSW/lsInfoP.do?lsiSeq=115729), [2022.9.10.](https://www.law.go.kr/LSW/lsInfoP.do?lsiSeq=242053), [2025.1.17.](https://www.law.go.kr/LSW/lsInfoP.do?lsiSeq=265773), [2026.10.2.](https://www.law.go.kr/LSW/lsInfoP.do?lsiSeq=290189) 시행본을 대조해 선별했다. `since`는 평가에 허용한 첫 시험 연도다. 여러 판본에서 확인한 범위에 따라 2013년 또는 2023년부터 적용하며 2017년 12월 전문개정된 제457조의2는 2018년부터 사용한다. 중간 시점의 모든 개정·부칙과 판례상 예외를 검증한 것은 아니다. 연도 미입력 시 새 조문 기준은 판단을 보류한다.

### 9급 개발 자료와 통제 문장

| 구분 | 판단 단위 | 응답 | 정답표 일치 | 보류 문항 |
| --- | ---: | ---: | ---: | ---: |
| 22단계 자동 | 531 | 133 | 133 | 187 |
| 23단계 자동 | 533 | 133 | 133 | 187 |
| 23단계 검토 메모 포함 | 575 | 160 | 160 | 160 |

자동 판정 325개 참, 208개 거짓. 기존 자동 판단 531개와 응답 133개가 유지됐다. 752개 보류 단위 중 543개에 후보가 있다. 정답표로 간접 비교할 수 있는 단위는 430개이고 그중 429개가 일치했다. 2015년 3번 ④ 불일치와 원본 검토 상태는 그대로 유지한다.

[회귀 검사](../tests/test_exam_structure.py)에서 증인신문·감정 참여에 관해 주체 3종, 어순 2종, 어미 4종을 조합한 48개는 22단계 전부 보류, 23단계 전부 예상과 일치했다. 직접 작성한 문장이다. 170개 조문 기준을 다시 문장으로 생성한 검사는 자료 일관성만 검사한다.

### 실제 7급 문제지에 대한 응답 범위

기존 9급 개발 자료의 각 선지와 공백·일부 구두점을 정리한 뒤 3글자 집합의 자카드 유사도가 0.85 이상인 진술이 하나라도 있으면 문항 전체를 제외했다. 중복 제거는 지정한 내보내기 파일과의 문자 비교에 한정된다. 의미상 유사성이나 임베딩 모델의 사전학습 자료와 겹치는지는 알 수 없다. 2024년은 22단계부터 사용한 진단용 시험으로 분리했다. 나머지 3개년은 이번 단계 판단 규칙을 고정한 후 처음 측정했다.

| 시험 | 제외 문항 | 평가 문항 | 단위 | 기본 후보만 | 혼합 후보만 | 자동 진위 | 응답 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 2022 | 3 | 22 | 88 | 67 | 86 | 0 | 0 |
| 2023 | 2 | 23 | 92 | 68 | 91 | 0 | 0 |
| 2025 | 5 | 20 | 80 | 60 | 73 | 2 | 0 |
| 합계 | 10 | 65 | 260 | 195 | 250 | 2 | 0 |
| 2024 진단용 | 1 | 24 | 96 | 70 | 89 | 2 | 0 |

동일한 260개 단위에 22단계는 검토 후보만 184개, 자동 진위 2개를 제시했다. 23단계의 2개도 기존 비교 규칙에서 나왔다. 새 구조 대조가 제안한 2024년 진단용 2개는 독립 성능에서 제외한다. 정답을 입력하지 않았고 응답 문항이 없으므로 정답률을 산출하지 않는다. 검색 점수 0.15 이상인 후보의 수는 후보 정확도와 다르다. 두 검색기의 점수 분포도 다르다.

[평가 자료 목록](../evaluation/datasets/exam_holdout_baseline.json)에 공개 문제지 URL, PDF와 입력·예측의 해시 및 집계만 보관한다. 현재는 국가직 2022~2026년 문제지를 각각 연도.pdf로, 군무원 문제지를 2026-military.pdf로 준비하고 Poppler의 pdftotext를 사용한다. 레이아웃이나 번호가 예상과 다르면 검토한다. 아래 명령은 기출 DB에 쓰지 않는다.

```bash
(cd ../Legal_Choices && bash run.sh export-lr) > /tmp/lc-questions.jsonl
python3 -m tools.check_exam_holdout /path/to/papers /tmp/lc-questions.jsonl
pdftotext -raw /path/to/papers/2025.pdf /tmp/grade7.txt
python3 -m tools.evaluate_choices probe /tmp/grade7.txt --year 2025 --raw-paper --exclude-export /tmp/lc-questions.jsonl
```

### 선택적 한국어 문장 임베딩

기본 검색에는 별도 모델이 필요 없다. 영어와 한국어 등을 지원하는 [다국어 MiniLM의 양자화 ONNX 변환본](https://huggingface.co/Xenova/paraphrase-multilingual-MiniLM-L12-v2/tree/2c4055b12046f11709e9df2c122e59ffbdc2f900)을 CPU에서 실행했다. 아래 준비 명령만 가중치와 토크나이저를 내려받는다. 두 파일의 해시를 검사한다. 모델 파일을 커밋하지 않는다.

```bash
python3 -m pip install 'onnxruntime==1.23.2' 'tokenizers==0.22.1' 'numpy>=1.26,<3'
model="$HOME/.cache/legal-choices/minilm"
python3 -m tools.prepare_exam_model "$model"
python3 -m tools.evaluate_choices search-audit
python3 -m tools.evaluate_choices search-audit --model-dir "$model"
python3 -m tools.evaluate_choices search '공판조서 열람 청구' --model-dir "$model" --limit 3
python3 -m tools.check_exam_holdout /path/to/papers /tmp/lc-questions.jsonl --model-dir "$model"
```

검색과 보류 후보에는 선택적으로 희소 60%, 밀집 40% 혼합 점수를 사용한다. 자동 판단 및 고정 채점에는 외부 모델이 개입하지 않는다. 같은 180개 예문을 색인에서 뺀 검색 검사 결과는 다음과 같다.

| 색인과 모델 | 1위 | 상위 3 | 상위 5 | 상위 12 |
| --- | ---: | ---: | ---: | ---: |
| 448개 기본 | 133 | 158 | 170 | 179 |
| 448개 혼합 | 125 | 157 | 168 | 175 |
| 620개 기본 | 114 | 150 | 165 | 177 |
| 620개 혼합 | 105 | 139 | 151 | 158 |

항목이 늘면서 비슷한 조문과 기존 기준이 경쟁한다. 이 검사는 지정된 기준 ID를 찾았는지 측정한다. 같은 취지의 다른 조문을 찾더라도 정답 ID로 계산하지 않는다. 실측 결과에 따라 기본 검색을 유지했다.

## 22단계 법률 명제 검색과 유사 명제 추론

[검색기](../law_rag/reasoning/exam_search.py)는 448개 판단 기준을 색인한다. 21단계의 268개에 [법률 관계 167개](../law_rag/reasoning/exam_cases.py)와 기간·재판 형식 등에 쓰는 13개 기준을 더했다. 지식 버전은 `kr.criminal.exam.22`, 예측 형식은 `law_rag.exam_predictions.v5`다. 예전 스냅샷은 다시 생성한다.

```bash
python3 -m tools.evaluate_choices search '공판조서 열람 거부와 증거능력' --limit 3 --year 2025
python3 -m tools.evaluate_choices analyze --year 2025 '직권에 의해, 재판장은 재판 날짜를 변경할 수 없는 것은 아니다.'
python3 -m tools.evaluate_choices analyze --year 2025 '기소 후 확정판결 없이 25년이 경과한 경우 무죄판결을 해야 한다.'
python3 -m tools.evaluate_choices search-audit
```

- 기본 검색은 용어군과 한글 2·3글자 단위의 TF-IDF 벡터를 사용한다. 주체·조건·효과를 담은 설명과 예문을 포함한 설명 양쪽에서 코사인 유사도를 비교한다. `search`는 후보와 근거만 돌려준다. `review_differences`는 주체, 숫자, 조건, 부정 표현 중 한쪽에만 있는 표지를 보여준다. 표지의 차이는 검토 단서이며 점수는 정답 확률을 뜻하지 않는다.
- 로컬 Sentence Transformer 모델과 프로젝트의 `ml` 의존성이 이미 있으면 `search --model-dir /path/to/local-model`로 희소 벡터 60%, 밀집 벡터 40%의 검색을 사용할 수 있다. 모델을 다운로드하지 않는다. 기본 자동 평가와 스냅샷은 재현 가능하도록 같은 로컬 희소 검색기를 쓴다. 밀집 검색 연결은 모의 인코더로 검사했다. 사전학습 가중치로 얻은 성능 수치는 없다.
- `analyze`는 기존 규칙이 처리하지 못한 일반 명제에 대해 유사 후보와 [조건 및 결론](../law_rag/reasoning/exam_alignment.py)을 대조한다. 예문 기반 판단은 상위 12개 안에서 문장 전체의 대응이 확인돼야 한다. 모호한 경우, 조건이 남는 경우, 적용 연도를 벗어난 경우에는 보류한다. 연도는 시험 연도 단위이며 실제 시행일과 부칙을 모두 반영하지 못한다.
- `comparisons`의 `alignment`는 예문 정규화(`normalized`), 주체·조건의 순서와 행위 대조(`role`), 기간·사유 대조(`slot`), 앞 단계로부터의 도출(`derived`)을 구분한다. 예를 들어 미확정 기간에 대한 형사소송법 제249조 판단에서 시효 완성이라는 조건이 도출되면 제326조의 재판 형식을 비교한다. `depends_on`으로 선행 기준을 확인할 수 있다.
- 예문은 아래 표시된 인사혁신처 자료를 가공했다. 문항 ID, 정답 번호, 정답 DB를 검색 인덱스에 넣지 않는다. 같은 기출의 표현을 개발에 사용했기 때문에 평가 수치는 독립 검증과 구별해야 한다.

### 22단계 개발 자료 평가

| 2011~2026년 9급 형사소송법 | 판단 단위 | 응답 | 정답 | 보류 | 전체 문항 중 정답 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 자동 규칙 | 531/1,285 | 133 | 133 | 187 | 41.56% |
| 기존 검토 메모 포함 | 573/1,285 | 160 | 160 | 160 | 50.00% |

자동 판단 531개는 참 324개, 거짓 207개다. 새로 판단한 192개 중 180개는 등록한 기출 표현 대조, 12개는 기간·요건·후속 효과 대조에서 나왔다. 기존 판단 339개와 65문항 응답은 유지했다. 2025~2026년 응답은 8/40에서 13/40으로 늘었다. 754개 미판정 중 513개에는 추가 검토 후보가 있다. 일반 단일 선택 문제에서는 다른 선지에 검토가 남아 있어도 발문이 요구하는 값이 유일하게 일치하면 답을 제안할 수 있다.

첫 자동 채점은 528개 판단과 130문항 응답 중 129문항 정답이었다. 오답과 선지별 불일치를 점검한 뒤 관할 경합 시 재판 형식, 제척·기피 부정 표현, 동일한 범죄사실의 죄수 평가를 수정하고 기간 판단을 추가했다. 최초 오답 문항은 최종 보류됐다. 최종 수치는 같은 자료에서 다시 측정했다.

정답표로 진위를 간접 추정한 429개에서 428개가 일치했고 102개는 대조에서 제외됐다. **2015년 사책형 3번 ④는 재검토 대상**이다. 원본 정답표는 ④다. [대법원 2011도15869](https://www.law.go.kr/LSW/precInfoP.do?precSeq=166976)는 열람·등사청구권 침해 시 유죄의 증거로 사용할 수 있는지와 잘못이 판결에 영향을 미쳤는지를 구별한다. 이 기준에 따라 해당 주장을 거짓으로 제안하고 문항을 보류한다. 원본 DB는 그대로 유지했다.

### 검색과 일반화 검증

| 검사 | 결과 | 해석 |
| --- | ---: | --- |
| 예문을 색인에서 제거한 뒤 180개 표현으로 검색 | 1위 133, 상위 3개 158, 상위 5개 170, 상위 12개 179 | 직접 작성한 설명에서 해당 항목을 다시 찾는 검사 |
| 15개 법리에 어순 2종, 긍정·부정 표현 4종 적용 | 120/120 | 기출과 정규화 일치 0개인 회귀 검사 |
| 주체·기한·예외 등 조건을 바꾼 보류 사례 | 12/12 | 직접 구성한 반례 |
| [2024년 국가직 7급 2차 형사소송법](https://gosi24.com/wp-content/uploads/2026/09/2024-국가공무원7급-2차-형사소송법-문제지.pdf) | 25문항 중 응답 0, 100개 단위 중 자동 판단 0 | 68개에 후보만 제시. 응답 기준 정확도는 정의되지 않음 |

7급은 개발용 9급 자료와 다른 시험으로, 정답을 읽지 않고 PDF 텍스트에서 문항·선지 경계를 분리해 측정했다. 100개 중 1개 단위는 9급 표현과 정규화 후 동일했다. 다른 9급 책형 180문항은 대표 책형과 중복되므로 독립 평가에서 제외했다. 현 단계의 주된 한계는 새로운 문장에 포함된 법률 요건과 결론을 모두 식별하는 능력이다.

다른 시험의 응답 범위는 `python3 -m tools.evaluate_choices probe exam.json --year 2024`로 확인한다. UTF-8 JSON에 각 문항을 아래와 같이 넣는다. 4개 또는 5개의 선지를 허용한다. 조합형은 발문 물음표 뒤에 ㄱ. ㄴ. 순서로 지문을 붙인다. 이 명령은 정답과 학습 이력을 받지 않으며 집계만 출력한다.

```json
[["다음 설명 중 옳은 것은?", "첫 번째 설명", "두 번째 설명", "세 번째 설명", "네 번째 설명"]]
```

## 21단계 명제 확충과 의미 대조

[판단 기준](../law_rag/reasoning/exam_knowledge.py)은 65개에서 268개로 늘었다. [추가한 203개](../law_rag/reasoning/exam_facts.py)는 근거 식별자 151개를 사용한다. 한 법리를 여러 발문에서 물을 수 있어 이 숫자는 독립된 판례나 법조문 수와 다르다. 지식 버전은 `kr.criminal.exam.21`, 예측 형식은 `law_rag.exam_predictions.v4`이다. 이전 예측 파일은 아래 절차로 다시 만든다.

### 적용 예시

```bash
python3 -m tools.evaluate_choices knowledge --reference procedure-rule-120
python3 -m tools.evaluate_choices analyze --year 2026 '직권으로 재판장은 공판기일을 변경할 수 없는 것은 아니다.'
python3 -m tools.evaluate_choices analyze --year 2026 --stem '헌법에서 명시적으로 규정하고 있는 것만을 모두 고르면?' '적법한 절차에 따르지 아니하고 수집한 증거는 증거로 할 수 없다.'
```

두 번째 명령은 주체와 조건의 순서를 바꾸고 이중부정을 써도 공판기일 변경 권한을 긍정한다. 세 번째 명령은 헌법에 명문이 있는지 판단한다. 같은 선지를 발문 없이 일반 법률 명제로 검사하면 결론이 달라진다. `--stem`은 지원하는 특수 발문만 받는다.

- [의미 대조](../law_rag/reasoning/exam_semantic.py)는 발문으로 판정 대상을 먼저 정한다. 명문 규정, 대리·검사 권한, 증명 방법, 서류의 증거능력, 공판준비, 간이공판, 재심, 공소기각을 구분한다. 발문이 무엇을 묻는지에 따라 `truth`는 해당 속성 충족 여부를 나타낸다. 선지 선택에 필요한 긍정·부정은 마지막에 적용한다.
- 새 기준을 추가하려면 해당 발문 영역에 식별자, 근거, 긍정 명제의 진위, 주체, 조건, 효과, 문법을 적는다. 근거 뒤의 연도 범위는 적용할 시험 연도다. `@허용`과 `@의무`처럼 어미를 별도로 지정하면 부정과 이중부정을 대조한다. 어미 표지가 없는 경우 표현 전체가 하나의 주장이다. 12가지 주체·조건·행위 조합은 두 어순을 허용한다. 조건의 일부만 일치하거나 서로 다른 해석이 나오면 자동 확정하지 않는다.
- 한 선지에 여러 독립 문장이 있으면 모두 해석할 수 있을 때만 논리곱으로 결합한다. 새 단일 선택·조합·개수·○× 유형은 모든 명제와 유일한 보기의 대응을 요구한다. 일부 미판정 상태에서도 후보를 고를 수 있는 기존 일반 선택형과 달리 소거를 허용하지 않는다.
- 이 방식은 기출 표현에서 작성한 문법과 명시적 법률 관계를 사용한다. 자유로운 바꿔쓰기, 사실관계 포섭, 기준일별 법령 연혁 추적은 제한적이다. 일부 관계만 적용 연도 범위를 좁혔다. 근거의 제목과 연결은 검토용이고 개별 해석과 연혁은 별도 확인이 필요하다.

### 21단계 평가 결과

Legal Choices v0.5.2의 2011~2026년 형사소송법 대표 책형 320문항 중 원본 보류 2문항을 제외한 318문항을 분석했다. 두 조건의 예측을 각각 고정한 뒤 정답 DB를 읽어 채점했다.

| 조건 | 응답 | 정답 | 보류 | 전체 중 정답 비율 |
| --- | ---: | ---: | ---: | ---: |
| 자동 규칙 | 65 | 65 | 255 | 20.31% |
| 기존 AI 검토 메모 포함 | 97 | 97 | 223 | 30.31% |

자동 규칙은 1,285개 중 339개에 잠정 판단을 냈다. 참 220개, 거짓 119개이며 지식 대조 244개, 기존 비교 65개, 기존 패턴 30개다. 미판정은 규칙 없음 916개, 복합문 28개, 적용 시점 2개다. 단일 정답에서 진위를 간접 추정할 수 있는 251개가 일치했고 나머지 88개는 이 대조에서 제외했다. 이전 138개 판단과 25문항 응답이 유지됐다. 최근 2개년 자동 응답은 8/40으로 늘지 않았다.

첫 자동 채점은 340개 판단, 68문항 응답, 65문항 정답이었다. 오답을 확인한 뒤 공판조서의 부정 어미 처리를 고치고 [형사소송규칙 제120조](https://www.law.go.kr/법령/형사소송규칙/제120조)를 재정신청 통지 근거에 추가했다. 두 문항 모두 다른 선지의 검토가 남았다. 불이익변경금지의 비교 기준을 확정하기 어려운 문항도 보류했다. 최종 수치는 이 세 문항을 보류한 뒤 같은 개발 자료에서 재측정한 결과다. 새 시험에 대한 정확도로 해석할 수 없다.

[변형문 테스트](../tests/test_exam_semantic.py)는 12개 관계에 어순 2종과 표현 4종을 조합한 96개 문장으로 구성한다. 공백과 문장 기호를 정규화했을 때 기출 분석 단위와 동일한 문장은 없었다. 같은 규칙에 맞추어 만든 회귀 테스트다. 주체·조건·기간을 바꾼 사례와 불완전한 복합문 등 10개 보류 사례도 따로 검사한다.

기출 표현의 출처는 인사혁신처 「공무원 기출문제 데이터셋(2005~2026)」이다. [사이버국가고시센터](https://gongmuwon.gosi.kr/)와 [공공데이터포털 15168062](https://www.data.go.kr/data/15168062/fileData.do)에서 제공하며 공공누리 제1유형에 따라 출처를 표시한다. 문장 일부는 분석용으로 정규화·변형했다.

## 20단계 법률 지식과 선지 대조

`knowledge`는 문항이나 정답 없이 사용한다. 예를 들어 공소장 변경 때 공소시효의 완성 여부와 기간 산정에 쓰는 기준은 서로 다르다. [대법원 2001도2902](https://www.law.go.kr/LSW/precInfoP.do?evtNo=2001도2902)를 인용한 기준을 조회할 수 있다.

```bash
python3 -m tools.evaluate_choices knowledge --reference 2001도2902
python3 -m tools.evaluate_choices analyze --year 2026 '공소시효가 완성된 경우에는 법원은 공소기각결정을 해야 한다.'
python3 -m tools.evaluate_choices analyze --year 2026 '일반공판에서는 자백보강법칙이 적용되지만 즉결심판에서는 자백보강법칙이 적용되지 않는다.'
```

첫 선지에서는 재판 형식이 기준과 달라 거짓을 제안한다. 둘째에서는 각 절차의 적용 범위를 따로 대조하고 두 주장 모두 일치해 참을 제안한다.

- [판단 기준](../law_rag/reasoning/exam_knowledge.py)은 11개 모듈의 근거 ID를 검사한다. 재판 사유와 형식, 필요적 변호 사유, 즉결심판 벌금 상한, 자백 보강의 절차상 예외는 기존 검토 모듈과 값을 공유한다. 나머지 기준에는 개별 검토를 거쳐 입력한 조건과 효과가 있다. `knowledge`의 65개 항목은 이번에 추가한 기준만 센다.
- [문장 분석](../law_rag/reasoning/exam_match.py)은 확인 가능한 조건과 주장 값을 추출한다. `method=knowledge`일 때 `comparisons`에서 주장의 값, 기준, 일치 여부, 모듈과 근거를 볼 수 있다. 조건의 성립이 사실관계에 달린 사례에는 일반 규칙을 그대로 대입하지 않는다. 일부 복합 선지는 `operator=all`로 결합한다. 결합 대상 중 하나라도 분석이 불완전하거나 시점이 맞지 않으면 보류한다. 통상적인 공판 순서 문제는 모든 보기가 지원하는 다섯 단계로 구성되어야 한다.
- 자동 규칙은 지원하는 한국어 구문에 한정된다. 근거 ID의 존재 확인만으로 해석과 시험일 당시 법령의 적용이 입증되지는 않는다. `since`는 규칙을 적용할 수 있는 최초 시험 연도이며 법령 시행일이 아니다. 판례 변경이나 법 개정은 따로 검토한다.
- 20단계의 예측 형식은 `law_rag.exam_predictions.v3`이었다. 이전 형식은 새로 생성한다. 채점 때는 원문과 자동 판단을 재검사하고 그 후에만 정답을 조회한다.

### 20단계 평가 결과

Legal Choices v0.5.2에서 내보낸 형사소송법 대표 책형 320문항(2011~2026년)을 사용했다. 입력은 19단계와 같았다. 원본 보류 2개를 제외하고 318문항을 분석했다.

| 조건 | 응답 | 정답 | 보류 | 전체 중 정답 비율 |
| --- | ---: | ---: | ---: | ---: |
| 자동 규칙 | 25 | 25 | 295 | 7.81% |
| 기존 AI 검토 메모 포함 | 57 | 57 | 263 | 17.81% |

1,285개 분석 단위 중 138개에 판단이 있다. 지식 대조 43개, 기존 비교 65개, 기존 패턴 30개다. 참 92개, 거짓 46개이고 나머지 1,147개는 미판정이다. 19단계에서 선택한 문항의 예측은 모두 유지했다. 최근 2개년의 자동 응답은 두 버전 모두 8/40이다.

`option_key_consistency`는 별도 지문 없는 단일 선택형 중 ‘옳은 것은’과 ‘옳지 않은 것은’에 한해 발문 극성과 단일 정답으로부터 예상한 진위를 비교한다. 자동 규칙은 대조 가능한 127개가 모두 일치했고 11개는 제외했다. 정답표에서 간접적으로 추정한 검사이므로 선지마다 전문가가 진위를 확정한 평가와 구분한다. 기존 기출을 개발에도 사용했으며 별도의 미공개 시험 성능을 추정할 수 없다.

## 19단계 선지별 명제 분석

단일 선지는 DB 없이 검사할 수 있다. 다음 예시는 상고 제기기간 10일이라는 주장과 형사소송법 제374조의 7일을 비교한다.

```bash
python3 -m tools.evaluate_choices analyze --year 2026 '상고의 제기기간은 10일이다.'
```

- `proposition`에는 주체 후보, 종결 표현, 수량과 단위, 조건과 예외 표지, 앞 선지 참조 번호를 기록한다. 주체 후보는 문장에 나타난 단어다. 실제 행위자와 조건은 지원하는 구문에서만 특정한다.
- `comparisons`는 주체·조건·법률효과에 관해 추출한 값과 검토 기준, 근거 ID, 시점 제한을 담는다. 위 예시에서 `claim`은 10일, `expected`는 7일, `truth`는 false다. 기산점이 추가되면 별도 검토한다. 일부 개정 규정은 적용 연도가 불확실하면 보류한다. 전체 연혁이나 시행일을 자동 적용하는 기능은 없다.
- `method`가 comparison이면 구조화한 비교, pattern이면 기존 규칙을 사용했다. 근거가 부족하면 `truth`는 null이고 `hold`에 사유가 남는다. 메모를 사용한 근거는 `arguments`의 assisted로 구분한다. 문장 분리는 기존 분석 단위를 따르며 임의의 복합 명제를 모두 분해하지 못한다.
- 2019년 7번 ④의 ‘위 ③’은 같은 문항에서 앞선 진술서의 특신상태를 가리키는지 확인한다. ③의 진위는 상속하지 않는다. ④만 단독 입력하면 참조가 없어 보류한다. 복구한 두 선지를 함께 처리하면 제314조와 [대법원 2012도725](https://www.law.go.kr/LSW/precInfoP.do?precSeq=173631)에 따라 ③ 참, ④ 거짓을 제안한다. 사례 지문 검토가 남아 문항 전체는 보류한다.
- `law_rag.exam_predictions.v2`는 채점 전 원문으로 명제와 자동 판단 근거를 재생성해 대조한다. 이 형식은 19단계의 기록으로 남긴다.

## 19단계 평가

Legal Choices v0.5.1의 국가직 9급 형사소송법 2011~2026년 대표 책형을 사용했다. 320문항 중 원본 보류 2개를 제외한 318문항에서 1,285개 분석 단위를 얻었다.

| 조건 | 대상 | 응답 | 정답 | 보류 | 전체 중 정답 비율 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 자동 규칙만 사용 | 320 | 19 | 19 | 301 | 5.94% |
| 자동 규칙만 사용한 2025~2026년 부분집합 | 40 | 8 | 8 | 32 | 20.00% |
| 같은 2개년에 기존 AI 검토 메모 추가 | 40 | 40 | 40 | 0 | 100.00% |
| 앞의 메모를 포함한 전체 | 320 | 51 | 51 | 269 | 15.94% |

자동 판단 95개 중 65개는 명제 비교, 30개는 기존 패턴이다. 참 59개, 거짓 36개를 제안하고 1,190개를 보류했다. 문항의 보류 사유는 근거 부족 229개, 조합 미완성 32개, 미지원 질문 27개, 맥락 검토 11개, 원본 보류 2개다. 메모를 포함하면 146개 단위에 판단이 있다.

정답표는 문항 단위다. 95개 판단 각각의 정확도는 측정하지 않았다. 19단계 예측은 채점 전 고정했지만 이전 단계에서 사용한 기출을 다시 사용했고 2019년 7번은 정정 과정에서 정답도 확인했다. 독립 시험에 대한 성능을 추정할 수 없다.

## 18단계 평가 기록

Legal Choices v0.5.0 배포본 `mpm-15168062-20260928`에서 국가직 9급 형사소송법 2011~2026년의 대표 책형을 사용했다. 규칙과 메모 모두 최초 채점 전에 고정했다. 출제 당시 정답과 일치하는지를 측정한다.

| 조건 | 대상 | 응답 | 정답 | 보류 | 전체 중 정답 비율 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 자동 규칙만 사용 | 320 | 11 | 11 | 309 | 3.44% |
| 자동 규칙만 사용한 2025~2026년 부분집합 | 40 | 6 | 6 | 34 | 15.00% |
| 같은 2개년에 AI 검토 메모 추가 | 40 | 40 | 40 | 0 | 100.00% |
| 앞의 메모를 포함한 전체 | 320 | 45 | 45 | 275 | 14.06% |

- 자동 규칙은 1,285개 단위 중 30개에 잠정 판단을 냈다. 문항 보류는 근거 부족 237, 조합 미완성 32, 미지원 질문 27, 맥락 검토 10, 원본 보류 2, 본문 단편 1이다. 2025년에는 자동 응답이 없어 응답 기준 정확도가 정의되지 않는다.
- [검토 메모](../evaluation/datasets/exam_review_notes.json)는 개발 중 AI가 선지와 자료를 읽고 작성한 53개 잠정 판단이다. 자동 규칙과 합쳐 최근 2개년 160개 단위 중 64개에 판단이 있다. 정답표를 열기 전에 작성했지만 기출 문구를 보고 규칙과 메모를 구성했다. 새로운 시험에서의 일반화, 모든 선지의 진위, 근거의 충분성, 현행법 일치 여부를 검증한 결과로 해석할 수 없다. 재실행은 저장된 메모를 사용하며 외부 모델을 호출하지 않는다.
- [기준 파일](../evaluation/datasets/exam_evaluation_baseline.json)의 `by_year`는 응답·정답·보류 순이다. `accuracy`는 정답/응답, `coverage`는 응답/전체, `correct_over_total`은 정답/전체다. 0건에 대한 나눗셈은 null이다.

## 재현

Bash와 Python 3.10 이상을 사용한다. 인접한 Legal Choices 저장소에 기본 DB가 필요하다. [v0.5.2 선지 경계 검사 커밋](https://github.com/OrientingFreeman/Legal_Choices/commit/e9cc04e35b0212518f338f9826aec233db0a7319)이 포함된 저장소에서 기존 설치와 신규 설치 모두 `bash run.sh init`을 실행한다. 이후 Legal Reasoning 저장소에서 실행한다.

```bash
bash tools/test_choices_evaluation.sh ../Legal_Choices
```

기본 DB에서 쟁점 및 정답 평가 기준과 일치하면 다음 내용이 표시된다. 원격 서버의 격리 테스트는 모의 DB를 이용하므로 이 절차를 대신하지 않는다.

```text
rules correct/answered/total 133 133 320
assisted correct/answered/total 160 160 320
PASS Legal Choices
```

개별 결과와 변경 영향을 확인할 때는 아래처럼 별도 파일을 만든다. 자동 평가에는 `--notes`를 생략한다.

```bash
(
  set -e
  w=$(mktemp -d)
  trap 'rm -rf -- "$w"' EXIT
  (cd ../Legal_Choices && bash run.sh export-lr) > "$w/questions"
  (cd ../Legal_Choices && bash run.sh export-concepts) > "$w/concepts"
  python3 -m tools.evaluate_choices freeze "$w/questions" "$w/concepts" "$w/frozen.json" \
      --notes evaluation/datasets/exam_review_notes.json > "$w/digest"
  python3 -m tools.evaluate_choices score "$w/frozen.json" ../Legal_Choices/instance/choices.sqlite3 \
      --digest "$(cat "$w/digest")"
  python3 -m tools.evaluate_choices impact "$w/frozen.json" 2003도5693 315 \
      --digest "$(cat "$w/digest")"
)
```

## 해석과 검수

1. `freeze`는 정답이 분리된 검색용 자료와 개념을 받는다. 내보내기에 정답 필드가 섞이면 거부한다. 선지마다 근거 ID와 이유, 잠정 진위 또는 보류 사유를 저장한다. 선지와 질문 본문은 저장하지 않는다. 원본 보류는 채점 분모에 유지한다.
2. 단일 선택형은 발문이 요구하는 극성과 일치하는 후보가 하나일 때만 답한다. 다른 선택지의 진위가 미확인일 수 있다. 조합형은 모든 진술에 판단이 있어야 하며 조합을 실제 보기와 비교한다. 서로 반대되는 판단, 복수 후보, 한 글자 단편이 있으면 문항 전체를 보류한다. 의견 일치는 법률상 확정이 아니다.
3. `score`는 미리 보관한 해시를 대조하고 SQLite를 읽기 전용으로 연다. 전체 기본 책형, 배포본, 문항 내용, 판단의 일관성을 확인한 뒤에만 원본 정답을 조회한다. 정답 충돌, 가안, 복수정답, 정답 누락은 별도로 보류한다. 해시는 변경을 확인하는 값이며 작성 시점을 증명하는 전자서명은 아니다.
4. `impact`는 입력한 변경 근거 ID와 직접 인용한 단위(`cited`), 검토 후보만 연결된 단위(`candidates`)를 구분한다. 자동으로 개정·판례 변경을 발견하지는 않는다. 변경일과 시험일을 대조하고 새 검토본을 별도로 만든다. 예컨대 2026년 15번의 구 검찰청법과 후속 법률은 시점을 구분한다. 원본 내용이 바뀌면 이전 검토 메모를 그대로 적용할 수 없다.

근거 ID의 숫자는 [형사소송법](https://www.law.go.kr/법령/형사소송법) 조문이며 하이픈 뒤 숫자는 가지번호다. 사건번호는 대법원 판례다. `precSeq-숫자`는 국가법령정보센터 판례 일련번호로 [예시 판례](https://www.law.go.kr/LSW/precInfoP.do?precSeq=241601)에서 확인할 수 있다. `jury`는 [국민참여재판법](https://www.law.go.kr/법령/국민의형사재판참여에관한법률), `communications`는 [통신비밀보호법](https://www.law.go.kr/법령/통신비밀보호법), `procedure-rule`은 형사소송규칙, `constitution`은 헌법, `courts`는 법원조직법, `prosecution-legacy`는 구 검찰청법, `prosecution`은 공소청법이다. 검토 예시로 [구속적부심문조서](https://law.go.kr/LSW/precInfoP.do?precSeq=83049)와 [유류 정보저장매체](https://www.law.go.kr/LSW/precInfoP.do?evtNo=2021도1181)가 있다.
