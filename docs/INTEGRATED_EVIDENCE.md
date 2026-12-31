# 형사소송법 통합 증거 검토

`assess`는 검수자가 입력한 사건에서 검토 순서와 보류 사유를 찾는다. `audit`은 Legal Choices에서 근거를 확인할 선지와 질문을 찾는다. 선지에 적힌 주장을 확인된 사실로 취급하지 않으므로 두 입력은 서로 대체할 수 없다. 로컬에서 실행하며 문제은행의 정답, 학습 기록, 공개 API를 변경하지 않는다.

## 복합 사례 실행

저장소 루트에서 실행한다.

```bash
python3 -m tools.review_integrated_evidence assess examples/legal_reasoning/integrated_evidence.json
python3 -m tools.review_integrated_evidence assess examples/legal_reasoning/integrated_evidence.json --graph
python3 -m pytest -q tests/test_integrated_evidence.py
```

[예시](../examples/legal_reasoning/integrated_evidence.json)는 한 피고인의 자백이 담긴 경찰 조서를 본증으로 쓰는 가상 사례다. 수집 절차, 임의성, 전문법칙, 증거동의를 확인한 뒤 검수자가 제시한 보강자료를 검토한다. 결과에서 `holds`가 비어 있고 `corroboration`이 `combined_weight_review`여도 충분성은 사람이 검토한다.

다음 명령으로 동의의 진정성 확인 여부 한 가지가 후속 단계에 미치는 영향을 볼 수 있다.

```bash
python3 - <<'PY'
import json
from pathlib import Path
from law_rag.reasoning.integrated_evidence import assess

case = json.loads(Path("examples/legal_reasoning/integrated_evidence.json").read_text(encoding="utf-8"))
for value in (True, None, False):
    case["use"]["consent"]["authentic"] = value
    report = assess(**case).to_dict()
    print(value, report["holds"], report["stages"]["corroboration"]["route"])
PY
```

확인값이 null 또는 false이면 증거동의 경로가 미해결 상태로 남고 보강 검토는 `deferred`가 된다. 독립된 전문 예외로 검토하려면 별도 시나리오에서 해당 사실을 입력한다.

## 사실 검토 계약

한 건은 증거 하나, 피고인 한 명, 사용 목적 하나로 한정한다. 아래 키 중 하나 이상을 지정한다. 각 객체는 해당 모듈의 입력에서 기준일을 뺀 형태다. 빈 객체는 미확인 사실을 묻고, 키를 생략하면 해당 경로를 선택하지 않는다.

| 입력 | 검토 경로 | 연결 규칙 |
| --- | --- | --- |
| principles | [기본원칙·증명·자수·압수물 처리](PRINCIPLES_REVIEW.md) | 고지·퇴정 사실을 대조하고 증명과 증명력 검토를 보강 뒤에 배치한다. |
| prosecution | [고소·고발·수사종결·공소제기](PROSECUTION_REVIEW.md) | 선택한 단계만 검토하며 고소·고발의 종류와 신청인의 지위, 절차의 시간 순서를 대조한다. |
| trial | [공판절차·공판준비·증거개시·방어권](TRIAL_REVIEW.md) | 준비와 본공판 출석을 구분하고 같은 자료의 신문 기회·동의 간주·조사 여부를 연결한다. |
| court | [법원·관할·제척·기피·회피·소송주체](COURT_REVIEW.md) | 관할 경합과 재판 형식, 기피 기각과 불복, 공동피고인과 증인신문·국선변호를 연결한다. |
| procedure | [소송행위·송달·기간·재판·소송비용](PROCEDURE_REVIEW.md) | 송달과 선고일, 구속영장 청구 시계, 재판 형식과 비용 불복을 연결한다. |
| judgment | [공소시효·선행재판·재판 형식](JUDGMENT_REVIEW.md) | 재정신청·기소·소추조건을 연결하고 면소와 두 종류의 공소기각 후보를 구별한다. |
| appeal | [상소·항고·불이익변경금지·기간](APPEAL_REVIEW.md) | kind와 한 개 이상의 단계로 재판 형식, 변호인 통지, 심판 범위와 형 비교를 대조한다. |
| special | [재심·비상상고·약식절차·즉결심판](SPECIAL_REVIEW.md) | 선행재판과 재심, 재심 개시와 본안, 정식재판 청구와 형 비교, 즉결심판과 증거 특례를 연결한다. |
| investigation | [수사 개시·임의수사·강제수사](INVESTIGATION_REVIEW.md) | 자유 제한, 피의자 지위 및 신체 조치에 맞추어 후속 검토를 연다. |
| arrest, detention | [체포·구속](CUSTODY_REVIEW.md) | 체포 후 구속이면 둘 다 입력한다. 체포 관련 압수와 연결할 수 있다. |
| interview | [피의자신문](CUSTODY_REVIEW.md) | 수사기관 신문으로 위법수집 검토를 연다. 압수와 분리한다. |
| search | [압수·수색](SEARCH_SEIZURE_REVIEW.md) | 같은 압수의 위법수집·후속 증거 입력은 search.collection으로 전달한다. |
| collection | [위법수집증거](EXCLUSION_REVIEW.md) | search와 동시에 지정하지 않는다. 별도 신문은 새 검토 건으로 분리한다. |
| statement | [자백·임의성](CONFESSION_REVIEW.md) | 기존 statement.collection은 수집 단계로 한 번만 옮긴다. 본인의 자백인 경우 증명력 검토 전에 보강 검토를 둔다. |
| reported | [전문법칙과 문서](HEARSAY_REVIEW.md) | 진실성 입증에 동의를 주장하면서 use가 없으면 자료 유형에 맞는 증거동의 검토를 열고 미확인 요건을 묻는다. |
| use | [증거동의·탄핵·기억 환기](AGREEMENT_REVIEW.md) | 같은 진술의 voluntary는 statement와 공유한다. 서로 다르면 입력을 거부한다. 탄핵·기억 환기를 본증으로 승격하지 않는다. |

