# 형사소송법 기출 정답 평가

18단계에서는 [쟁점 검출](INTEGRATED_EVIDENCE.md), 선지 판단, 문항 선택, 정답표 대조를 분리한다. 결과는 검토용이며 학습 기록이나 원본 정답을 바꾸지 않는다. 서버의 공개 응답과도 분리한다.

## 2026년 12월 25일 평가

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

Bash와 Python 3.10 이상을 사용한다. 인접한 Legal Choices 저장소에 기본 DB가 필요하다. 첫 설치 때만 해당 저장소에서 `bash run.sh init`을 실행한다. 이후 Legal Reasoning 저장소에서 실행한다.

```bash
bash tools/test_choices_evaluation.sh ../Legal_Choices
```

기본 DB에서 쟁점 및 정답 평가 기준과 일치하면 다음 내용이 표시된다. 원격 서버의 격리 테스트는 모의 DB를 이용하므로 이 절차를 대신하지 않는다.

```text
rules correct/answered/total 11 11 320
assisted correct/answered/total 45 45 320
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
