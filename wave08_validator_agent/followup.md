# followup.md — 검증 없는 초안 반환 vs 검증→재작성 루프를 한 줄씩 확인하기

Writer가 내놓은 첫 초안을 그대로 사용자에게 반환하는 나이브 버전과, Validator가 초안을
심사해 불합격이면 피드백과 함께 재작성을 시키는 개선 버전을 직접 실행해 비교한다. 같은
Writer(같은 첫 초안)에서 출발하는데도, 검증 루프의 유무에 따라 최종 응답의 품질이
갈리는 것을 눈으로 확인한다.

## 필요한 파일

| 파일 | 역할 | 어느 단계에서 쓰이나 |
|---|---|---|
| `mock_writer.py` | 첫 시도에는 저품질 초안("다운되면 재시작하세요.")을, 피드백을 받으면 구체적 절차가 담긴 초안을 내놓는 결정론적 Writer | 1~2단계 (간접) |
| `mock_validator.py` | "최소 30자 + 절차의 구체성" 기준으로 합격/불합격과 피드백을 돌려주는 결정론적 Validator | 2단계 (간접) |
| `naive_no_validation.py` | Writer의 첫 초안을 검증 없이 그대로 최종 응답으로 반환 | 1단계 |
| `improved_validated.py` | 작성 → 검증 → (불합격 시 피드백 반영 재작성) 루프를 돌려 합격한 응답만 반환 | 2단계 |

추가로 필요한 것: Python 3, `uv`. 표준 라이브러리만 사용하므로 `uv venv`로 만든
가상환경에 별도 패키지를 설치할 필요는 없다 — 실행 환경만 프로젝트별로 격리해서 쓴다.

## 무엇을 확인해야 하는가

| 대상 | 정상 패턴 |
|---|---|
| 나이브 | 12자짜리 저품질 초안이 **그대로 최종 응답**으로 나감 (`validation_attempts=0`) |
| 개선 | 같은 초안이 **불합격 판정 + 구체적 피드백**을 받고, 재작성된 2차 초안이 합격해 반환됨 (`writing_attempts=2, validation_attempts=2`) |

> Writer/Validator 모두 결정론적 mock이라 출력은 실행할 때마다 동일하다. 두 버전의 첫
> 초안이 같은 문장이라는 점이 비교의 출발선이다.

## 전체 흐름 시퀀스 다이어그램

0~2단계를 직접 치기 전에, 이 문서의 두 흐름 — **나이브**(1단계: 검증 없이 반환)와
**개선**(2단계: 검증 → 재작성 루프) — 을 고수준 다이어그램으로 먼저 조망한다.

<a id="naive-high"></a>

### 나이브 (검증 없이 반환, 1단계) — 고수준

```mermaid
sequenceDiagram
    participant U as 학습자 (터미널)
    participant N as naive_no_validation.py
    participant W as mock_writer (Writer)

    U->>N: ① 나이브 버전 스크립트 실행
    N->>W: ② Writer에게 초안 작성 요청
    W-->>N: ③ 저품질 초안 반환 ("다운되면 재시작하세요.", 12자)
    N-->>U: ④ 검증 없이 그대로 최종 응답으로 반환 (validation_attempts=0)
    Note over U: ⑤ 아무도 품질을 심사하지 않음 — 저품질 응답이 그대로 나감
```

| 번호 | 제목 | 내용 | 수행 주체 | 결과물/효과 | 기타 |
|---|---|---|---|---|---|
| ① | 스크립트 실행 | 나이브 버전 실행 | 학습자 | naive_no_validation 로직 진입 | 1단계 |
| ② | 초안 요청 | Writer에게 첫 초안 작성을 요청 | naive_no_validation.py | mock_writer 호출 | |
| ③ | 저품질 초안 반환 | 12자짜리 짧은 초안을 반환 | mock_writer.py | "다운되면 재시작하세요." | 이후 검증 없음 |
| ④ | 무검증 반환 | 받은 초안을 그대로 최종 응답으로 사용 | naive_no_validation.py | `validation_attempts=0` | 품질 심사 단계 자체가 없음 |
| ⑤ | 결과 확인 | 저품질 응답이 그대로 나간 것을 확인 | 학습자 | 무검증 반환의 증거 | 최종 비교표 1행 |

