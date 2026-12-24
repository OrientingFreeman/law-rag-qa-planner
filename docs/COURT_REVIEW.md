# 15단계 법원·관할·제척·기피·회피·소송주체

사실을 입력한 사건 한 건에서 재판할 법원, 직무에 참여할 수 있는 사람, 소송행위 주체와 후속 절차를 확인한다. 입력은 최상위 `as_of`와 `court` 안의 검토 항목 한 개 이상이다. 2026-10-02부터 2026-12-24까지의 근거를 대조했다. 이 기간을 벗어나면 기준일 검토를 요청한다. 선지의 참·거짓, 증거능력, 실제 재판 결과를 확정하지 않는다.

## 실행과 결과

저장소 루트에서 실행한다. 예시는 가상의 사건이다.

```bash
python3 -m tools.review_integrated_evidence assess examples/legal_reasoning/judge_recusal.json
python3 -m tools.review_integrated_evidence assess examples/legal_reasoning/court_priority.json --graph
python3 -m tools.review_integrated_evidence assess examples/legal_reasoning/codefendant.json
python3 -m tools.review_integrated_evidence assess examples/legal_reasoning/identity.json
python3 -m pytest -q tests/test_court.py
```

| 예시 | 확인할 결과 |
| --- | --- |
| [동일사건 경합](../examples/legal_reasoning/court_priority.json) | 후소 법원이 지정되지 않아 제328조 제3호 공소기각결정 후보가 생기고 즉시항고 단계로 연결된다. |
| [기피 기각](../examples/legal_reasoning/judge_recusal.json) | 12월 7일 신청 후 11일에 서면 소명했다. 제20조 제1항에 따른 기각결정에 즉시항고한 경우 `default_stay=no_automatic_stay`를 확인한다. |
| [공동피고인 신문](../examples/legal_reasoning/codefendant.json) | 일시 분리와 지위 이탈을 입력해도 증언거부권 고지가 빠져 두 단계에 `warned` 위험이 남는다. |
| [성명모용](../examples/legal_reasoning/identity.json) | 모용자가 기소 대상이다. 피모용자에 대한 형식적 소송계속과 모용자에게의 송달을 별도로 검토한다. |

빈 항목 `{}`으로 시작하면 `follow_up`에서 질문을 볼 수 있다. 참·거짓은 JSON 불리언으로 입력하고 모르는 사실은 생략한다. 선택한 분기에 해당하지 않는 키와 다른 단계에 모순되는 공유 사실은 거부한다. `findings`는 확인할 후보, `risks`는 부정된 요건, `holds`는 후속 검토를 보류한 이유다. 단일 사건에서 별도 불복 대상이 여럿이면 나누어 실행한다.

## 관할과 재판 형식

- `jurisdiction.power`는 ordinary, military, none 중 하나다. military는 군사법원의 재판권이 실제로 확인된 경우다. none은 재판권 자체가 없어 제327조 제1호 후보를 전달한다. 보통법원 사건의 `bench`는 single 또는 panel이다. `basis`는 ordinary, serious(제32조 제1항 제3호 단서는 excepted로 표시), assigned, joint, challenge, special이다. 법정형·특별법·재정합의 여부는 입력자가 확인한다.
- `venue`는 crime, domicile, residence, present, ship, aircraft, related, none이다. present는 기소 당시 현재지와 강제의 적법성을 확인한다. none은 피고인의 관할위반 신청 시점을 `objection`에 before, after, absent로 기록한다. 기준은 피고사건에 대한 진술이다. 제319·320조 검토만으로 공소기각 후보를 만들지 않는다.
- `joinder.relation`은 동일사건 identical, 제11조 각 호의 one_person, joint, same_place, accessory 또는 unrelated다. `courts`는 same, different_level(사물관할 상이), different_place(사물관할 동일·다른 법원)다. 동일사건은 현재 계속 중인 사건을 전제로 한다. 같은 법원에 재기소한 경우 제327조 제4호를 검토한다. 다른 법원에서는 합의부 우선, 먼저 공소를 받은 법원과 후소 지정 여부를 확인하고 심판할 수 없는 쪽에서만 제328조 제3호를 검토한다. 확정된 선행재판은 별도로 `judgment.prior`에서 검토한다.
- 관련사건은 `separately_pending`으로 병합관할과 별도 계속 후의 병합심리를 구분한다. `allocation.action`은 designation, relocation, current_place, amendment, treatment, outside다. 공소장변경은 `level`에 first 또는 appeal, `direction`에 to_panel 또는 to_single을 넣는다. 반대 방향의 이송을 추정하지 않는다.

## 공정성과 불복

