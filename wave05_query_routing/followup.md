# followup.md — 로컬 LLM(Ollama)으로 Query Routing 직접 확인하기

라우팅 없이 모든 질문을 획일적으로 무거운 Plan/Task 분해 파이프라인에 태우는 나이브한 방식과,
`routing_node`가 먼저 질문의 복잡도를 판단해 simple은 즉시 응답하고 complex만 기존 파이프라인을
태우는 개선된 방식을, **비용이 들지 않는 로컬 Ollama 모델**(`qwen3:8b`)의 실제 판단으로
직접 비교한다. 나이브·개선 버전 모두 순수 함수 흉내가 아니라 **실제
`langgraph.StateGraph`로 컴파일·실행**된다 — Wave 4 `supervisor_graph.py`와
같은 방식(`StateGraph` + `add_conditional_edges`)이며, LLM 자리에는 로컬
Ollama가 실제로 호출된다.

## 필요한 파일

| 파일 | 역할 | 어느 단계에서 쓰이나 |
|---|---|---|
| `state.py` | 그래프가 공유하는 `SupervisorState`(TypedDict) 정의 — `messages`/`route`/`reasoning`/`plan`/`tasks`/`current_task_index`/`response` | 3·4단계 (import됨) |
| `ollama_llm.py` | 로컬 Ollama 서버(`http://localhost:11434`)에 HTTP로 요청을 보내는 헬퍼 + 이를 감싸는 `langchain_core.BaseChatModel` 구현체(`OllamaChatModel`). JSON 스키마로 구조화 출력을 강제한다(`bind_json_schema`) | 3·4단계 |
| `routing_node_real_llm.py` | 실제 로컬 LLM이 사용자 메시지를 `simple`/`complex`로 분류하고 판단 이유(reasoning)를 반환하는 LangGraph 노드 — `improved_routed_real_llm.py`가 그래프에 등록해 호출 | 4단계 |
| `naive_no_routing_real_llm.py` | `planning` 노드 하나로만 구성된 `StateGraph`를 컴파일 — 라우팅 없이 입력이 무엇이든 항상 실제 LLM으로 Plan/Task 분해를 수행 | 3단계 |
| `improved_routed_real_llm.py` | `routing -> (simple_response \| planning)` 조건부 분기를 가진 `StateGraph`를 컴파일 — simple은 실제 LLM 1회 호출로 즉시 응답, complex만 Plan/Task 분해 | 4단계 |
| `setup_ollama.sh` | (선택) Ollama 환경을 처음부터 깨끗하게 다시 구성하는 리셋 스크립트 — 모델 준비에 문제가 있을 때만 쓴다 | 1단계 (문제 발생 시) |

추가로 필요한 것: [uv](https://docs.astral.sh/uv/)(가상환경 생성용,
`curl -LsSf https://astral.sh/uv/install.sh | sh`로 설치)와 Python 3.11+, 그리고 로컬에
설치된 [Ollama](https://ollama.com)와 `qwen3:8b` 모델(약 5.2GB). 실제 `langgraph`/
`langchain-core` 패키지가 필요하므로(2단계에서 uv venv를 만들어 설치), 시스템 파이썬
버전이 제각각일 수 있어 uv로 Python 3.11 가상환경을 고정해 실행한다. API 키나 인터넷
연결은 필요 없다 — 전부 로컬에서 실행된다.

## 무엇을 확인해야 하는가

이 실습에서 비교해야 할 두 가지가 있다.

**1) 나이브 vs 개선 — 단순 인사에도 무거운 파이프라인을 태우는가?**

| 버전 | 단순 인사("안녕하세요, 김영희입니다") | 복합 질문("DB 다운 시...") |
|---|---|---|
| 나이브(라우팅 없음) | **항상 Plan/Task 분해** (Task 2개, writing+research) | Plan/Task 분해 (Task 4개, research×3+writing×1) |
| 개선(라우팅 적용) | `route: "simple"` → **즉시 짧은 응답**, Plan/Task 없음 | `route: "complex"` → Plan/Task 분해 (Task 4개) |

**2) 라우팅 판단 자체는 얼마나 안정적인가?**

