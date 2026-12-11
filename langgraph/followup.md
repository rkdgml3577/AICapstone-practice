# followup.md — 재계획 루프를 실제 LangGraph 그래프 구조로 한 줄씩 확인하기

손으로 짠 while 루프가 아니라 **실제 `langgraph.StateGraph`의 노드/조건부 엣지**로 같은
성질(1차 부족 → 재계획 → gap만 보강 → 충분)을 재현한다. `replan_check_node`(평가 전용)와
`replan_node`(행동 전용)가 분리된 노드로 존재하고 `route_after_replan` 조건부 엣지가 그
사이를 잇는 개선 그래프 vs 그 노드 자체가 그래프에 없는 나이브 그래프 — "동적 계획이
그래프 **구조**의 문제"라는 것을 확인하는 실습이다.

## 필요한 파일

| 파일 | 역할 | 어느 단계에서 쓰이나 |
|---|---|---|
| `improved_langgraph.py` | `replan_check_node`/`replan_node` + 조건부 엣지를 가진 개선 그래프 (PEP 723 인라인 의존성으로 `langgraph` 자동 설치) | 2~3단계 |
| `naive_langgraph.py` | replan_check 노드 자체가 없는 정적 그래프 | 4단계 |
| `mock_sufficiency_judge.py` | 충분성 판정 mock — 두 그래프가 공유 | 2~4단계 (간접) |

