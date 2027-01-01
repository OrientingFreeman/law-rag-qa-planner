# 487~564단계 조건과 법적 효과 연결

[486단계 기준선](EXAM_ISSUE486.md) · [자료 해시](../evaluation/datasets/exam_series_sources.json) · [전체 재실행 검증](../evaluation/datasets/exam_live_series564.json)

2014년 진단시험의 전체 정답은 11/20에서 16/20으로, 확정 명제는 50/84에서 79/84로 늘었다. 보류 문항도 분모에 포함했다. 2019·2020년 개발시험의 최종 정답은 각 19/20으로 유지했다. 이 결과를 미학습 시험 정확도로 쓰지 않는다. 2014년 자료로 문형과 쟁점을 선정했고 일부 해설이 이전 검색에 노출되었다. 2017·2018년 봉인시험을 사용하지 않았다.

## 13회 구현과 측정

각 행은 여섯 단계의 작업을 묶은 커밋이다. 명제 수를 누르면 해당 회차의 채점 집계를 볼 수 있다. 모든 회차에서 세 연도의 개별 명제 총 243개를 검사했다.

| 단계 | 순서대로 수행한 작업 | 2014 정답 | 확정 명제 |
|---|---|---:|---:|
| [487~492](https://github.com/OrientingFreeman/law-rag-qa-planner/commit/2438f9d0e37afcdb18e1f0f0c7aa920ce98f156c) | 조건 분리, 각하 후 재제기, 공소장 변경, 추완, 범칙금 효력, 반대 문장 대조 | 11/20 | [53/84](../evaluation/datasets/exam_series_492.json) |
| [493~498](https://github.com/OrientingFreeman/law-rag-qa-planner/commit/b86d76bc401341a7c4c513a9ed8e5201489a2d3d) | 성명모용, 표시 정정, 일시 오기, 장소 오기, 방어권, 양쪽 전제 동시 검증 | 12/20 | [54/84](../evaluation/datasets/exam_series_498.json) |
| [499~504](https://github.com/OrientingFreeman/law-rag-qa-planner/commit/7a96336d3017b8174705aa1cfc03ce5019a83d9f) | 적부심과 보석 청구, 직권 보석, 낭독 대체, 상소기간, 상소법원, 고지 결합 | 13/20 | [57/84](../evaluation/datasets/exam_series_504.json) |
| [505~510](https://github.com/OrientingFreeman/law-rag-qa-planner/commit/6f5bbcd093f3086836dcd0c9f345fe95799a8289) | 관할 변경 방향, 재배당, 병합 재량, 치료감호 청구 시점, 치료감호 관할, 피고사건 관할 | 13/20 | [59/84](../evaluation/datasets/exam_series_510.json) |
| [511~516](https://github.com/OrientingFreeman/law-rag-qa-planner/commit/81512cb6ff716a774341bb903168a17802cf1462) | 시각 차이, 양립 가능성, 규범적 요소, 단일 행위, 상상적 경합, 기판력 | 13/20 | [61/84](../evaluation/datasets/exam_series_516.json) |
| [517~522](https://github.com/OrientingFreeman/law-rag-qa-planner/commit/dfa475c88be029f183ad2a839e5587b7f7bcdee7) | 체포 필요성, 무영장 요건, 녹음 주체, 대리 녹음, 민간 유인, 수사기관 관여 | 13/20 | [64/84](../evaluation/datasets/exam_series_522.json) |
| [523~528](https://github.com/OrientingFreeman/law-rag-qa-planner/commit/cc71884f6145a4c683d141237d2169780e29fce4) | 형식적 적법성, 내용의 적정성, 신체의 자유, 전문 예외, 필요성, 신빙성 | 14/20 | [67/84](../evaluation/datasets/exam_series_528.json) |
| [529~534](https://github.com/OrientingFreeman/law-rag-qa-planner/commit/76c5ee3c61af8bbf05f975596d3b15ef1d8cbc79) | 법관 경질, 병합 신청, 경합 재심, 간이절차 취소, 위헌심판 제청, 배심원 변경 | 15/20 | [73/84](../evaluation/datasets/exam_series_534.json) |
| [535~540](https://github.com/OrientingFreeman/law-rag-qa-planner/commit/5c07e9470cbc5b5e00648d3ce4cd85c397480dc6) | 공개 범위, 기소 통지, 방청 인원, 퇴정, 불복 사유, 촬영 동의 예외 | 16/20 | [77/84](../evaluation/datasets/exam_series_540.json) |
| [541~546](https://github.com/OrientingFreeman/law-rag-qa-planner/commit/3df0b1b9c068c498fc7ce780f8a12730fec767ab) | 행위자 연결, 수집 과정, 직접 증거, 위법수집 배제, 후속 증거 구별, 전제 변경 검증 | 16/20 | [79/84](../evaluation/datasets/exam_series_546.json) |
| [547~552](https://github.com/OrientingFreeman/law-rag-qa-planner/commit/29a1271151d0cf309ee471f52c12eccd14653693) | 발화자, 청취자, 녹음 행위, 입증 목적, 사본과 전문 구분, 목적 누락 차단 | 16/20 | [79/84](../evaluation/datasets/exam_series_552.json) |
| [553~558](https://github.com/OrientingFreeman/law-rag-qa-planner/commit/8ddf98fe7c98b51747b16f9f71c6d38549567d6d) | 대상 확인, 1심 누락, 안내, 숙고 시간, 불희망 의사, 이의 포기 | 16/20 | [79/84](../evaluation/datasets/exam_series_558.json) |
| 559~564 | 원자료 조회, 문맥 분리, 보류 유지, 근거 재검증, 해석 제외 비교, 전체 재실행 | 16/20 | [79/84](../evaluation/datasets/exam_series_564.json) |

## 추론의 범위

- 단일 명제와 그 명제의 사실관계, 기준일만 새 추론기에 전달한다. 앞선 답이나 나머지 선지로 결론을 채우지 않는다. 서로 다른 근거가 충돌하면 보류하고, 기존 검토 사유를 해제하지 않는다. 둘 이상의 법적 효과가 있는 문장은 모든 하위 판단과 근거를 확보해야 한다.
- 판례 인용은 문서 해시, 사건번호, 쟁점, 이유 문단의 위치와 해시를 검사한다. 법령은 기준일 스냅샷의 조문과 필요한 문구를 검사한다. 모든 인용 조문의 연혁 전체를 자동 검증하는 기능은 없다. 규칙은 검토한 쟁점과 한정된 표현을 수작업으로 연결한 것이다. 임의의 법률 문장에 대한 범용 해석 성능을 나타내지 않는다.
- 별도의 수작업 검토에는 [2009도6946·2009감도24](https://www.law.go.kr/LSW/precInfoP.do?precSeq=140872), [93헌바26](https://www.law.go.kr/detcInfoP.do?detcSeq=135266), [헌법재판소법 제42조](https://www.law.go.kr/법령/헌법재판소법/제42조), [법원조직법 제58조](https://www.law.go.kr/법령/법원조직법/제58조), [촬영규칙 제4조](https://www.law.go.kr/LSW/lsLawLinkInfo.do?chrClsCd=010202&lsJoLnkSeq=900171308)를 사용했다. 외부 출처의 해시는 검토한 관계와 서지정보에 대한 것이다. 실행할 때 외부 원문을 다시 내려받지 않는다.
- 유죄판결 고지는 [재형 85-1](https://www.law.go.kr/admRulInfoP.do?admRulSeq=2200000095883)의 문맥에서 통상적 형 선고로 읽었다. 인권 우위는 신체의 자유, 재배당은 신청서 제출만으로 관할을 바꾸는 경우, 치료감호는 변론 종결 전 청구로 한정했다. 대리 녹음은 상대방의 동의와 허가가 없다는 판례와의 유추, 사인의 유인은 함정수사 성립 여부만 판단한 결과다. 촬영은 공익 예외만 검사했다. 퇴정에 관해서는 2014년 당시 조문의 전문을 독립적으로 검증하지 못해 해석 경로에만 포함했다.
- 552단계 최초 시도에서 녹음의 입증 목적을 추정해 2019년 확정 명제 79개 중 1개가 정답표와 불일치했다. 그 시도에서 문항은 19/20이었다. 발화 자체가 요증사실이라고 명시해야 적용하는 것으로 좁힌 뒤 다시 측정했다. 표와 등록 파일에는 이 수정 후 결과를 사용했다. 이 개발시험은 수정에도 사용됐다.

## 남은 병목

2014년 보류 명제는 5개다. 병합심리 신청의 처리, 금품 수수자의 공범 관계 변경, 무전 후 발견한 차량 운전자의 체포에 관한 문항은 각각 하나씩 남았다. 후속 감정서와 피해자의 진술서가 남은 문항은 둘을 모두 검증해야 한다. 2019년은 녹음의 요증사실, 2020년은 국민참여재판 불희망 의사가 명시되지 않은 경우다. 불명확한 전제를 채워 넣지 않았다.

## 평가 방식

각 회차는 486단계의 해시가 고정된 동일 명제별 결론을 재사용하고 새 모듈을 처음부터 누적 적용한다. 통합, 독립, 일반, 저장 경로 제외, 쟁점별 대조, 축소의 여섯 경로에서 명제 순서를 뒤집어 다시 계산한다. 두 결과가 같아야 채점 전 로컬 해시를 고정한다. 채점 후 직전 회차와 비교하고, 해당 회차 코드와 집계 및 해시를 한 커밋으로 기록한다. 별도 채점 전 원격 등록 절차는 없다. 546단계부터 문맥 어댑터도 별도로 검증한다.

집계 배열은 정답 문항, 제출 문항, 확정 명제, 정답표와 일치한 명제, 비교 가능 명제, 충돌 수, 직전 단계 대비 상태 전환 순이다. ‘일반’과 ‘축소’는 486단계의 각 경로에 신규 해석 표시가 없는 규칙만 추가했다. 564단계에서는 통합 경로의 기존 추론을 그대로 두고 신규 해석만 제외한 결과도 별도로 측정했다.

## 564단계 전체 재실행 결과

기존 판례·조문 인덱스와 486단계 추론기를 다시 구성했다. 동결된 하위 검색 입력을 사용해 기존 판단을 다시 계산하고 새 규칙을 결합했다. 3개 연도 × 6개 경로 모두 명제별 판정 및 증명 기록 해시가 증분 실행과 같았다. 신규 해석 표시를 제외한 통합 경로도 별도로 실행했다.

| 경로 | 2014 진단 | 2019 개발 | 2020 개발 |
|---|---|---|---|
| 564 통합 | 16/20 · 79/84 | 19/20 · 78/79 | 19/20 · 79/80 |
| 487단계 이후 해석 표시 제외 | 11/20 · 54/84 | 19/20 · 78/79 | 19/20 · 79/80 |
| 저장 경로 제외 | 16/20 · 79/84 | 1/20 · 23/79 | 0/20 · 17/80 |
| 독립 | 11/20 · 70/84 | 0/20 · 1/79 | 0/20 · 1/80 |
| 일반 | 0/20 · 10/84 | 0/20 · 1/79 | 0/20 · 1/80 |

진단시험에서 새로 맞힌 다섯 문항은 모두 신규 해석에 의존한다. 29개 추가 확정 명제 중 25개가 해석을 제외하면 다시 보류된다. 해석 표시는 구현 시 부여한 분류이며 외부 법률가의 독립 검증을 거치지 않았다. 79/79는 정답표에서 진위를 도출할 수 있는 확정 명제의 일치 수다. 새 문장에 대한 신뢰도나 모든 근거의 정확성을 증명하지 않는다. 다음 평가는 새 출제 자료를 보지 않은 상태에서 구현과 평가 기준을 고정한 뒤 실시해야 한다.

## 재현 절차

[486단계](EXAM_ISSUE486.md)의 비공개 입력과 실행 결과, 같은 셸 변수가 필요하다. 공개 저장소만으로는 실제 시험 채점을 재현할 수 없다. 추론과 채점 명령은 서로 별도 프로세스로 실행한다. 깨끗한 임시 체크아웃에서 실행하고 등록 파일이 바뀌지 않았는지 검사한다.

```bash
set -eo pipefail
umask 077
export LAW_RAG_LLM_PROVIDER=deterministic OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2
for year in 2014 2019 2020; do
  python -m tools.series_sources "$d" "$prior" "$r" "$year"
done
for stage in $(seq 492 6 564); do
  runner=tools.series
  if [ "$stage" -ge 546 ]; then runner=tools.series_context; fi
  python -m "$runner" predict "$d" "$prior" "$r" "$stage"
  python -m "$runner" grade "$d" "$prior" "$r" "$stage"
  git diff --exit-code -- "evaluation/datasets/exam_series_${stage}.json"
done
python -m tools.series_live "$d" "$prior" "$r"
git diff --exit-code -- evaluation/datasets/exam_live_series564.json
```

서버에서 아래 검사를 실행하면 기존 체크아웃을 변경하지 않고 임시 작업 공간에서 공통 증거 검사와 시험 회귀 테스트를 진행한다. NumPy·PyTorch가 없는 환경에서는 관련 테스트를 생략한다. 성공 시 마지막에 `PASS series`와 커밋 해시가 나온다.

```bash
(
  set -eo pipefail
  git fetch origin feature/hearsay-review-pilot
  rev=$(git rev-parse FETCH_HEAD)
  git show "$rev:tools/test_series.sh" | bash -s -- "$rev"
)
```