라우팅 판단도 결정적 규칙이 아니라 실제 로컬 LLM 호출이므로, 이 판단 자체도 매번
달라질 수 있다. 4번 반복 실행한 결과는 다음과 같았다:

| 입력 | 실행1 | 실행2 | 실행3 | 실행4 |
|---|---|---|---|---|
| 단순 인사 | simple | simple | simple | simple |
| 복합 질문 | complex | complex | complex | complex |

> 이번에도 4번 모두 올바르게 분류됐다(명확한 사례라 상대적으로 안정적) — 이전
> `qwen2.5:7b` 때와 같은 결과다. 하지만 **route 판단 이후 "complex" 경로에서
> 실제로 몇 개의 Task로 쪼개는지**는 여전히 매번 달라진다 — 아래 3·4단계에서는
> 나이브·개선 버전 모두 4개로 쪼개졌지만, 이 개수 자체가 매 실행 보장되는 값은
> 아니다(Wave 4에서 2~3개 사이로 요동친 것과 같은 성격의 비결정성). 즉 "라우팅
> 여부 판단"과 "그 이후 세부 계획 수립"은 별개의 신뢰도 문제이고, 후자는 Wave
> 4에서 이미 확인했듯 여전히 신뢰할 수 없다.

## 전체 흐름 시퀀스 다이어그램

0~4단계를 직접 치기 전에, 이 문서가 다루는 전체 흐름 — 공통 준비(①~②), **나이브**(③:
라우팅 없음)와 **개선**(④: 라우팅 적용) — 을 고수준 다이어그램 하나로 먼저 조망한다.

<a id="overview-high"></a>

### 전체 흐름 — 고수준

```mermaid
sequenceDiagram
    participant U as 학습자
    participant O as Ollama 서버 (로컬 qwen3:8b)
    participant V as uv 가상환경(.venv)
    participant N as 나이브 버전 (라우팅 없음)
    participant I as 개선 버전 (라우팅 적용)

    U->>O: ① 서버 응답 및 모델 준비 확인
    U->>V: ② 가상환경 생성 (Python 3.11 고정)
    U->>N: ③ 나이브 버전 실행
    N->>O: ③-1 단순 인사말 — 곧바로 Plan/Task 요청
    O-->>N: Task 2개(writing+research) 생성
    N->>O: ③-2 복합 질문 — 곧바로 Plan/Task 요청
    O-->>N: Task 4개(research×3+writing×1) 생성
    N-->>U: ③ 두 경우 모두 무거운 파이프라인 실행됨
    U->>I: ④ 개선 버전 실행
    I->>O: ④-1 단순 인사말 — 먼저 라우팅 판단
    O-->>I: route=simple → 즉시 응답 (Plan/Task 없음)
    I->>O: ④-2 복합 질문 — 먼저 라우팅 판단
    O-->>I: route=complex → Plan/Task 분해로 진행
    I-->>U: ④ 라우팅 결과에 따라 처리 경로가 갈림
    Note over U: ⑤ 나이브 vs 개선 결과를 비교 — 라우팅이 "파이프라인을 태울지 말지"를 결정해줌을 확인
```

| 번호 | 제목 | 내용 | 수행 주체 | 결과물/효과 |
|---|---|---|---|---|
| ① | Ollama 확인 | 서버 응답과 모델(`qwen3:8b`) 준비 상태 확인 | 학습자 | 로컬 LLM 호출 준비 완료 |
| ② | 가상환경 구성 | uv로 Python 3.11 가상환경 생성 | 학습자 | 시스템 파이썬을 건드리지 않고 실행 준비 완료 |
| ③-1 | 나이브·단순 인사말 | 라우팅 없이 곧장 Plan/Task 요청 | 학습자 | Task 2개(writing+research) 생성 — 과잉 계획 |
| ③-2 | 나이브·복합 질문 | 라우팅 없이 곧장 Plan/Task 요청 | 학습자 | Task 4개(research×3+writing×1) 생성 |
| ④-1 | 개선·단순 인사말 | 먼저 라우팅 판단 후 처리 | 학습자 | route=simple → 즉시 응답, Plan/Task 없음 |
| ④-2 | 개선·복합 질문 | 먼저 라우팅 판단 후 처리 | 학습자 | route=complex → Plan/Task 분해 진행 |
| ⑤ | 결과 비교 | 나이브·개선 결과를 대조 | 학습자 | 라우팅 도입 효과 확인 |