- 최상위 `as_of`에 YYYY-MM-DD 기준일을 한 번만 입력한다. 기존 모듈의 2026-10-02 이후 검토 구간을 유지한다. 전문법칙·일반 위법수집은 2026-12-23까지, 고소·고발·수사종결·공소제기·공판절차·상소·항고·특별소송절차·법원·관할·소송주체·소송행위·송달·기간·재판·소송비용·공소시효·선행재판·재판 형식·수사 경계·체포·구속·신문·자백·압수·수색과 수사기관의 search, arrest, questioning, investigation 수집 및 증거동의는 2026-12-24까지다. principles는 2026-12-25까지다. 연결된 경로 하나라도 범위를 벗어나거나 기준일이 없으면 전체를 `date_review`로 보류하고 근거를 출력하지 않는다.
- 입력한 위법성, 조서 작성 절차의 적법성, 사용 금지 사유는 자동으로 서로 대체하지 않는다. 수집 위험과 후속 증거의 관계, 임의성, 전문법칙, 동의 등 선행 검토가 남으면 보강자료 평가를 유보한다. 선행 검토가 열리지 않았더라도 검수자가 `statement.other_requirements_met=true`를 명시해야 보강 단계로 넘어간다.
- 결과 계약은 `law_rag.evidence_review.v1`이다. `order`로 순서를 확인하고 `stages`에서 각 결과를 읽는다. `links`는 공유한 사실이나 자동 연결, `holds`는 보류 사유, `follow_up`은 추가 질문이다. 단계별 후보가 있어도 보류 중이면 `conditional=true`다. 전체 결과는 항상 `review_required=true`, `admissibility=null`이다.
- `reference_modules`는 근거 ID별로 사용 모듈을 보존한다. `--graph`는 모듈별 사실과 질문을 구분하고 동일 조문·판례의 노드와 출처를 합친다. 검토 순서와 보류 사유는 그래프 metadata에 있다.

## Legal Choices 전체 점검

인접 경로에 Legal Choices v0.5.2 기본 DB가 준비된 경우 다음 명령으로 [기준 결과](../evaluation/datasets/integrated_evidence_baseline.json)를 재현할 수 있다. 신규 설치와 기존 DB 갱신 모두 Legal Choices 저장소에서 `bash run.sh init`을 먼저 실행한다.

