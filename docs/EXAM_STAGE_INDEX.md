# 형사소송법 1~630단계 구현 색인

[감사 결과](EXAM_ARCHITECTURE_AUDIT.md) · 630단계 기준 커밋 이력 616건. 1~7은 8단계 직전 기능 커밋 순서로 복원했다. 8단계 구간에 검증 절차 정비도 포함한다. 단계는 작업 순서이며 독립 기능 수와 다르다. 구간 링크에서 코드·테스트·측정 기록을 확인할 수 있다.

마지막 열은 구간 양 끝의 차이에서 확인한 reasoning 직속 Python 파일 중 630 공개 평가에서 이름 있는 함수 실행이 관측된 파일 수와 변경 파일 수다. 같은 파일은 여러 구간에 나타날 수 있다. 상수나 규칙 데이터 사용, 해당 시점 코드의 효과를 뜻하지 않는다.

|단계|기능 및 기록|커밋 수|관측 / 변경 파일|
|---|---|---:|---:|
|[1](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/3d56990ae855...17b5ef198b22)|전문법칙 입증구조|1|0 / 2|
|[2](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/17b5ef198b22...67fe41799321)|문서별 증거능력|1|0 / 3|
|[3](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/67fe41799321...309b30a34ed3)|위법수집 및 파생증거|1|0 / 6|
|[4](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/309b30a34ed3...e973083bd10c)|자백 임의성과 보강|1|0 / 2|
|[5](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/e973083bd10c...aea6ae7fa3d4)|증거동의·탄핵·기억환기|1|0 / 4|
|[6](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/aea6ae7fa3d4...640674e70f5b)|압수수색|1|0 / 4|
|[7](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/640674e70f5b...53a1cb720ba5)|통합 증거 검토와 쟁점 분석|1|0 / 3|
|[8](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/53a1cb720ba5...df8289eddf36)|체포·구속·피의자신문|2|0 / 8|
|[9](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/df8289eddf36...26516615026f)|수사 개시·임의수사|1|0 / 5|
|[10](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/26516615026f...49d61933a9f3)|고소·고발·공소제기|1|0 / 4|
|[11](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/49d61933a9f3...0e85eb4ccb86)|공소시효·공소기각·면소|1|0 / 5|
|[12](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/0e85eb4ccb86...3ebd28f4458b)|공판준비와 방어권|1|0 / 4|
|[13](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/3ebd28f4458b...7845db079906)|상소·불이익변경|1|0 / 4|
|[14](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/7845db079906...9883fbdab403)|재심·특별절차|1|0 / 8|
|[15](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/9883fbdab403...2645c4bdd518)|관할·제척·기피|1|0 / 6|
|[16](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/2645c4bdd518...50b84e3bff35)|송달·기간·소송비용|1|0 / 5|
|[17](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/50b84e3bff35...e00992ecdc14)|기본원칙·증명|1|0 / 7|
|[18](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/e00992ecdc14...1053a1877ed8)|기출 예측 고정과 평가|1|1 / 4|
|[19–23](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/1053a1877ed8...31538f2429e6)|[명제 추출·지식 연결·검색·전이 평가](EXAM_EVALUATION.md)|5|1 / 15|
|[24–30](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/31538f2429e6...84aedbbf3a20)|[함의·사례·언어모델 구조화와 근거 대조](EXAM_EVALUATION.md)|7|1 / 21|
|[31–38](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/84aedbbf3a20...fb3b48f42c3f)|[판례 색인·출처 연결·개별 쟁점 검토](EXAM_EVALUATION.md)|8|1 / 8|
|[39–44](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/fb3b48f42c3f...edfafb871c9a)|[선택지 제약·구속·공판·조합 검증](EXAM_EVALUATION.md)|6|2 / 7|
|[45–50](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/edfafb871c9a...174775d76541)|[외부 시험 평가](EXAM_TRANSFER.md)|6|0 / 2|
|[51–65](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/174775d76541...9ca049b434dd)|[자동 평가](EXAM_AUTONOMOUS.md)|15|2 / 4|
|[66–85](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/9ca049b434dd...30f1881ab697)|[로컬 LLM 실험](EXAM_LIVE.md)|20|0 / 4|
|[86–90](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/30f1881ab697...058b58498439)|[모델 비교와 자동 선택](EXAM_COMPARISON.md)|5|0 / 6|
|[91–97](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/058b58498439...c0e63121024b)|[근거 검색과 새 시험 평가](EXAM_RETRIEVAL.md)|9|1 / 5|
|[98–104](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/c0e63121024b...3c40d309a434)|[검색과 재정렬](EXAM_HYBRID.md)|8|0 / 7|
|[105–115](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/3c40d309a434...e333244540b4)|[명제 판단과 조합형 평가](EXAM_REASONING.md)|16|2 / 8|
|[116–123](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/e333244540b4...78cb6e42a002)|[근거 대조와 구성별 기여도 평가](EXAM_CONTRIBUTION.md)|11|0 / 6|
|[124–131](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/78cb6e42a002...1baf3924ee8a)|[사례 적용과 근거 검증](EXAM_APPLICATION.md)|11|1 / 9|
|[132–140](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/1baf3924ee8a...1c11d870a15f)|[근거 검증과 표현 변형 평가](EXAM_GENERALIZATION.md)|11|3 / 10|
|[141–148](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/1c11d870a15f...bb5924ac303f)|[법리 추출과 판결이유 연결 평가](EXAM_SYNTHESIS.md)|11|1 / 10|
|[149–154](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/bb5924ac303f...7a12013df482)|[근거별 모델 판단과 기출 재측정](EXAM_READINESS.md)|8|0 / 5|
|[155–162](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/7a12013df482...dbb2b6edd9f3)|[근거 판단과 사례 적용 평가](EXAM_TRANSFER162.md)|8|1 / 7|
|[163–170](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/dbb2b6edd9f3...235d9c0bb97d)|[근거 검토와 전 명제 평가](EXAM_AUTHORITIES.md)|7|1 / 6|
|[171–175](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/235d9c0bb97d...a4ceae42c605)|[명제별 근거 검증](EXAM_PROOF175.md)|8|0 / 5|
|[176–177](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/a4ceae42c605...5f0a595ef48c)|[규칙 의존도와 단일 명제 실험](EXAM_ISOLATION177.md)|5|0 / 3|
|[178–181](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/5f0a595ef48c...d9198d992407)|[응답 편향과 독립 반증 검증](EXAM_REBUTTAL181.md)|7|0 / 4|
|[182–186](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/d9198d992407...373809e28b12)|[독립 명제 구조화와 근거 기반 규칙 등록](EXAM_RULES186.md)|6|0 / 5|
|[187–190](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/373809e28b12...d0c366116ec1)|[명제별 증명 통합과 복합문 검증](EXAM_JOINT190.md)|7|0 / 4|
|[191–194](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/d0c366116ec1...f12c83183301)|[판례 법리와 미확정 명제 재검증](EXAM_DOCTRINE194.md)|5|2 / 5|
|[195–204](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/f12c83183301...1755b1ac5c27)|[명제별 포섭과 다단계 증명](EXAM_INFERENCE204.md)|12|0 / 9|
|[205–210](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/1755b1ac5c27...1cdbc7f0957c)|[조건문 해석과 법령 참조 검증](EXAM_LOGIC210.md)|8|1 / 7|
|[211–215](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/1cdbc7f0957c...cb71e5fb3163)|[판례의 적용 범위와 명제별 포섭 검증](EXAM_RATIO215.md)|7|0 / 4|
|[216–220](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/cb71e5fb3163...e675c51858db)|[명제와 판례의 구절별 역할 추출](EXAM_EXTRACT220.md)|7|1 / 3|
|[221–226](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/e675c51858db...f3b5e45ad270)|[명제의 구조와 근거 대조](EXAM_STRUCTURE226.md)|9|2 / 8|
|[227–232](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/f3b5e45ad270...414f449c397e)|[판례 검색과 명제별 근거 검증](EXAM_PASSAGE232.md)|7|1 / 7|
|[233–238](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/414f449c397e...56d6efaa3729)|[판례의 요건별 대조와 개발 시험 재측정](EXAM_SUBSUMPTION238.md)|7|0 / 6|
|[239–244](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/56d6efaa3729...02bc0f343aeb)|[복합 명제와 판례·법령 이력 검증](EXAM_COMPOUND244.md)|7|3 / 7|
|[245–250](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/02bc0f343aeb...148ebf3d8530)|[법리 재사용과 표현 변화 검증](EXAM_REUSE250.md)|7|0 / 4|
|[251–256](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/148ebf3d8530...0b30caddc48f)|[명제 의미 분석](EXAM_SEMANTICS256.md)|7|0 / 4|
|[257–262](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/0b30caddc48f...b069e533ce57)|[근거 연결과 사안 적용](EXAM_GROUND262.md)|7|0 / 5|
|[263–268](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/b069e533ce57...9d329ed74c85)|[사실관계 적용과 독립 재추론](EXAM_TRIAL268.md)|7|1 / 5|
|[269–274](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/9d329ed74c85...473d64657e11)|[독립 추론 통합](EXAM_INTEGRATED274.md)|7|3 / 4|
|[275–280](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/473d64657e11...d93274be2905)|[법률 규칙과 절차상 효과](EXAM_RULES280.md)|7|0 / 5|
|[281–286](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/d93274be2905...b8058c1e33d9)|[사건 비교와 증거 사용 목적](EXAM_CASES286.md)|9|0 / 6|
|[287–292](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/b8058c1e33d9...0b89ee70b511)|[규칙 의존도와 명제별 증명](EXAM_TRANSFER292.md)|8|0 / 6|
|[293–298](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/0b89ee70b511...1fa7c6dd7443)|[판결 이유에서 법리 추출과 독립 명제 검증](EXAM_AUTO298.md)|7|1 / 5|
|[299–304](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/1fa7c6dd7443...7a5ccca4c5e1)|[판결 이유와 요지의 대응 검증](EXAM_ALIGN304.md)|7|1 / 6|
|[305–310](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/7a5ccca4c5e1...bf8b3622b5bc)|[판결 이유의 조문 인용과 적용시점 검증](EXAM_CITE310.md)|7|0 / 6|
|[311–316](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/bf8b3622b5bc...bb73c353f676)|[판결 이유 분석과 조문 추천 실험](EXAM_PROPOSE316.md)|8|0 / 7|
|[317–322](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/bb73c353f676...7cb2124a320b)|[법률 문장 구조와 독립 증명](EXAM_SYNTAX322.md)|8|5 / 6|
|[323–328](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/7cb2124a320b...36148d1d958f)|[법령 연혁 보강과 명제별 근거 대조](EXAM_BRIDGE328.md)|10|2 / 5|
|[329–334](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/36148d1d958f...66a56b06ff66)|[독립 검색과 복수 근거 대조](EXAM_LINK334.md)|8|1 / 5|
|[335–338](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/66a56b06ff66...c309c5ff1c1b)|[근거 문단 대조와 복합 명제 검증](EXAM_SCOPE338.md)|6|2 / 5|
|[339–344](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/c309c5ff1c1b...325a34efa910)|[판결·조문 연결과 독립 증명](EXAM_JOIN344.md)|8|0 / 6|
|[345–348](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/325a34efa910...fc76f4699611)|[판결이유 검색과 명제별 반증 검사](EXAM_SPAN348.md)|6|0 / 6|
|[349–354](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/fc76f4699611...3f6339a18c1f)|[외부 시험 전이와 독립 명제 검증](EXAM_TRIAL354.md)|7|0 / 2|
|[355–360](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/3f6339a18c1f...de399afc6a3b)|[연도별 통합 추론과 문항 해석](EXAM_PORT360.md)|8|2 / 3|
|[361–366](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/de399afc6a3b...27650b5704da)|[미확정 명제의 검색과 근거 대조](EXAM_MATCH366.md)|7|4 / 4|
|[367–372](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/27650b5704da...959625623925)|[검색 후보와 해석 실패의 구분](EXAM_ROUTE372.md)|7|1 / 6|
|[373–378](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/959625623925...66553f594d73)|[조건의 범위와 원자명제별 근거 검증](EXAM_ATOM378.md)|7|0 / 7|
|[379–384](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/66553f594d73...f44ac62497fa)|[문장 구조 분석과 독립 근거 대조](EXAM_DEP384.md)|7|0 / 6|
|[385–390](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/f44ac62497fa...b866a8d6f226)|[검색 후보와 근거 인정의 분리](EXAM_GAP390.md)|7|0 / 5|
|[391–396](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/b866a8d6f226...238b8b690c91)|[판결 이유 분리와 인용 조문 검증](EXAM_RATIO396.md)|7|0 / 5|
|[397–402](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/238b8b690c91...436f073385da)|[인용 범위와 법리의 시점 검증](EXAM_LINK402.md)|7|0 / 5|
|[403–408](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/436f073385da...16fe80fa7c46)|[미확정 명제 전체 진단과 복합 명제 대조](EXAM_GEN408.md)|7|0 / 5|
|[409–414](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/16fe80fa7c46...752ce1b48066)|[행위자·대상 복원과 조건의 방향 검증](EXAM_ROLE414.md)|8|0 / 5|
|[415–420](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/752ce1b48066...de9283523442)|[복합 조건과 판결의 효력 범위](EXAM_CLAUSE420.md)|7|0 / 5|
|[421–426](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/de9283523442...6f8143bf6be0)|[사례형 명제의 인물과 증거물 연결](EXAM_SCENE426.md)|7|0 / 5|
|[427–432](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/6f8143bf6be0...d007f5ca6536)|[절차별 적용 범위와 복합명제 검증](EXAM_TRACK432.md)|7|0 / 5|
|[433–438](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/d007f5ca6536...ef9ef7bac1be)|[판결 이유와 불복절차의 독립 검증](EXAM_EFFECT438.md)|7|0 / 5|
|[439–444](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/ef9ef7bac1be...9c3b6b43a985)|[복합명제 재검토와 조문 연혁 대조](EXAM_REVIEW444.md)|7|0 / 5|
|[445–450](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/9c3b6b43a985...f203ef1ba0c6)|[절차별 불복과 판결 이유, 송달, 대리의 범위](EXAM_SCOPE450.md)|7|0 / 6|
|[451–456](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/f203ef1ba0c6...3d8c0bda6ac8)|[조건의 순서와 판례 적용 범위](EXAM_GUARD456.md)|8|0 / 5|
|[457–462](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/3d8c0bda6ac8...1b8bbfc916d0)|[증명 방식과 책임 주체, 자백 보강증거](EXAM_PROOF462.md)|8|0 / 6|
|[463–468](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/1b8bbfc916d0...1662ce682f9c)|[적용 조건과 복합 결론의 독립 검증](EXAM_SPLIT468.md)|7|0 / 5|
|[469–474](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/1662ce682f9c...1b6a8ae53222)|[미확정 명제의 근거와 적용 범위](EXAM_BIND474.md)|7|0 / 5|
|[475–480](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/1b6a8ae53222...4856f245d37f)|[기판력의 기준시점과 불복 범위](EXAM_REACH480.md)|7|0 / 5|
|[481–486](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/4856f245d37f...c079548646b8)|[증명 방법과 책임, 공소장 기재와 이의 시점](EXAM_ISSUE486.md)|7|0 / 5|
|[487–492](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/c079548646b8...2438f9d0e37a)|[전제·각하·재기소·추완](EXAM_SERIES564.md)|1|1 / 2|
|[493–498](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/2438f9d0e37a...b86d76bc4013)|[성명모용·오류 정정·방어권](EXAM_SERIES564.md)|1|1 / 1|
|[499–504](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/b86d76bc4013...7a96336d3017)|[보석·상소·고지](EXAM_SERIES564.md)|1|1 / 1|
|[505–510](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/7a96336d3017...6f5bbcd093f3)|[관할·병합·치료감호](EXAM_SERIES564.md)|1|1 / 1|
|[511–516](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/6f5bbcd093f3...81512cb6ff71)|[사건 일치와 기판력](EXAM_SERIES564.md)|1|0 / 1|
|[517–522](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/81512cb6ff71...dfa475c88be0)|[체포 필요성·함정수사](EXAM_SERIES564.md)|1|1 / 1|
|[523–528](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/dfa475c88be0...cc71884f6145)|[헌법상 절차와 전문법칙](EXAM_SERIES564.md)|1|1 / 1|
|[529–534](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/cc71884f6145...76c5ee3c61af)|[갱신과 정지 사유](EXAM_SERIES564.md)|1|0 / 1|
|[535–540](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/76c5ee3c61af...5c07e9470cbc)|[공개 범위와 동의](EXAM_SERIES564.md)|1|0 / 1|
|[541–546](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/5c07e9470cbc...3df0b1b9c068)|[증거물과 사건 시점](EXAM_SERIES564.md)|1|1 / 1|
|[547–552](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/3df0b1b9c068...29a1271151d0)|[녹음과 증명 목적](EXAM_SERIES564.md)|1|1 / 1|
|[553–558](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/29a1271151d0...8ddf98fe7c98)|[국민참여재판 포기](EXAM_SERIES564.md)|1|0 / 1|
|[559–564](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/8ddf98fe7c98...723c0ffe4d77)|[검토 규칙 의존도와 6개 경로](EXAM_SERIES564.md)|1|1 / 1|
|[565–570](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/723c0ffe4d77...a883f31ad9da)|[판결이유·요지 일치 검사](EXAM_AUTO582.md)|1|1 / 1|
|[571–576](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/a883f31ad9da...6b96cfc2f3f6)|[법적 효과와 부정 변형 검사](EXAM_AUTO582.md)|1|2 / 2|
|[577–582](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/6b96cfc2f3f6...ef75806c0c3b)|[시점 제한 검색과 반대 근거](EXAM_AUTO582.md)|1|1 / 1|
|[583–588](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/ef75806c0c3b...d523803f894f)|[판결이유 직접 추출](EXAM_AUTO600.md)|1|2 / 2|
|[589–594](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/d523803f894f...6ab3b56ba336)|[병렬 술어와 반대 근거](EXAM_AUTO600.md)|1|2 / 2|
|[595–600](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/6ab3b56ba336...59e2f1f5306b)|[독립 판례 결합과 충돌](EXAM_AUTO600.md)|1|1 / 1|
|[601–606](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/59e2f1f5306b...55fc8f90cc30)|[명제 구조와 전제](EXAM_MEANING630.md)|1|3 / 3|
|[607–612](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/55fc8f90cc30...ab71b12f72df)|[누적·선택 요건](EXAM_MEANING630.md)|1|1 / 1|
|[613–618](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/ab71b12f72df...bc1bf28eca41)|[인물과 행위 연결](EXAM_MEANING630.md)|1|2 / 2|
|[619–624](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/bc1bf28eca41...4725edd2dffe)|[공개 법령 시점 복원](EXAM_MEANING630.md)|1|1 / 1|
|[625–630](https://github.com/OrientingFreeman/law-rag-qa-planner/compare/4725edd2dffe...a610e29cf546)|[조문 대조 복원 및 결합](EXAM_MEANING630.md)|1|2 / 2|