## 0단계 — 이동

```bash
cd wave05_query_routing
```

## 1단계 — Ollama 서버와 모델 확인 (① Ollama 확인)

```bash
curl -s http://localhost:11434/api/version && echo " <- Ollama 서버 응답 확인"
ollama list | grep -q "qwen3:8b" && echo "qwen3:8b 모델 준비됨" || ollama pull qwen3:8b
```

Ollama 서버가 떠 있지 않다면 별도 터미널에서 `ollama serve`를 먼저 실행해야 한다.

> `ollama list`에 `qwen3:8b`가 보이지 않아(모델이 설치돼 있지 않아) 위 명령이
> 자동으로 `ollama pull qwen3:8b`를 실행했는데도 실패하거나, Ollama 환경 자체를
> 처음부터 깨끗하게 다시 구성하고 싶다면 `bash setup_ollama.sh`를 실행한다.
> ⚠️ 이 스크립트는 "없으면 설치"가 아니라 **리셋 스크립트**다 — 실행 중인 Ollama
> 서버를 강제 종료하고, 이미 받아둔 모델(기본 `qwen3:0.6b`/`qwen3:8b`)이 있어도
> 전부 삭제한 뒤 처음부터 다시 받는다(수 GB 재다운로드, 수 분 소요). `qwen3:8b`가
> 이미 정상적으로 떠 있다면 실행할 필요가 없다.

**실행 결과 예시** (실제로 방금 실행해서 얻은 값, 2026-10-14):

```
{"version":"0.40.3"} <- Ollama 서버 응답 확인
qwen3:8b 모델 준비됨
```

## 2단계 — uv 가상환경 구성 + langgraph 설치 (② 가상환경 구성)

시스템 파이썬 버전이 제각각일 수 있어, uv로 Python 3.11을 고정한 가상환경을 만들고
그 안에서 실행한다. 나이브·개선 버전 모두 실제 `langgraph.StateGraph`로 컴파일되므로
`langgraph`/`langchain-core` 패키지를 이 venv 안에 설치한다.

```bash
uv venv --python 3.11 .venv
source .venv/bin/activate
python3 --version
uv pip install langgraph langchain-core
python3 -c "import langgraph, langchain_core" && echo "IMPORT OK"
```

**실행 결과 예시** (실제로 방금 실행해서 얻은 값, 2026-10-16):

```
Using CPython 3.11.15
Creating virtual environment at: .venv
Activate with: source .venv/bin/activate
Python 3.11.15
Resolved 38 packages in 109ms
Installed 38 packages in 30ms
 + langchain-core==1.6.11
 + langgraph==1.2.15
 + langgraph-checkpoint==4.3.0
 + langgraph-prebuilt==1.1.1
 + langgraph-sdk==0.4.7
 ... (의존 패키지 생략)
IMPORT OK
```

> ⚠️ 3단계부터는 이 venv가 활성화된 셸에서 실행해야 한다. 터미널을 새로 열었다면 이
> 폴더에서 `source .venv/bin/activate`를 다시 실행하자. 활성화되면 프롬프트 맨 앞에
> `(.venv)`가 표시된다.

실행 직후 터미널 화면:

![uv venv --python 3.11 .venv && source .venv/bin/activate && python3 --version 실행 직후의 터미널 화면 — Python 3.11.15로 고정된 가상환경이 만들어지고 프롬프트 앞에 (.venv)가 표시된 모습](image_followup/follow_00_venv_setup.png)

## 3단계 — 나이브 버전 실행 (라우팅 없음) (③ 나이브 버전 실행)

```bash
python3 naive_no_routing_real_llm.py "안녕하세요, 김영희입니다"
python3 naive_no_routing_real_llm.py "DB 다운 시 대응 절차와 최근 incident 3건을 종합해줘"
```

두 입력 모두 라우팅 판단 없이, `planning` 노드 하나로만 구성된 실제 `StateGraph`를
컴파일해 곧바로 실제 로컬 LLM에게 Plan/Task 분해를 요청한다 — 단순 인사말에도 예외가
없다.

앞쪽 출력이 ③-1(단순 인사말), 뒤쪽 출력이 ③-2(복합 질문)에 해당한다.