```bash
(
  set -e
  workdir=$(mktemp -d)
  trap 'rm -f "$workdir/questions.jsonl" "$workdir/concepts.jsonl" "$workdir/report.json"; rmdir "$workdir"' EXIT
  (cd ../Legal_Choices && bash run.sh export-lr) > "$workdir/questions.jsonl"
  (cd ../Legal_Choices && bash run.sh export-concepts) > "$workdir/concepts.jsonl"
  python3 -m tools.review_integrated_evidence audit "$workdir/questions.jsonl" "$workdir/concepts.jsonl" \
    --pilots evaluation/datasets --summary > "$workdir/report.json"
  diff -u evaluation/datasets/integrated_evidence_baseline.json "$workdir/report.json"
)
```

다른 배포본은 `--pilots`와 디렉터리, diff를 생략한다. 기본 출력에는 전체 보고서와 rows가 있다. `--summary`는 rows를 생략한다. `--jsonl`은 분석한 단위당 한 줄만 출력하므로 문항 보류 목록은 별도로 전체 보고서에서 확인한다.

```bash
python3 -m tools.review_integrated_evidence audit questions.jsonl concepts.jsonl --jsonl > review_units.jsonl
```

선지 전달 계약은 `law_rag.legal_choices_review.v1`이다. 배포본과 문항 ID로 기본 책형·형사소송법 자료를 연결하고 시험지 ID를 대조한다. 중복·누락·배포본 혼합은 거부한다. 원본 검토 대상과 분리 불가능한 문항은 각각 source_review와 segmentation_review로 남긴다.

- `release, question_id, unit_id`가 단위 식별자다. 지문에서 분리한 `origin=passage`의 derived ID는 원본 선택지 ID로 다시 기록하면 안 된다.
- `modules`에는 후보 쟁점, 질문, 유의점, 기준일 검토 여부가 담긴다. `trigger=topic`은 기본 분류에 해당하는 규칙이고 `trigger=unit`은 선지에 별도 단서가 있는 다른 모듈이다. 짧은 공통 표현만으로 다른 모듈을 활성화하지 않는다. `order`가 비어 있으면 미분류다.
- `reference_modules`의 근거는 검토 후보이며 검증된 지식베이스 연결이 아니다. 출력에 선지 본문·정답·학습자 기록을 싣지 않는다. 이 저장소에서 Legal Choices로 자동 등록하거나 채점하지 않는다.

### 기본 배포본 mpm-15168062-20260928 검사 결과

| 항목 | 17단계 | 18단계 | 19단계 |
| --- | ---: | ---: | ---: |
| 2011~2026년 형사소송법 대표 문항 | 320 | 320 | 320 |
| 분석 문항 / 원본 보류 | 318 / 2 | 318 / 2 | 318 / 2 |
| 분석 단위 / 지문에서 분리한 단위 | 1,285 / 42 | 1,285 / 42 | 1,285 / 42 |
| 후보가 있는 문항 / 단위 | 318 / 1,197 | 318 / 1,284 | 318 / 1,285 |
| 복수 모듈이 있는 문항 / 단위 | 237 / 457 | 237 / 457 | 237 / 458 |
| 미분류 단위 | 88 | 1 | 0 |

19단계는 Legal Choices v0.5.1에서 2019년 7번 ③·④를 복구한 결과다. 전문 모듈이 1,199개를 찾았다. 전문 모듈이 모두 비었을 때만 보조 질문을 추가한다. 보조 경로 86개 중 85개는 선지에서, 1개는 약식명령 청구와 공판절차 회부에 관한 지문에서 근거 단서를 찾았다. 후자는 `trigger=context`이다. 1,285개 모두 기준일 확인이 필요하며 신법 적용 시점에 관한 2개에는 직접 연결할 근거 없이 검토 질문만 있다.

복수 모듈이 있는 458개 중 261개에서 같은 근거 ID를 둘 이상이 제시했다. `reference_modules`는 근거별로 모든 모듈을 보존한다. 중복 근거를 독립된 표로 집계하지 않는다. 후보의 중복만으로 법적 결론이 충돌한다고 보지도 않는다. `supplemental_issues`는 한 선지의 복수 쟁점을 허용한다.

기존 표본에서 주 쟁점 표식 969개를 모두 회수했다. 범위 밖 표식 152개 중 3개에도 단서가 잡혔다. 긴급체포 후 검사의 대면 조사, 송달불능 후 피고인 불출석, 공개금지와 반대신문에 관한 사례다. 복수 쟁점 가능성이 있어 검수 대상으로 유지한다. 동일 단위가 여러 모듈의 표본에 들어갈 수 있다.

