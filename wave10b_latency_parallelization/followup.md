# followup.md — 순차 실행 vs asyncio.gather 병렬 실행을 한 줄씩 확인하기

서로 독립적인 research task 4개를 하나씩 순서대로 `await`하는 나이브 버전과,
`asyncio.gather`로 동시에 실행하는 개선 버전의 **실측 총 소요 시간**을 비교한다. 개선
버전에는 강제 실패 task 1개를 추가로 섞어, 한 task의 실패가 나머지 결과를 날리지 않는다는
것(task 단위 에러 격리)까지 함께 확인한다.

## 필요한 파일

| 파일 | 역할 | 어느 단계에서 쓰이나 |
|---|---|---|
| `mock_research_task.py` | 지정된 시간(1.0/1.2/0.8/1.5초)만큼 `asyncio.sleep`한 뒤 결과를 돌려주는 mock research task + 강제 실패 task | 1~2단계 (간접) |
| `naive_sequential.py` | task 4개를 for 루프에서 하나씩 `await` — 소요 시간이 합산됨 | 1단계 |
| `improved_parallel.py` | task 5개(실패 유도 1개 포함)를 `asyncio.gather(..., return_exceptions=True)`로 동시 실행 | 2단계 |

추가로 필요한 것: Python 3 (표준 라이브러리만 사용 — 패키지 설치가 전혀 없다).

## 무엇을 확인해야 하는가

| 대상 | 이론값 | 정상 패턴 |
|---|---|---|
| 나이브(순차) | 1.0+1.2+0.8+1.5 = **4.5초 (합계)** | 실측 총 시간이 약 4.5초 |
| 개선(병렬) | max(1.0, 1.2, 0.8, 1.5) = **1.5초 (최장 task)** | 실측 총 시간이 약 1.5초 + 성공 4 / 실패 1 격리 |

> 실측 시간은 실행마다 소수점 둘째 자리 이하가 조금씩 다를 수 있다. **"합계(≈4.5초)냐,
> 최장 단일 task(≈1.5초)냐"라는 패턴**을 비교하라.

## 전체 흐름 시퀀스 다이어그램

아래 단계들을 한 줄씩 따라 하기 전에, 이 followup의 두 흐름 — **나이브한 접근**(1단계: 순차 실행, 총 시간 = 합계)과 **개선된 접근**(2단계: `asyncio.gather` 병렬 실행, 총 시간 = 최장 task) — 을 고수준(무슨 일이 일어나는가) 다이어그램으로 먼저 조망한다.

<a id="naive-high"></a>

### 나이브한 접근 — 고수준

```mermaid
sequenceDiagram
    participant U as 학습자 (터미널)
    participant N as naive_sequential.py
    participant T as mock research task

    U->>N: ① 순차 버전 스크립트 실행
    loop task 4개를 순서대로 (task-1 → task-4)
        N->>T: ② 현재 task 하나만 await (다음 task는 대기)
        T-->>N: ③ duration초 실제 대기 후 결과 반환 → 결과 누적
    end
    N-->>U: ④ 결과 4건 + 실측 총 소요 시간 출력 (약 4.5초)
    Note over U: ⑤ 합계 패턴(1.0+1.2+0.8+1.5 = 4.5초) 확인 — 순차 낭비 재현
```

| 번호 | 제목 | 내용 | 수행 주체 | 결과물/효과 | 기타 |
|---|---|---|---|---|---|
| ① | 스크립트 실행 | 순차 버전을 실행해 이벤트 루프 시작 | 학습자 (터미널) | `main()` 진입, 시간 측정 시작 | followup 1단계 |
| ② | 단건 await | 서로 독립적인 task 4개를 인덱스 순서대로 하나씩만 await | naive_sequential.py | 앞 task가 끝나야 다음이 시작됨 | 낭비의 원인 지점 |
| ③ | 결과 반환 | 각 task가 자기 duration만큼 실제 대기한 뒤 결과 반환 | mock research task | results에 1건씩 누적 | |
| ④ | 결과 출력 | 결과 4건과 실측 총 소요 시간 출력 | naive_sequential.py | 실측 4.50초 | |
| ⑤ | 패턴 확인 | 실측 시간이 "합계(≈4.5초)" 패턴임을 확인 | 학습자 | 순차 낭비의 증거 | 최종 비교표 1행 |