**실행 결과 예시** (실제로 방금 실행해서 얻은 값, 2026-10-16, 실제 `langgraph.StateGraph`로
컴파일된 뒤 — 단순 인사에도 Task 2개, 복합 질문에는 Task 3개가 생성됐다):

```
[입력] 안녕하세요, 김영희입니다
{
  "route": null,
  "mode": "always_plan",
  "plan": "사용자의 인사에 대한 친절한 반응과, 추가적인 도움을 제공할 수 있는 오픈된 대화를 유도합니다.",
  "tasks": [
    {"id": "task_1", "description": "사용자인 김영희에게 따뜻한 인사와, 궁금한 점이나 도움이 필요할 경우 언제든지 물어보라고 안내합니다.", "agent": "writing", "status": "pending", "result": null},
    {"id": "task_2", "description": "사용자가 추가로 질문이나 요청을 하면 해당 내용을 분석해 새로운 plan을 생성하고, 필요한 sub-agent에게 작업을 분할합니다.", "agent": "research", "status": "pending", "result": null}
  ],
  "current_task_index": 0
}

[입력] DB 다운 시 대응 절차와 최근 incident 3건을 종합해줘
{
  "route": null,
  "mode": "always_plan",
  "plan": "DB 다운 시 대응 절차를 체계적으로 정리하고, 최근 3건의 incident를 분석하여 종합 보고서를 작성합니다. 각 단계별로 구체적인 조치를 명시하고, incident 사례는 원인, 대응 과정, 결과를 포함하여 비교 분석합니다.",
  "tasks": [
    {"id": "task_1", "description": "DB 다운 시 대응 절차를 분석하여 단계별 대응 방안을 정리합니다. (예: 알림 시스템, 원인 파악, 백업 점검, 복구 시도, 대체 시스템 전환, 복구 후 검증 등)", "agent": "research", "status": "pending", "result": null},
    {"id": "task_2", "description": "최근 3건의 DB 관련 incident를 조사하여 각 사례의 발생 일자, 원인, 처리 과정, 결과를 정리합니다. (가상 사례로 대체할 경우 '예시'로 표기하여 명시합니다)", "agent": "research", "status": "pending", "result": null},
    {"id": "task_3", "description": "대응 절차와 incident 사례를 종합하여 공통점/차이점, 개선 방향을 분석하고, 종합 보고서 형태로 작성합니다.", "agent": "writing", "status": "pending", "result": null}
  ],
  "current_task_index": 0
}
```

단순한 "안녕하세요" 인사 하나를 처리하는 데도 실제로 컴파일된 `planning` 노드가 "기본
인사를 작성하는 Task"와 "추가 요청 대비 Task"로 나눠 2단계 파이프라인을 돌린 것을
주목한다 — 라우팅이 없으면 로컬 LLM 스스로도 과잉 계획을 피하지 못한다. 복합 질문
쪽은 3개의 세부 Task로 쪼갰다.

실행 화면(이전 `qwen2.5:7b` 세션 캡처, 레이아웃만 참고 — 화면 속 Task 개수는 이번
`qwen3:8b` + 실제 LangGraph 실행(2개/3개)과 다름):

![나이브 버전(라우팅 없음) 실행 완료 화면 — 단순 인사말에도 Task가 생성되고, 복합 질문에도 Task가 생성된 모습(캡처 당시 qwen2.5:7b 기준 2개/3개)](image_followup/follow_01_naive.png)

## 4단계 — 개선 버전 실행 (라우팅 적용) (④ 개선 버전 실행)

```bash
python3 improved_routed_real_llm.py "안녕하세요, 김영희입니다"
python3 improved_routed_real_llm.py "DB 다운 시 대응 절차와 최근 incident 3건을 종합해줘"
```

이번에는 먼저 실제 로컬 LLM이 `routing_node_real_llm.routing_node()` 노드로 route를
판정한다. `simple`이면 `add_conditional_edges`가 그래프 경로를 `simple_response` 노드로
보내 Plan/Task 없이 즉시 응답하고, `complex`면 같은 조건부 분기가 `planning` 노드로
보내 3단계와 동일한 Plan/Task 분해를 그대로 실행한다.