[기출 정답 평가와 변경 영향 추적](EXAM_EVALUATION.md)은 별도 명령으로 실행한다. 쟁점 후보의 수만으로 기출 정답률이나 법률 판단의 타당성을 계산할 수 없다.

## 서버에서 작업 브랜치 검증

[211~215단계](EXAM_RATIO215.md)의 판례 원문 위치, 필수 요건, 법령 연혁, 반대 근거와 채점 전 예측 해시도 검사한다.

[205~210단계](EXAM_LOGIC210.md)의 중첩 조건, 명시적 예외, 법령 참조, 양태, 근거 충돌과 개발 시험의 예측·채점 해시도 검사한다.

[195~204단계](EXAM_INFERENCE204.md)의 적용 범위와 예외, 다단계 증명, 모델 제안의 한계, 개발 시험의 예측·집계 해시와 문항별 완전 입증 조건도 검사한다.

[191~194단계](EXAM_DOCTRINE194.md)의 판결문 대조, 판례 변경과 법령 연혁, 학설 구분, 반례와 전체 명제 입증, 채점 전 예측 고정도 검사한다.

[187~190단계](EXAM_JOINT190.md)의 근거 중복·충돌 처리, 의미 정규화, 복합문 전체 입증, 적용 범위와 예측 고정도 검사한다.

[182~186단계](EXAM_RULES186.md)의 명제 구조, 판결문 위치, 판본 연결, 조건·예외, 규칙 등록과 예측 기록도 검사한다.

[178~181단계](EXAM_REBUTTAL181.md)의 응답 토큰 교차 배치, 반대 근거 검색, 오류 유형 판별, 반례 원문 대조와 채점 분리를 검사한다. 모델 추론과 판례 자료 재구성은 별도 재현 절차에 있다.

[176~177단계](EXAM_ISOLATION177.md)의 근거 제거, 쟁점 분리, 판결 구간 대조, 모델 입력 격리와 채점 순서도 검사한다. 실제 가중치와 개발 시험 자료는 별도 재현에만 필요하다.

[171~175단계](EXAM_PROOF175.md)의 독립 검토 입력, 원문 대조, 법률 개념 검색, 의미 비교, 조건 추론과 잠금 검사도 포함한다.

[163~170단계](EXAM_AUTHORITIES.md)의 검색·근거 검토·전 명제 확정·채점 분리 검사도 포함한다. 모델과 판례 원본을 이용한 측정은 별도로 실행한다.

[155~162단계](EXAM_TRANSFER162.md)의 모델 실험·법리 연결·사례 적용과 예측 기록 검사도 포함한다. 모델 실행은 별도 절차를 따른다.

[149~154단계](EXAM_READINESS.md)의 검색·근거 판단·채점 분리 검사도 포함한다. 실제 모델 재측정은 별도 절차를 따른다.

[141~148단계](EXAM_SYNTHESIS.md)의 근거 연결과 추출·고정 기록 검사도 포함한다. 별도 원자료와 Qwen 실행은 기출 재현 절차를 따른다.

[132~140단계](EXAM_GENERALIZATION.md)의 근거 검증·변형 검사와 고정 기록 대조도 아래 명령에 포함된다. 실제 모델 추론은 별도로 실행한다.

운영 저장소에서 브랜치를 전환하지 않고 원격 커밋을 확인한다. 서버에 Bash, Git, tar, Python 3.10 이상과 venv, GitHub 저장소 읽기 권한, 테스트 패키지 설치를 위한 네트워크가 필요하다. 아래 경로는 기존 서버 구성을 기준으로 한다.

```bash
(
  set -eo pipefail
  cd ~/projects/law-rag-qa-planner
  git fetch origin feature/hearsay-review-pilot
  rev=$(git rev-parse FETCH_HEAD)
  git show "$rev:tools/test_evidence_server.sh" | bash -s -- "$rev"
)
```

[124~131단계 검증](EXAM_APPLICATION.md)에는 공통 사실과 시각, 당사자 역할, 중첩 예외, 판본·판례 범위, 검색 교체 제한과 채점 전 예측 고정 검사가 포함된다.

