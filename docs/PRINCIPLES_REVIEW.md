# 형사소송법 기본원칙과 증명 검토

한 사건에서 한 증거를 어떤 사실에 사용할지 정하고, 검수자가 확인한 사실만 입력한다. 결과는 검토 질문과 근거 후보를 제공한다. 유무죄, 증거능력, 기출 정답은 확정하지 않는다.

## 재현

```bash
python3 -m tools.review_integrated_evidence assess examples/legal_reasoning/circumstantial.json --graph
python3 -m tools.review_integrated_evidence assess examples/legal_reasoning/silence_review.json
python3 -m pytest -q tests/test_principles.py
```

첫 사례의 마지막 세 단계는 자백 보강, 증명 기준, 증명력이다. `statement.support`를 빈 배열로 바꾸면 보강 문제로 뒤의 두 단계가 보류된다. 둘째 사례에서는 피의자신문 때 고지를 누락한 사실을 전달한다. 자백의 임의성만으로 후속 검토를 진행하지 않는다.

## 입력과 연결

최상위 `principles`에 아래 검토 대상을 한 개 이상 넣는다. 단계별 빈 객체는 질문을 열고, 생략한 단계는 검토하지 않는다. 확인값은 true, false, null 중 하나이며 모르면 생략하거나 null로 둔다. 분류값은 문자열이며 미확인이면 생략한다. 선택한 경로와 무관한 필드나 충돌하는 사실은 거부한다. 단독 기준일은 2026-10-02~2026-12-25이고, 결합하면 모든 모듈의 기준일 범위가 겹쳐야 한다.

| 키 | 분기와 확인값 |
| --- | --- |
| presumption | 확정 여부 final, 유죄를 전제하지 않았는지 no_prejudgment, 별도 제한 restriction이 있으면 basis와 proportionate. 확정 범위는 별도 검토한다. |
| fairness | issue가 speed면 delay_reviewed, structure면 separation과 initiative, due면 lawful_process를 묻는다. 각각 defense를 점검한다. scope는 적용범위·경과규정 검토로 보류한다. |
| publicity | mode가 hearing이면 open과 비공개 시 ground·decision, judgment면 open, victim이면 application·protection·decision, filming이면 permission·consent와 부동의 시 public_interest, juvenile이면 closed. removal은 trial.witness의 necessity·restored·cross와 대조한다. |
| silence | role이 suspect면 interview의 suspect·silence·no_disadvantage·use_warning·assistance·rights_recorded, accused면 trial.hearing.silence를 가져온다. 두 경로 모두 no_inference를 별도로 확인한다. external은 testimonial·incriminating 확인 후 개별법 검토로 보류한다. |
| surrender | recipient가 authority면 voluntary·offense·submission, victim이면 against_will·admission을 묻는다. 자수·자복과 자백의 증거 사용은 각각 입력한다. |
| property | authority는 court, police, prosecutor 중 하나다. 같은 압수의 취득 과정은 search에 별도로 입력한다. 처분별 확인값은 아래 표와 같다. |
| proof | fact가 crime이면 strict·burden·standard를 확인한다. procedure, sentencing, confiscation은 특별 규정과 구성요건의 중첩을 확인할 때까지 보류한다. |
| weight | kind는 direct, indirect, mixed 중 하나다. rational로 논리·경험칙 준수 여부를 확인한다. 간접증거가 있으면 consistent와 alternatives도 확인한다. |

### 압수 후 처분

| action | 확인값 |
| --- | --- |
| preserve | protected로 보관 방법과 손상 방지 조치를 확인한다. |
| discard | danger가 거짓이면 prohibited·storage·consent를 확인한다. |
| sale | confiscation이 거짓이면 unreachable을 확인한다. storage·proceeds로 매각 사유와 대가 보관을 점검한다. |
| stolen | clear로 피해자에게 돌려줄 근거가 명백한지 확인한다. |
| return, temporary | 법원 환부는 unnecessary, 법원 가환부는 evidence 및 ongoing을 확인한다. 계속 사용 특례면 prompt, 일반 청구면 request를 확인한다. 수사기관은 request·eligible·refused를 확인하고 거부 시 대응 법원에 대한 청구를 검토한다. |

경찰 처분은 consulted·followed로 검사 의견 청취와 이행 여부를 확인한다. 매각·장물 환부와 법원의 환부·가환부는 notice를 확인한다. 검사의 환부·가환부 외 처분은 권한과 경과규정을 별도로 검토한다.

## 결과 해석

- `criteria_review`는 입력한 점검 항목에 보류 사유가 없다는 뜻이다. 누락·위험은 `follow_up`과 `risks`에서 확인한다.
- 앞선 검토가 남거나 탄핵·기억 환기 등 용도가 제한된 경우 본증 검토를 보류한다. `deferred`여도 입력한 점검값은 보존한다. 선행 모듈을 생략했다면 그 요건을 확인했다는 의미가 없다.
- [공개심리](../examples/legal_reasoning/public_trial.json), [환부 거부](../examples/legal_reasoning/property_return.json), [자발성 미충족](../examples/legal_reasoning/surrender.json) 예시로 추가 질문과 보류 사유를 확인한다.
- [기출 감사](INTEGRATED_EVIDENCE.md#legal-choices-전체-점검)는 기본원칙·증명·진술거부권을 각각 principle, proof, silence로 분류한다. 자수 선지는 기존 complaint, 압수물 처리는 search에서 찾는다. 미분류 문항 수와 미분류 선지·지문 수를 따로 기록한다.

## 근거

[형사소송법](https://www.law.go.kr/LSW/lsInfoP.do?lsiSeq=290189) 제130~135조, 제218조의2·제219조, 제237조·제240조, 제244조의3, 제275조의2, 제283조의2, 제294조의3, 제295조·제297조, 제307~310조, 제325조 등 관련 조문을 사용한다. 외부 근거는 [대한민국헌법](https://www.law.go.kr/법령/대한민국헌법), [법원조직법](https://www.law.go.kr/법령/법원조직법), [법정 방청 및 촬영 등에 관한 규칙](https://www.law.go.kr/법령/법정방청및촬영등에관한규칙), [소년법 제24조](https://www.law.go.kr/법령/소년법/제24조), [형법 제52조](https://www.law.go.kr/법령/형법/제52조)에서 구분한다.

- 대법원 [94모51](https://www.law.go.kr/precInfoP.do?evtNo=94모51)과 [2003도3133](https://www.law.go.kr/precInfoP.do?evtNo=2003도3133)의 환부의무와 자발적 신고 쟁점
- 대법원 [2012도8641](https://www.law.go.kr/LSW/precInfoP.do?precSeq=170703)과 [2010도14262](https://www.law.go.kr/precInfoP.do?evtNo=2010도14262)의 증명책임과 간접증거 평가