<a id="improved-high"></a>

### 개선 (검증 → 재작성 루프, 2단계) — 고수준

```mermaid
sequenceDiagram
    participant U as 학습자 (터미널)
    participant I as improved_validated.py
    participant W as mock_writer (Writer)
    participant V as mock_validator (Validator)

    U->>I: ① 개선 버전 스크립트 실행
    I->>W: ② 작성 시도 #1 — 초안 작성 요청
    W-->>I: ③ 같은 저품질 초안 반환 ("다운되면 재시작하세요.")
    I->>V: ④ 1차 초안을 Validator에 전달
    V-->>I: ⑤ 불합격 판정 + 구체적 피드백 (최소 30자 필요 등)
    I->>W: ⑥ 피드백을 반영해 작성 시도 #2 요청
    W-->>I: ⑦ 구체적 절차가 담긴 2차 초안 반환
    I->>V: ⑧ 2차 초안을 다시 검증
    V-->>I: ⑨ 합격 판정
    I-->>U: ⑩ 합격한 2차 초안을 최종 응답으로 반환 (writing_attempts=2, validation_attempts=2)
    Note over U: ⑪ 같은 1차 초안에서 출발했지만 검증 루프 덕분에 최종 품질이 달라짐
```

| 번호 | 제목 | 내용 | 수행 주체 | 결과물/효과 | 기타 |
|---|---|---|---|---|---|
| ① | 스크립트 실행 | 개선 버전 실행 | 학습자 | improved_validated 로직 진입 | 2단계 |
| ② | 작성 시도 #1 | Writer에게 첫 초안 작성 요청 | improved_validated.py | mock_writer 호출 | 나이브 ②와 동일한 요청 |
| ③ | 1차 초안 반환 | 나이브와 동일한 저품질 초안 반환 | mock_writer.py | "다운되면 재시작하세요." | 두 버전의 출발선이 같음 |
| ④ | 검증 요청 | 1차 초안을 Validator에 전달 | improved_validated.py | mock_validator 호출 | 나이브에는 없는 단계 |
| ⑤ | 불합격 판정 | 글자 수 부족 등 구체적 피드백과 함께 불합격 | mock_validator.py | "최소 30자 필요" 등 피드백 | |
| ⑥ | 작성 시도 #2 | 피드백을 반영해 재작성 요청 | improved_validated.py | mock_writer 재호출 | |
| ⑦ | 2차 초안 반환 | 구체적 절차가 담긴 개선된 초안 반환 | mock_writer.py | 단계별 절차 포함 응답 | |
| ⑧ | 재검증 요청 | 2차 초안을 다시 Validator에 전달 | improved_validated.py | mock_validator 재호출 | |
| ⑨ | 합격 판정 | 기준을 충족해 합격 | mock_validator.py | 합격 판정 | |
| ⑩ | 최종 응답 반환 | 합격한 2차 초안을 최종 응답으로 사용 | improved_validated.py | `writing_attempts=2, validation_attempts=2` | |
| ⑪ | 결과 확인 | 같은 출발선에서 최종 품질이 갈림을 확인 | 학습자 | 검증 루프의 증거 | 최종 비교표 2·3행 |

### 두 흐름을 겹쳐 읽으면 드러나는 차이

두 흐름 모두 ①스크립트 실행 → ②③같은 Writer 호출로 시작해 똑같은 저품질 1차 초안
("다운되면 재시작하세요.")을 받는다(나이브 ③/개선 ③). 갈라지는 지점은 그 초안을 받은
**다음**이다 — 나이브는 검증 단계 자체 없이 ④에서 바로 반환하지만, 개선은 ④~⑨에서
Validator를 거쳐 불합격 → 재작성 → 합격의 루프를 돈 뒤에야 ⑩에서 반환한다. 그 결과
똑같은 1차 초안에서 출발했는데도 나이브의 최종 응답은 12자 그대로이고, 개선의 최종
응답은 구체적 절차가 담긴 문장으로 바뀐다.

