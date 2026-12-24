# 증거동의·탄핵증거 검토

피고인 한 명에 대해 자료 한 건 또는 분리 가능한 한 부분을 한 가지 목적으로 사용하는 경우를 검토한다. 검수자가 입력한 사실을 점검하는 `assess`와 기출 표현에서 쟁점을 찾는 `audit`을 구분한다. 로컬 실행에 외부 모델이나 책 원문이 필요하지 않다.

## 실행과 판독

저장소 루트에서 실행한다.

```bash
python3 -m tools.review_agreement assess examples/legal_reasoning/agreement.json
python3 -m tools.review_agreement assess examples/legal_reasoning/impeachment.json
python3 -m tools.review_agreement assess examples/legal_reasoning/refresh.json --graph
python3 -m pytest -q tests/test_agreement.py
```

| 예시 | 결과와 의미 |
| --- | --- |
| agreement.json | 변호인이 조서의 분리 가능한 부분에 동의하고 조사 완료 후 번복했다. 법원이 자료를 진정한 것으로 인정했는지 미확인이라 needs_facts와 질문 하나가 남는다. |
| impeachment.json | 내용을 부인한 경찰 피의자신문조서다. 탄핵 범위와 절차를 확인해 impeachment_candidate로 표시한다. |
| refresh.json | 수사기관이 녹화한 진술을 원진술자에게만 재생하는 경우다. 기억 환기 요건을 확인해 refresh_candidate로 표시한다. |

같은 조서에서 사용 목적 하나가 결과를 어떻게 바꾸는지 다음 명령으로 확인할 수 있다.

```bash
python3 - <<'PY'
from dataclasses import replace
import json
from pathlib import Path
from law_rag.reasoning.agreement import Use, assess

item = Use(**json.loads(Path("examples/legal_reasoning/impeachment.json").read_text(encoding="utf-8")))
for use in (item, replace(item, used_for_facts=True), replace(item, purpose="proof", used_for_facts=True)):
    print(use.purpose, use.used_for_facts, assess(use).route)
PY
```

차례로 impeachment_candidate, proof_use_review, outside_consent가 나온다. 탄핵 명목으로 범죄사실이나 간접사실을 인정하려 하면 본증 검토로 돌린다. 동의가 없으면 제318조 경로만 중단한다. [전문법칙 도구](HEARSAY_REVIEW.md)에서 별도의 증거능력 근거를 확인할 수 있다.

`--graph`는 LegalReasoningSchema에 요건·사실·보충 질문·근거를 기록한다. 후보는 해당 경로의 검토 조건이 갖춰졌다는 뜻이다. route_not_met은 그 경로의 조건 중 하나 이상이 충족되지 않았다는 뜻이다. 모든 결과에서 review_required는 true, admissibility는 null이다.

## 공통 입력

- `as_of`는 법 적용 기준일이다. 형사소송법 제22009호 시행일인 2026-10-02부터 검토일 2026-12-24까지로 한정한다. 누락되거나 범위 밖이면 date_review로 보류한다. 다른 단원의 기존 검토일은 유지한다. 부칙과 사건별 적용 시점은 별도로 확인한다.
- `material`은 진술 기재 서류(document), 비진술 물건(object), 구두 진술(oral), 수사기관의 진술 영상녹화물(interview_video) 중 하나다. 일반 CCTV나 사인 촬영 영상은 이 영상녹화물 예시에 포함하지 않는다.
- `lawful`은 수집 적법성과 독립된 사용 금지 사유가 없음을 확인한 결과다. 비진술 물건을 제외하면 `voluntary`로 진술의 임의성도 확인한다. false이면 [위법수집](EXCLUSION_REVIEW.md) 또는 [진술 임의성](CONFESSION_REVIEW.md) 검토로 보낸다. 다른 도구가 판단한 내용을 자동으로 가져오지 않는다.
- `record_issue`의 기본값은 general이다. 경찰 피의자신문조서의 내용 부인(police_denial)과 공판 증언 후 검사의 일방적 번복 유도 문제(post_testimony_reversal)를 분리한다. 후자는 별도 절차 검토에 맡긴다.
- 불리언은 true, false, null(미확인)을 구분한다. 확인되지 않은 사실은 생략하거나 null로 준다. 분류값은 unknown을 사용한다.

## 본증으로 사용할 때

`purpose=proof`로 지정하고 `consent` 객체에 아래 값을 넣는다.

| mode | 검토할 사실 |
| --- | --- |
| direct, counsel | 당사자 직접 동의와 변호인 동의를 구분한다. communicated_to_court는 법원에 한 의사표시다. counsel에서는 피고인의 명시적 반대와 즉시 이의가 모두 없을 때만 no_conflict가 true다. |
| other_accused, none | 다른 피고인의 동의만 있거나 동의가 없다. 대상 피고인의 동의로 확장하지 않는다. |
| implied | 묵시적 동의는 당시 고지와 진술의 전체 맥락을 사람이 검토한다. |
| absence | 피고인 불출석(accused_absent), 출정 없는 조사가 허용되는 사유(absence_permitted), 대리인과 변호인 모두 불출석(unrepresented_at_hearing)을 확인한다. 무단퇴정 판례를 퇴정명령에 자동 적용하지 않는다. |
| simplified | 간이공판절차 결정(simplified_order), 제318조의3에 열거된 증거(covered_by_special_rule), 검사·피고인·변호인의 이의 없음(no_objection)을 확인한다. |

