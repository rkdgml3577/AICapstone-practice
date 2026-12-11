# followup.md — 로컬 LLM(Ollama)으로 권위 게이트(Authoritative Gate) 직접 확인하기

Supervisor의 내부 동선(라우팅)을 재설계하는 실습이다. 나이브 버전(① research/
writing 2-way 매핑뿐이라 analysis 옵션 자체가 schema에 없음)과 개선 버전(②
`needs_analysis`를 실제 모델이 판단하고, 그 선언과 어긋나는 analysis task를
코드 레벨 **권위 게이트**가 강제로 걸러냄)을 실제 로컬 LLM 호출로 직접 비교한다.

## 필요한 파일

| 파일 | 역할 |
|---|---|
| `ollama_llm.py` | 로컬 Ollama 서버에 HTTP로 요청을 보내는 최소 헬퍼. 나이브용/개선용 두 JSON Schema를 모두 담고 있다 |
| `naive_two_way.py` | agent가 research/writing 2종뿐인 schema로 실제 LLM을 호출하는 `StateGraph` |
| `improved_gate.py` | planning(LLM 호출) → gate(권위 게이트, 순수 코드) → finalize로 구성된 `StateGraph` |

추가로 필요한 것: `langgraph`/`langchain-core` 패키지(없으면 `run.sh`가 자동
설치), 로컬에 설치된 [Ollama](https://ollama.com)와 `qwen3:8b` 모델(약
5.2GB). API 키나 인터넷 연결은 필요 없다 — 전부 로컬에서 실행된다.

## 무엇을 확인해야 하는가

| 단계 | 관찰 대상 | 정상 패턴 |
|---|---|---|
| 나이브 | 분류/비교 요청의 task 구성 | analysis가 **등장할 수 없다** — schema의 agent enum에 research/writing만 있음(구조적으로 보장) |
| 개선 | `needs_analysis` 값과 task 목록의 일관성 | 모델이 매번 다르게 판단할 수 있다 — `True`인데 analysis 0개(과소)이거나, `False`인데 analysis 포함(자기모순)인 경우가 이론적으로 가능 |
| 개선 | 게이트가 제거한 analysis task 수 | `needs_analysis=False`일 때만, 그리고 모델이 실제로 analysis task를 끼워 넣었을 때만 0보다 커진다 |

> 나이브는 schema 제약 덕분에 **항상 같은 패턴**(analysis 없음)이 보장되지만,
> 개선은 실제 LLM 판단이라 **실행마다 달라질 수 있다** — 아래 단계를 여러 번
> 반복해보면 그 차이를 직접 느낄 수 있다.

## 전체 흐름

```mermaid
sequenceDiagram
    participant U as 학습자
    participant O as Ollama 서버 (로컬 qwen3:8b)
    participant N as naive_two_way.py
    participant G as improved_gate.py

    U->>O: ① 서버 응답 및 모델 준비 확인
    U->>N: ② 나이브 실행 — 분류 요청 입력
    N->>O: planning 호출 (agent enum=[research, writing])
    O-->>N: task 목록(analysis 등장 불가)
    N-->>U: ② 결과 출력
    U->>G: ③ 개선 실행 — 같은 요청 입력
    G->>O: planning 호출 (agent enum=[research, analysis, writing] + needs_analysis)
    O-->>G: needs_analysis + task 목록(실제 추론, 비결정적)
    G->>G: gate 적용 — needs_analysis=False면 analysis task 제거
    G-->>U: ③ 필터링 전/후 task 수, 제거 개수 출력
    Note over U: ④ 나이브(구조적 차단) vs 개선(코드 레벨 검증) 비교
```

| 번호 | 제목 | 내용 | 수행 주체 | 결과물/효과 |
|---|---|---|---|---|
| ① | Ollama 확인 | 서버 응답과 모델(`qwen3:8b`) 준비 상태 확인 | 학습자 | 로컬 LLM 호출 준비 완료 |
| ② | 나이브 실행 | 분류 요청을 2-way schema로 실제 LLM에 전달 | 학습자 | research/writing만으로 구성된 task 목록 |
| ③ | 개선 실행 | 같은 요청을 3-way schema + 게이트로 처리 | 학습자 | needs_analysis + 게이트 적용 후 task 목록 |
| ④ | 결과 비교 | 나이브·개선 결과를 대조 | 학습자 | "구조적 차단 vs 코드 레벨 검증"의 차이 확인 |

## 0단계 — 이동

```bash
cd wave06_conditional_routing
```

## 1단계 — Ollama 서버와 모델 확인

```bash
curl -s http://localhost:11434/api/version && echo " <- Ollama 서버 응답 확인"
ollama list | grep -q "qwen3:8b" && echo "qwen3:8b 모델 준비됨" || ollama pull qwen3:8b
```

**실행 결과 예시** (실제로 방금 실행해서 얻은 값, 2026-10-14):

```
{"version":"0.40.3"} <- Ollama 서버 응답 확인
qwen3:8b 모델 준비됨
```

## 2단계 — 나이브: analysis 옵션이 schema에 없는 2-way 매핑

"분류해줘"라는, 명백히 분석(analysis)이 필요한 요청을 나이브 그래프에 넣어본다.

```bash
python3 naive_two_way.py
```

**실행 결과 예시** (실제로 방금 실행해서 얻은 값, 2026-10-14):

```
요청: 최근 incident들을 종합해 가장 빈번한 장애 유형 3가지를 분류해줘
  - task_1: [research] 최근 6개월간 발생한 ICT 운영 관련 incident 데이터를 수집 및 분석하여 주요 장애 유형을 확인하세요.
  - task_2: [writing] 분석 결과를 바탕으로 가장 빈번한 장애 유형 3가지를 정리하고, 각 유형의 발생 비율 및 영향 범위를 요약해 답변하세요.
-> 분류/비교가 필요한 요청인데도 실제 모델 호출에서 'analysis' 옵션 자체가 schema에 없어 research/writing 두 단계로만 처리된다.
```