<a id="improved-high"></a>

### 개선된 접근 — 고수준

```mermaid
sequenceDiagram
    participant U as 학습자 (터미널)
    participant I as improved_parallel.py
    participant T as mock research task ×5

    U->>I: ① 병렬 버전 스크립트 실행
    I->>T: ② task 5개(강제 실패 1개 포함)를 asyncio.gather로 동시 시작
    T-->>I: ③ 성공 task 4개 — 각자 duration 뒤 완료 (최장 1.5초)
    T-->>I: ④ 실패 task 1개 — 예외를 failed 결과로 격리 (전파 차단)
    I-->>U: ⑤ 결과 5건 + 실측 총 소요 시간 출력 (약 1.5초)
    Note over U: ⑥ 최장 task 패턴(max = 1.5초) + 성공 4/실패 1 격리 확인
```

| 번호 | 제목 | 내용 | 수행 주체 | 결과물/효과 | 기타 |
|---|---|---|---|---|---|
| ① | 스크립트 실행 | 병렬 버전을 실행해 이벤트 루프 시작 | 학습자 (터미널) | `main()` 진입, 시간 측정 시작 | followup 2단계 |
| ② | 동시 시작 | 성공 task 4개 + 강제 실패 task 1개를 한꺼번에 시작 | improved_parallel.py | 5개 task가 같은 시점에 대기 시작 | 나이브 ②와 대비되는 핵심 |
| ③ | 성공 완료 | 각 task가 자기 duration 뒤 각자 완료 | mock research task | completed 결과 4건 | 전체 시간은 최장 task(1.5초)가 결정 |
| ④ | 실패 격리 | 실패 task의 예외를 failed 결과 1건으로 변환 | improved_parallel.py | 나머지 4개 결과가 살아남음 | task 단위 에러 격리 |
| ⑤ | 결과 출력 | 결과 5건과 실측 총 소요 시간 출력 | improved_parallel.py | 실측 1.50초 | |
| ⑥ | 패턴 확인 | "최장 task(≈1.5초)" 패턴 + 성공 4/실패 1 확인 | 학습자 | 병렬화 + 격리의 증거 | 최종 비교표 2·3행 |

### 두 쌍을 겹쳐 읽으면 드러나는 차이

스크립트 실행(①)과 결과 출력(나이브 ④/개선 ⑤)은 두 흐름에서 형태가 같고, 각 task가 `asyncio.sleep(duration)`으로 대기하는 것(나이브 ②-2/개선 ③)도 동일하다. 갈라지는 지점은 **await가 루프 안에 있는가, gather 한 줄에 모여 있는가**다. 나이브는 ②단건 await가 while 루프 안에 있어 대기 시간이 직렬로 쌓이고(실측 4.50초 = 합계), 개선은 ②동시 시작에서 5개가 같은 시점에 출발해 최장 task 하나가 전체 시간을 결정한다(실측 1.50초 = max). 여기에 개선 쪽만 있는 ④실패 격리 덕분에, task가 5개로 늘고 그중 1개가 실패해도 나머지 4개의 결과와 총 시간 단축이 그대로 유지된다.

## 0단계 — 이동

```bash
cd wave10b_latency_parallelization
```

## 1단계 — 나이브: 순차 실행 (4.5초 = 시간의 합)

```bash
python3 naive_sequential.py
```

(4개 task가 차례로 끝나기를 기다리므로 4.5초 남짓 걸린다.)

**실행 결과 예시**:

```
  - [task-1] 1.0초짜리 research 결과 (mock)
  - [task-2] 1.2초짜리 research 결과 (mock)
  - [task-3] 0.8초짜리 research 결과 (mock)
  - [task-4] 1.5초짜리 research 결과 (mock)

[나이브: 순차 실행] task 개수: 4
[나이브: 순차 실행] 각 task 소요 시간 합계(이론값): 4.5초
[나이브: 순차 실행] 실제 측정 총 소요 시간: 4.50초
```

서로 의존성이 전혀 없는 4개 task인데도, 하나가 끝나야 다음이 시작되므로 총 시간이
정확히 **각 task 시간의 합(4.5초)**이 됐다.

> 🔗 다이어그램: [나이브 고수준](#naive-high) ①스크립트 실행 ②단건 await ④결과 출력 ⑤패턴 확인

![독립적인 research task 4개를 순차 실행해 실측 총 소요 시간이 이론 합계와 같은 4.50초가 나오는 터미널 실행 화면](image_followup/follow_01_naive_sequential.png)

## 2단계 — 개선: asyncio.gather 병렬 실행 (1.5초 = 최장 task)

같은 task 4개에 **강제 실패 task 1개를 더해** 5개를 동시에 실행한다.

```bash
python3 improved_parallel.py
```

**실행 결과 예시**:

```
  - [task-1] 1.0초짜리 research 결과 (mock)
  - [task-2] 1.2초짜리 research 결과 (mock)
  - [task-3] 0.8초짜리 research 결과 (mock)
  - [task-4] 1.5초짜리 research 결과 (mock)
  - [FAILED] task-5-fail: [task-5-fail] research task 강제 실패 (에러 격리 데모용) (다른 task는 정상 진행됨)

[개선: asyncio.gather 병렬 실행] task 개수: 5 (실패 유도 1개 포함)
[개선: asyncio.gather 병렬 실행] 가장 긴 단일 task 소요 시간(이론값): 1.5초
[개선: asyncio.gather 병렬 실행] 실제 측정 총 소요 시간: 1.50초
[개선: asyncio.gather 병렬 실행] 성공 4개 / 실패 1개 → 한 task 실패가 나머지 결과를 날리지 않음 (task 단위 에러 격리 확인)
```

두 가지가 한 번에 확인된다: ① task가 5개로 **늘었는데도** 총 시간은 4.5초 → **1.5초**
(가장 긴 단일 task 수준)로 줄었다. ② `task-5-fail`이 실패했지만 나머지 4개의 결과는
그대로 살아 있다 — `return_exceptions=True`로 실패가 예외 전파 대신 결과 목록의 한
항목으로 격리되기 때문이다.

> 🔗 다이어그램: [개선 고수준](#improved-high) ②동시 시작 ④실패 격리 ⑥패턴 확인

![강제 실패 task 1개를 포함한 5개 task를 asyncio.gather로 병렬 실행해 총 소요 시간 1.50초, 성공 4개/실패 1개 격리가 확인되는 터미널 실행 화면](image_followup/follow_02_improved_parallel.png)

## 최종 비교표

| 항목 | 이번 실행에서 캡처된 값 | 당신의 실행 결과 | 판정 기준 |
|---|---|---|---|
| 나이브 실측 총 시간 | 4.50초 | | 약 4.5초(합계 패턴)면 순차 낭비 재현 (❌) |
| 개선 실측 총 시간 | 1.50초 | | 약 1.5초(최장 task 패턴)면 ✅ |
| 개선 성공/실패 | 성공 4 / 실패 1 | | 실패 1개가 나머지 4개 결과를 날리지 않으면 에러 격리 ✅ |

> 🔗 다이어그램: 이 표의 세 행은 각각 [나이브 고수준](#naive-high) ⑤패턴 확인, [개선 고수준](#improved-high) ⑥패턴 확인(시간/성공·실패 집계)에 대응한다.