간이공판절차 특례 외에는 검사 측 동의(prosecutor_agrees)를 확인한다. 법원의 진정성 인정(authentic)은 별개다. scope는 전체(whole), 동의한 분리 부분(separate_part), 범위 밖(outside), 불분명(ambiguous)으로 구분한다. 직접·변호인 동의의 withdrawal은 철회 없음(none), 해당 증거조사 완료 전(before_completion), 완료 후(after_completion)로 나눈다. 착오나 강박에 따른 의사표시 취소는 별도 심사가 필요하다.

## 탄핵 또는 기억 환기에 사용할 때

두 경우 모두 `used_for_facts=false`로 사실 인정에 전용하지 않음을 확인한다. `at_hearing`은 공판준비 또는 공판기일의 진술인지 표시한다.

- `purpose=impeachment`에서는 제312~316조의 제한만 문제 되는지(hearsay_defect_only), 자료와 대상 진술 양쪽의 해당 부분이 특정됐는지(portions_identified), 사전 반박 기회(opportunity_to_respond), 법정에서의 실질적 조사(examined)를 확인한다. 비진술 물건과 진술 영상녹화물은 이 경로에서 제외한다. 자기모순 진술 이외의 허용 범위와 개별 사안의 절차상 예외는 검수자가 판단한다.
- `purpose=refresh`에서는 기억이 불명확한 사항(memory_unclear), 환기 필요성(refresh_needed), 검사의 재생 신청(prosecutor_requested), 해당 원진술자에게만 시청시키는지(original_speaker_only)를 확인한다. 영상의 동의에 의한 본증 사용, 특별법, 조서의 실질적 진정성립 증명 등은 자동 판정하지 않는다.

## Legal Choices 검증

두 저장소가 같은 상위 폴더에 있고 기출 데이터가 준비된 경우다.

```bash
(
  set -e
  workdir=$(mktemp -d)
  trap 'rm -f "$workdir/questions.jsonl" "$workdir/concepts.jsonl"; rmdir "$workdir"' EXIT
  (cd ../Legal_Choices && bash run.sh export-lr) > "$workdir/questions.jsonl"
  (cd ../Legal_Choices && bash run.sh export-concepts) > "$workdir/concepts.jsonl"
  python3 -m tools.review_agreement audit "$workdir/questions.jsonl" "$workdir/concepts.jsonl" \
    --pilot evaluation/datasets/agreement_review_pilot.json --summary
)
```

형사소송법에서 primary와 ready가 참이고 concept_id가 agreement인 문항만 연결한다. 다른 배포본이면 `--pilot`과 경로를 뺀다. 선지별 질문을 보려면 `--summary`를 뺀다. mpm-15168062-20260928에서 2011·2013·2019·2020·2022년 5문항 20개 선지의 잠정 주 쟁점이 모두 후보에 포함됐다. 같은 표본에서 규칙을 개발했다. 추가 후보의 오탐, 독립 표본 성능, 정답 정확도는 평가하지 않았다. 전부 법 적용 기준일이 없어 시점 검토가 필요하다.

## 근거 자료

- 형사소송법 [제318조](https://www.law.go.kr/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1033904965), [제318조의2](https://www.law.go.kr/lsLinkCommonInfo.do?lsJoLnkSeq=1008707315), [제318조의3](https://www.law.go.kr/lsLinkCommonInfo.do?chrClsCd=010202&lsJoLnkSeq=1029104737), [형사소송규칙 제134조의5](https://www.law.go.kr/법령/형사소송규칙/제134조의5)
- [99도2029](https://www.law.go.kr/LSW/precInfoP.do?evtNo=99도2029), [2004도4428](https://www.law.go.kr/LSW/precInfoP.do?evtNo=2004도4428), [89도2366](https://www.law.go.kr/LSW/precInfoP.do?precSeq=106323)에서 동의 주체와 번복 시점을 확인했다.
- [84도1552](https://www.law.go.kr/LSW/precInfoP.do?precSeq=99789), [90도1303](https://www.law.go.kr/precInfoP.do?precSeq=107139), [91도865](https://www.law.go.kr/LSW/precInfoP.do?evtNo=91도865)에서 피고인별 효력, 부분 동의와 무단퇴정 사안을 확인했다.
- [2005도2617](https://www.law.go.kr/LSW/precInfoP.do?evtNo=2005도2617), [2013도12507](https://law.go.kr/LSW/precInfoP.do?precSeq=230237), [2011도5459](https://www.law.go.kr/LSW/precInfoP.do?precSeq=168624)에서 탄핵자료의 조사와 사용 한계를 확인했다.
- [94도1159](https://www.law.go.kr/LSW/precInfoP.do?precSeq=111082)는 공소사실과 양립하기 어려운 자료의 사용을, [2012도13665](https://www.law.go.kr/precInfoP.do?precSeq=170960)는 증언을 번복시켜 작성한 조서의 유죄 입증 문제를 다룬다.