앞쪽 출력이 ④-1(단순 인사말), 뒤쪽 출력이 ④-2(복합 질문)에 해당한다.

**실행 결과 예시** (실제로 방금 실행해서 얻은 값, 2026-10-16, 실제 `langgraph.StateGraph`로
컴파일된 뒤):

```
[입력] 안녕하세요, 김영희입니다
{
  "route": "simple",
  "reasoning": "이 메시지는 단순한 인사말로, 추가적인 조사나 계획 수립이 필요한 복잡한 요청이 포함되어 있지 않습니다. '안녕하세요'와 이름을 밝히는 표현은 기본적인 인사에 해당합니다.",
  "mode": "simple_response",
  "response": "안녕하세요! 김영희님, 어떻게 도와드릴까요?"
}

[입력] DB 다운 시 대응 절차와 최근 incident 3건을 종합해줘
{
  "route": "complex",
  "reasoning": "사용자는 DB 다운 시 대응 절차를 안내받고, 최근 3건의 incident를 종합 분석해 달라는 요청입니다. 이는 정보 수집(과거 사고 데이터), 분석(사고 원인 및 대응 방안), 종합(절차 정리)이 필요한 복잡한 작업으로, 단순한 대화나 조사 없이 다단계 처리가 필요합니다.",
  "mode": "planning",
  "plan": "DB 다운 시 대응 절차와 최근 3건의 incident를 종합 분석하여, 체계적인 대응 방안과 사고 원인, 대응 과정, 개선 사항을 정리합니다. 이를 위해 먼저 표준 대응 절차를 조사하고, 최근 3건의 incident 정보를 수집한 후, 두 정보를 비교 분석하여 종합 보고서를 작성합니다.",
  "tasks": [
    {"id": "task_1", "description": "DB 다운 시 표준 대응 절차를 조사하여, 사전 대비, 모니터링, 대응 단계, 복구 절차, 사후 분석 등을 포함한 구조화된 내용을 정리합니다.", "agent": "research", "status": "pending", "result": null},
    {"id": "task_2", "description": "최근 3건의 DB 다운 incident 정보를 수집합니다. 각 사고의 발생 일자, 원인, 대응 과정, 영향 범위, 해결 방법, 개선 사항 등을 상세히 기록합니다.", "agent": "research", "status": "pending", "result": null},
    {"id": "task_3", "description": "표준 대응 절차와 최근 3건의 incident를 비교 분석하여, 공통 원인, 대응 효과, 개선 사항 등을 종합적으로 정리하고, 시스템 안정성 향상 방안을 제시합니다.", "agent": "writing", "status": "pending", "result": null}
  ],
  "current_task_index": 0
}
```

단순 인사말은 `mode: "simple_response"`로 Plan/Task 없이 한 문장으로 끝났고, 복합 질문만
`mode: "planning"`으로 무거운 파이프라인을 탔다 — 3단계의 나이브 버전과 정확히 대비된다.
`route`에 따라 조건부 분기(`add_conditional_edges`)가 실제로 그래프 경로 자체를
갈라놓았다는 점이 Wave 4(라우팅 노드가 없는 AS-IS 버전)와의 핵심 차이다.

실행 화면(이전 `qwen2.5:7b` 세션 캡처, 레이아웃만 참고— 화면 속 Task 3개는 이번
`qwen3:8b` + 실제 LangGraph 실행의 3개와 같은 개수이나 매 실행 비결정적으로 달라질 수 있다):

![개선 버전(라우팅 적용) 실행 완료 화면 — 단순 인사말은 route: simple로 즉시 응답되고, 복합 질문만 route: complex로 판정되어 Plan/Task 분해되는 모습(캡처 당시 qwen2.5:7b 기준 3개)](image_followup/follow_02_improved.png)

3단계(나이브)와 4단계(개선)를 나란히 비교하면 — 단순 인사말은 나이브 버전만
불필요하게 Plan/Task를 만들고, 개선 버전은 `route: "simple"`로 즉시 응답한다. 복합
질문은 두 버전 다 결국 Plan/Task 분해까지 가지만, 개선 버전은 그 전에 "이게 정말
복잡한 요청인가"를 한 번 더 판단하는 단계가 끼어든다는 차이가 있다.