## 0단계 — 이동 및 준비

```bash
cd wave08_validator_agent
uv venv .venv
source .venv/bin/activate
python3 --version
```

이 실습은 표준 라이브러리만 사용하므로 `uv venv`로 만든 가상환경에 별도 패키지를
설치할 필요는 없다 — 실행 환경을 프로젝트마다 격리해두는 절차만 거친다.

**실행 결과 예시**:

```
Using CPython 3.14.6
Creating virtual environment at: .venv
Activate with: source .venv/bin/activate
Python 3.14.6
```

## 1단계 — 나이브: 검증 없이 첫 초안을 그대로 반환

```bash
python3 naive_no_validation.py
```

**실행 결과 예시**:

```
[최종 응답]
다운되면 재시작하세요.

(글자 수: 12자)
writing_attempts=1, validation_attempts=0
```

"DB 다운 대응 절차"를 물었는데 12자짜리 한 줄이 최종 응답으로 나갔다 —
`validation_attempts=0`, 아무도 이 응답의 품질을 심사하지 않았다.

![검증 없이 12자짜리 저품질 초안이 validation_attempts=0인 채로 최종 응답으로 반환되는 터미널 실행 화면](image_followup/follow_01_naive_no_validation.png)

## 2단계 — 개선: 검증 → 피드백 반영 재작성 루프

같은 Writer를 이번에는 Validator 루프 안에서 돌린다.

```bash
python3 improved_validated.py
```

**실행 결과 예시**:

```
  [작성 시도 #1] draft: '다운되면 재시작하세요.'
  [검증 시도 #1] 판정: 불합격 (응답이 너무 짧습니다(12자, 최소 30자 필요). 절차를 단계별로 구체적으로 설명해 주세요.)
  [작성 시도 #2] draft: '데이터베이스 다운 시 대응 절차: 1) 모니터링 알람으로 장애를 즉시 인지하고, 2) 장애 원인을 확인한 뒤 failover 노드로 전환하며, 3) 원인 분석 후 재발 방지 대책을 문서화합니다.'
  [검증 시도 #2] 판정: 합격

[최종 응답]
데이터베이스 다운 시 대응 절차: 1) 모니터링 알람으로 장애를 즉시 인지하고, 2) 장애 원인을 확인한 뒤 failover 노드로 전환하며, 3) 원인 분석 후 재발 방지 대책을 문서화합니다.

writing_attempts=2, validation_attempts=2
```

첫 초안은 1단계와 **같은 문장**이었다. 차이는 그다음이다 — Validator가 불합격 판정과
함께 "왜 부족한지(12자, 최소 30자)·어떻게 고칠지(단계별 절차)"를 피드백으로 돌려줬고,
Writer가 그걸 반영한 2차 초안이 합격한 뒤에야 최종 응답으로 나갔다.

![같은 저품질 초안이 검증 루프에서 불합격 판정과 피드백을 받고, 재작성된 2차 초안이 합격해 최종 응답으로 반환되는 터미널 실행 화면](image_followup/follow_02_improved_validated.png)

## 최종 비교표

| 항목 | 이번 실행에서 캡처된 값 | 당신의 실행 결과 | 판정 기준 |
|---|---|---|---|
| 1단계 나이브 — 최종 응답 글자 수 / 검증 횟수 | 12자 / 0회 | | 저품질 초안이 무검증 통과하면 문제 재현 (❌) |
| 2단계 개선 — `writing_attempts` / `validation_attempts` | 2 / 2 | | 불합격 → 재작성 → 합격 루프가 돌면 ✅ |
| 두 버전의 1차 초안 | 동일 ("다운되면 재시작하세요.") | | 출발선이 같아야 차이가 검증 루프 때문임이 증명됨 |