스크립트는 홈 디렉터리에 임시 폴더를 만들고 지정한 커밋의 추적 파일만 풀어 별도 가상환경에서 형사절차·증거법·스키마·명제 분석·법률 지식 대조·의미 검색·명제 구조와 열거 주체 대조·함의와 모순·사례형 요건과 다중 근거 결합·LLM의 원문 구간 선택과 조문 포섭·법령 판본과 판례 요지의 추출 및 대조·선지 요건별 함의와 모순·전항 연결·미판단 사유 진단·주체 및 조건 복원·열거와 중첩 예외 대조·쟁점별 검색 및 재정렬·복수 근거 결합과 누락 검증·판례 사실관계 및 법리 추출·인용과 변경 경고·판례 캐시 무결성·판례 요건 포섭과 주체 변경·조건 누락·복수 판결요지 의존성·모델 불일치 시 보류·별도 시험 분리·예문 제외 검색 평가·연쇄 추론·발문별 판정·어순과 부정 변형·복합 선지·개수 및 ○× 조합·모의 DB 채점 테스트를 실행한다. 통합 증거, 체포·구속·신문, 자유 제한과 신문, 응급실 채혈, 재정신청 이후 공소장변경, 불송치 이의신청, 정지 기간이 겹치는 공소시효, 약식명령과 추가 범행의 선후, 증거개시 명령 불이행, 반대신문 기회, 간이공판 자백, 재소자 항소와 형 변경, 공소기각결정에 대한 즉시항고, 수사기관 처분에 대한 준항고, 재심에서의 형 변경, 비상상고의 효력, 약식명령 실효, 즉결심판의 자백 특례, 동일사건의 관할 경합, 기피 간이기각, 공동피고인 증언, 성명모용, 절차 하자, 공시송달, 영장청구기간, 판결이유와 항소, 비용보상, 기본원칙과 공개심리, 진술거부권, 자수, 압수물 환부, 간접증거에 관한 32개 그래프를 검증한다. 33단계는 판례와 선지의 요건 대응, 결론 반전, 잘못된 모델 출력 차단, 전체 근거의 충돌, 단계별 집계와 원문 비노출을 검증한다. 34~38단계는 원문 인용 누락, 별도 판례의 격리, 전제 변경과 결론 반전, 고정하지 않은 예측의 채점 차단을 검사한다. 39~44단계는 단일정답형·조합형 소거, 선지 보류 보존, 판결 원문과 조문 판본 검증, 특별사면 후 형 선고 보류, 제314조 발문의 적용 범위를 검사한다. 91~97단계는 검색 누락, 확장 판례 캐시, 명제 분해, 요건 대조와 반례, 외부 호출 한도, 정답 분리와 예측 재검사를 포함한다. [105~115단계](EXAM_REASONING.md)는 독립 명제, 예외, 조합 제약, 사건 순서, 근거 연결과 예측 고정을 검사한다. 98~104단계는 누락 원인, 토큰 예산, 자료 무결성, 판본 선택, 검색어 확장, 순위 결합과 채점 대조를 검사한다. NumPy가 필요한 검사는 경량 가상환경에서 생략될 수 있다. [104단계 모델 평가](EXAM_HYBRID.md)와 [실물 기출과 정답표를 사용하는 평가](EXAM_RETRIEVAL.md)는 별도로 실행한다. 모델 연동에는 모의 출력, 근거 수집에는 합성 HTML을 사용한다. [구성별 기여도와 독립 명제 평가](EXAM_CONTRIBUTION.md)의 합성 테스트도 포함한다. 실제 모델 검증은 [기출 평가](EXAM_EVALUATION.md)에서 별도로 실행한다. 완료되면 임시 폴더를 정리한다. 출력 마지막의 `PASS` 뒤 해시가 이번 패치의 커밋인지 확인한다. 운영 가상환경의 패키지와 서비스 설정은 바꾸지 않는다. 이 절차는 저장소의 신뢰하는 코드를 같은 사용자 권한으로 실행하므로 테스트할 커밋에 한해 사용한다.

운영 데모 상태는 서버에서 별도로 확인할 수 있다. 포트를 변경했다면 현재 내부 포트에 맞춘다.

```bash
systemctl is-active law-rag
curl -fsS --max-time 10 http://127.0.0.1:8001/health
```

상태 확인은 현재 가동 중인 버전을 대상으로 한다. 이번 통합 검토 기능은 CLI로 제공하며 이 테스트로 공개 웹 UI나 API가 변경되지는 않는다. Legal Choices 전체 기출 비교는 위의 별도 절차를 사용한다.