추가로 필요한 것: [`uv`](https://docs.astral.sh/uv/) — 스크립트 상단의 인라인 의존성
선언(`# /// script`)을 읽고 `langgraph`를 자동 설치·실행해준다. pip로 직접 설치할 필요가
없다.

## 무엇을 확인해야 하는가

수집·판정 로직 자체(충분성 판정 기준, 수집 건수)는 while 루프로 직접 구현한 버전과
동일하므로 기대 패턴도 같다 — 다른 것은 **루프가 코드(while)가 아니라 그래프 구조(노드+
조건부 엣지)로 존재**한다는 점이다.

| 시나리오 | 정상 패턴 |
|---|---|
| A. 개선 — "DB 다운 대응 가이드" | 2건 → `is_sufficient=True` → `replan_rounds=0` |
| B. 개선 — "DB 관련 모든 incident 빠짐없이" | 1건 → `False` → gap task 추가 → 5건 → `True` (`replan_rounds=1`) |
| C. 나이브 — 같은 요청 | **그래프에 replan_check 노드가 없어** 1건인 채로 곧바로 종료 (`has_replan_node=False`) |

> 명령 끝의 `2>/dev/null`은 langgraph 내부의 deprecation 경고(stderr)를 숨기기 위한
> 것이다 — 실습 결과(stdout)에는 영향이 없다. 첫 실행이라면 uv가 의존성을 만드는 로그가
> 몇 초간 나올 수 있다.

## 전체 흐름

```mermaid
sequenceDiagram
    participant U as 학습자
    participant G as 개선 그래프 (improved_langgraph.py)
    participant N as 나이브 그래프 (naive_langgraph.py)

    U->>U: ① uv 설치 확인
    U->>G: ② 시나리오A 실행 — 충분한 요청
    G-->>U: replan_check 통과 → 조건부 엣지가 재계획을 건너뜀 (replan_rounds=0)
    U->>G: ③ 시나리오B 실행 — 부족한 요청 (같은 그래프, 인자만 다름)
    G-->>U: 조건부 엣지가 replan 노드로 분기 → gap task 보강 → 재평가 통과 (replan_rounds=1)
    U->>N: ④ 나이브 그래프 실행 — 같은 부족한 요청
    N-->>U: replan_check 노드 자체가 없어 곧바로 종료 (has_replan_node=False)
    Note over U: ⑤ 세 실행 결과를 한 표로 비교 — "판단 부재"가 그래프 구조의 문제임을 확인
```

| 번호 | 제목 | 내용 | 수행 주체 | 결과물/효과 |
|---|---|---|---|---|
| ① | uv 확인 | uv 설치 여부 확인 | 학습자 | PEP 723 인라인 의존성 자동 설치 준비 |
| ② | 개선·시나리오A | 충분한 요청으로 개선 그래프 실행 | 학습자 | `replan_rounds=0` — 조건부 엣지가 재계획을 건너뜀 |
| ③ | 개선·시나리오B | 부족한 요청으로 같은 그래프 재실행 | 학습자 | `replan` 노드로 분기 → `replan_rounds=1`, 5건 |
| ④ | 나이브 그래프 | 같은 부족한 요청을 정적 그래프에 실행 | 학습자 | `replan_check` 노드 부재로 1건인 채 종료 |
| ⑤ | 결과 비교 | 세 실행 결과를 한 표에 모아 대조 | 학습자 | "판단 노드 부재"가 그래프 구조 문제임을 확인 |

## 0단계 — 이동

```bash
cd wave07_dynamic_planning/langgraph
```

## 1단계 — uv 확인 (① uv 확인)

```bash
uv --version
```

**실행 결과 예시**:

```
uv 0.12.1 (329541a50 2026-07-31 aarch64-apple-darwin)
```

(버전은 달라도 무방하다. `command not found`라면 https://docs.astral.sh/uv/ 의 설치 안내를
따른다.)

## 2단계 — 개선 그래프 · 시나리오A: 충분하면 조건부 엣지가 곧장 종료로 (② 개선·시나리오A)

```bash
uv run improved_langgraph.py "DB 다운 대응 가이드" 2>/dev/null
```

**실행 결과 예시**:

```
[langgraph-improved] task-0 실행 완료: 2건 수집 -> ['운영 매뉴얼: DB 다운 대응 절차 v3', 'incident-014: 유사 DB 다운 사례 및 조치 내역']
[langgraph-improved] replan_check (round=0): 수집 2건 -> is_sufficient=True
[langgraph-improved] 충분 판정 -> next stage 진행 (round=0)
[langgraph-improved] 최종 상태: replan_rounds=0, collected=2건
```

`replan_check` 노드는 거쳤지만(`round=0` 평가 로그), 충분 판정이라 `route_after_replan`
조건부 엣지가 재계획 쪽으로 분기하지 않았다.

## 3단계 — 개선 그래프 · 시나리오B: 조건부 엣지가 replan 노드로 분기 (③ 개선·시나리오B)

```bash
uv run improved_langgraph.py "DB 관련 모든 incident 빠짐없이" 2>/dev/null
```

**실행 결과 예시**:

```
[langgraph-improved] task-0 실행 완료: 1건 수집 -> ['incident-101: 최근 DB 커넥션 풀 고갈 사고']
[langgraph-improved] replan_check (round=0): 수집 1건 -> is_sufficient=False
[langgraph-improved] replan 실행 (round=1): gap task 추가 -> task-gap-1
[langgraph-improved] task-gap-1 실행 완료: 4건 수집 -> ['incident-088: DB 디스크 풀 사고', 'incident-073: 리플리케이션 지연 사고', 'incident-052: 커넥션 타임아웃 사고', 'incident-039: 백업 실패로 인한 DB 다운 사고']
[langgraph-improved] replan_check (round=1): 수집 5건 -> is_sufficient=True
[langgraph-improved] 충분 판정 -> next stage 진행 (round=1)
[langgraph-improved] 최종 상태: replan_rounds=1, collected=5건
```

부족 판정 → `replan_node`가 gap task 추가 → 재실행 → 재평가로 이어지는 흐름이, while
루프가 아니라 **그래프의 사이클(조건부 엣지)** 위에서 돌았다.

개선 그래프의 두 시나리오를 연이어 실행한 실제 화면:

![LangGraph 개선 그래프가 시나리오A에서는 replan_rounds=0으로 통과하고 시나리오B에서는 조건부 엣지로 replan 노드를 거쳐 5건을 채우는 터미널 실행 화면](image_followup/follow_01_langgraph_improved.png)

## 4단계 — 나이브 그래프: replan_check 노드가 그래프에 없다 (④ 나이브 그래프)

같은 요청을, 평가 노드 없이 research → 종료로 직결된 정적 그래프에 넣는다.

```bash
uv run naive_langgraph.py "DB 관련 모든 incident 빠짐없이" 2>/dev/null
```

**실행 결과 예시**:

```
[langgraph-naive] research 시작: query='DB 관련 모든 incident 빠짐없이'
[langgraph-naive] task-0 실행 완료: 1건 수집 -> ['incident-101: 최근 DB 커넥션 풀 고갈 사고']
[langgraph-naive] (평가 단계 없음) -> 그래프에 replan_check 노드 자체가 없어 곧바로 종료
[langgraph-naive] 최종 결과: 1건만 수집된 채로 진행됨 (재계획 없음, has_replan_node=False)
```

나이브 쪽의 문제는 "판단을 잘못한 것"이 아니라 **판단할 노드가 그래프에 존재하지 않는
것**이다(`has_replan_node=False`) — 정적 그래프는 1차 결과가 무엇이든 같은 경로로만
흐른다.

![나이브 LangGraph 그래프에는 replan_check 노드 자체가 없어 1건만 수집된 채로 곧바로 종료되는 터미널 실행 화면](image_followup/follow_02_langgraph_naive.png)

## 최종 비교표 (⑤ 결과 비교)

| 항목 | 이번 실행에서 캡처된 값 | 당신의 실행 결과 | 판정 기준 |
|---|---|---|---|
| 2단계 개선·A — `replan_rounds` / 수집 | 0 / 2건 | | 충분 시 조건부 엣지가 재계획을 건너뛰면 ✅ |
| 3단계 개선·B — `replan_rounds` / 수집 | 1 / 5건 | | 부족 시 replan 노드로 분기해 5건을 채우면 ✅ |
| 4단계 나이브 — `has_replan_node` / 수집 | False / 1건 | | 평가 노드 부재로 1건 종료면 정적 그래프의 한계 재현 (❌) |