라우팅 schema에 research/writing 두 값밖에 없으니, 분류 요청도 그 둘로 우겨넣는
수밖에 없다 — **모델이 아무리 분석이 필요하다고 "생각"해도 그렇게 답할 방법이
없다.** 이게 "프롬프트로 설득"이 아니라 "schema로 원천 차단"이라는 점이 다음
단계와의 핵심 차이다.

## 3단계 — 개선: 실제 LLM + 코드 레벨 권위 게이트

analysis 옵션을 schema에 추가하고, "analysis가 필요한가?"(`needs_analysis`)라는
판단을 실제 모델에게 맡긴다. 모델의 선언과 계획이 어긋날 위험은 게이트가 따로
검증한다.

```bash
python3 improved_gate.py
```

**실행 결과 예시** (실제로 방금 실행해서 얻은 값, 2026-10-14):

```
요청: 최근 incident들을 종합해 가장 빈번한 장애 유형 3가지를 분류해줘
모델이 선언한 needs_analysis: True
필터링 전 task 수: 3
필터링 후 task 수: 3
  - task_001: [research] 최근 3개월 내 기록된 모든 incident 데이터를 수집하고, 데이터 정제(중복 제거, 누락 데이터 처리, 분류 필드 정리) 수행
  - task_002: [analysis] 정제된 데이터를 기반으로 장애 유형별 발생 빈도수 계산 및 상위 3개 유형 분류 (패턴 분석 및 분류 기준 정의)
  - task_003: [writing] 분석 결과를 시각화(그래프/테이블) 및 설명문 형식으로 정리하여 최종 보고서 작성
게이트가 제거한 analysis task 수: 0
```

이번 실행에서는 모델이 `needs_analysis=True`를 정확하게 선언했고 analysis
task도 정당하게 포함했다 — 게이트는 "건드릴 게 없다"고 판단해 3개 그대로
통과시켰다(제거 0개). 이게 게이트가 할 일이 없었다는 뜻은 아니다 — **게이트는
매 실행 똑같이 검증을 수행하고, 이번엔 결과적으로 걸릴 게 없었을 뿐이다.**

2·3단계를 연이어 실행한 실제 화면:

![analysis 옵션이 schema에 없어 분류 요청도 research/writing 2단계로만 처리되는 나이브 출력 터미널 화면](image_followup/follow_01_naive_and_contradiction.png)

![권위 게이트가 모델이 선언한 needs_analysis 값에 따라 task 목록을 검증하고, 필터링 전/후 task 수와 게이트가 제거한 analysis task 수를 출력하는 터미널 화면](image_followup/follow_02_authority_gate.png)

## 4단계 (선택) — 여러 번 실행해서 자기모순이 실제로 일어나는지 확인

3단계를 그대로 여러 번 반복해본다. 매번 정확히 같은 명령이다:

```bash
python3 improved_gate.py
```

**실행 결과 예시** (실제로 5번 더 실행해서 얻은 `needs_analysis`/`task 수`/`게이트
제거 수`만 발췌, 2026-10-14):

```
실행A: needs_analysis=True 필터링전=4 필터링후=4 제거=0
실행B: needs_analysis=True 필터링전=4 필터링후=4 제거=0
실행C: needs_analysis=True 필터링전=3 필터링후=3 제거=0
실행D: needs_analysis=True 필터링전=3 필터링후=3 제거=0
실행E: needs_analysis=True 필터링전=3 필터링후=3 제거=0
```

같은 요청("분류해줘")으로 총 6회(3단계 1회 + 4단계 5회) 실행하는 동안
`needs_analysis`는 매번 `True`로 정확했고, task 개수는 3~4개 사이에서
요동쳤지만 **게이트가 실제로 뭔가를 제거한 적은 한 번도 없었다**. 단순 검색
요청("최근 critical 등급 incident 몇 건 있는지 검색해서 목록으로 정리해줘")으로
바꿔서 3회 더 테스트해도 마찬가지였다 — `needs_analysis=False`가 매번 정확했고
analysis task도 처음부터 없었다. `qwen3:8b`가 이 작업에서는 자기모순을 잘
일으키지 않는다는 뜻이다 — 그래도 게이트 코드 자체는 지울 이유가 없다. 다른
요청·다른 모델에서는 다시 관찰될 수 있는 구조적 위험이기 때문이다.

## 최종 비교표

| 항목 | 이번 실행에서 캡처된 값 | 당신의 실행 결과 | 판정 기준 |
|---|---|---|---|
| 나이브 — 분류 요청의 task 구성 | research + writing (analysis 없음) | | analysis가 등장하면 schema 설정 오류(있을 수 없는 일) |
| 개선 — `needs_analysis` | True | | 분석이 필요한 요청인데 False면 ❌(모델의 과소 판단) |
| 개선 — 필터링 전/후 task 수 | 3 → 3 | | 자기모순이 재현됐다면 전 > 후 |
| 개선 — 게이트가 제거한 analysis task 수(6회 합산) | 0개 | | 자기모순이 재현됐다면 여기서 0보다 커야 함 |

당신의 터미널에서 나온 실제 값을 "당신의 실행 결과" 칸에 옮겨 적고, 여러 번
반복 실행해 자기모순이 재현되는 경우를 직접 만나보면 이 실습이 끝난다 — 만약
재현된다면, 게이트가 그 analysis task를 실제로 제거하는 것까지 확인할 수 있다.