- `disqualification.role`은 judge, clerk, interpreter, specialist다. `grounds`는 확인한 사실의 배열이다. 제17조 순서대로 victim, relative(전 친족 포함), legal_agent(후견감독인 포함), witness·expert·victim_agent, accused_agent·defense·assistant, investigator(검사·사법경찰관 직무), prior·summary_appeal, firm_recent, organization_recent를 받는다. 마지막 두 코드는 해당 조직과 사건의 법정 관계 및 퇴직 후 2년 미경과를 확인한 경우에 쓴다.
- warrant, preservation, summary_first, de_facto_spouse, election_request는 각각 수사단계 구속영장 발부, 기소 전 증거보전 증인신문, 약식명령 후 정식재판 제1심, 피해자와의 사실혼, 선관위원장으로서 단순 수사의뢰다. 환송 전·재심대상 판결 등은 other로 남긴다. `participated`는 제척 법관의 제1심판결 관여 사실이며 항소이유 후보와 연결한다.
- `recusal`은 신청인 actor, 사유 cause(exclusion 또는 bias), 신청 대상 법관의 seat(member, single, assigned, delegated), 접수처 target(court, judge)을 구분한다. `proof.start`는 신청일, end는 서면 소명일이고 holidays는 확인한 휴일 목록이다. 공휴일을 확인하지 않은 기간 초과는 단정하지 않는다. 소명기간과 불복기간은 각각 입력한다.
- `state`는 pending, admitted, granted, rejected, summary_rejected다. pending에서 action은 regular, urgent, pronouncement(변론종결 후 선고만 진행)다. `pause`는 소송정지 검토다. 기각 뒤에는 실제 기각 주체 issuer를 확인한다. court는 법원의 결정으로 즉시항고, presiding·assigned는 재판장·수명법관의 재판으로 준항고 경로다. 불복은 각각 `appeal.kind`의 immediate, judge를 사용한다. 기각 근거와 주체가 불분명하면 불복 유형을 확정하지 않는다.
- `avoidance`는 제18조 사유 인식, 소속법원 서면 신청과 결정 주체를 확인한다. 법원사무관등과 통역인에게는 제17조 제7호를 적용하지 않는다. 전문심리위원은 제279조의5의 참여 제한을 구분한다.

## 소송주체

- `accused.identity`는 identified, typo, impersonation, mistaken이다. 성명모용의 stage는 trial, summary, formal, final이다. 대법원 97도2215의 당시 조문과 현행 조문의 대응 및 유추적용은 수동 검토한다.
- `representation.kind`는 incapable, corporation, assistant다. 대리·대표할 사람이 없으면 suspect와 accused에서 특별대리인 선임 경로가 다르다. `counsel`은 사선 선임권자, 변호사 자격과 예외, 서면, 심급별 효력을 점검한다. 국선 선정은 `trial.defense`를 쓴다.
- `codefendant.issue`는 witness, record, defense, appeal, joinder다. witness는 관계와 절차 분리(none, temporary, lasting), 피고인 지위 이탈을 먼저 확인한다. `trial.witness`에서 선서, 자기부죄 위험과 고지 여부를 전달한다. defense는 `trial.defense`의 이해충돌 여부와 연결한다. 조서의 증거능력과 증명력은 별도 검토한다.
- `prosecutor.issue`는 function, minister, objection, legacy다. 과거 검찰청법에 관한 기출은 legacy로 분리해 당시 시행법과 부칙을 확인한다.

## 근거와 검증

[형사소송법](https://www.law.go.kr/LSW/lsInfoR.do?chrClsCd=010202&efYd=20261002&lsiSeq=290189) 제1~33조와 개별 절차 조항, [법원조직법 제32조](https://www.law.go.kr/lsLinkCommonInfo.do?lsJoLnkSeq=1032346419), [공소청법](https://www.law.go.kr/LSW/lsInfoP.do?lsiSeq=290007) 제4·5·7~9조를 참조한다. 판례는 [규칙의 근거 목록](../law_rag/reasoning/court.py)과 각 그래프에서 사건번호로 확인한다. 대법원 2024도163 전원합의체의 절차 분리 쟁점과 [2005도7601](https://law.go.kr/LSW/precInfoP.do?precSeq=126718)의 절도범·장물범 증인 지위를 구분한다.

[통합 점검 및 서버 테스트](INTEGRATED_EVIDENCE.md)에서 기출 대조 방법을 확인할 수 있다. 기출에는 다섯 모듈 court, judge, actor, accused, codef가 쟁점 후보와 확인 질문을 추가한다. 이 결과로 원문이나 정답을 수정하지 않는다.
