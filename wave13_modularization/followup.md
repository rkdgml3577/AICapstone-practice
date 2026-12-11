# followup.md — closure 숨은 의존 vs 명시적 의존성 주입을 한 줄씩 확인하기

"파일만 옮겼는데 왜 깨질까"를 실제 `NameError`로 재현한다. 노드 함수가 바깥 함수의 지역
변수(`fast_llm`)에 암묵적으로 의존하면(closure), closure를 거칠 때는 멀쩡히 돌지만 그
함수를 독립 파일로 옮겨 직접 호출하는 순간 깨진다. 개선 버전은 의존성을 dataclass +
`functools.partial`로 **명시적으로 주입**해, 파일을 옮겨도·단위 테스트로 직접 호출해도
동작하게 만든다.

## 필요한 파일

| 파일 | 역할 | 어느 단계에서 쓰이나 |
|---|---|---|
| `naive_closure_bug.py` | closure 안 지역 변수 `fast_llm`에 의존하는 노드 함수 — closure 경유 호출(정상)과 "파일만 옮긴" 독립 함수 직접 호출(실제 `NameError`)을 모두 실행 | 1단계 |
| `improved_deps_injection.py` | `SupervisorDeps` dataclass + `functools.partial`로 의존성을 주입한 순수 함수 버전 — 독립 호출·deps 교체 호출 모두 성공 | 2단계 |

추가로 필요한 것: Python 3 (표준 라이브러리만 사용 — 패키지 설치가 전혀 없다).

## 무엇을 확인해야 하는가

| 호출 방식 | 나이브(closure 의존) | 개선(deps 주입) |
|---|---|---|
| 그래프 빌더(closure) 경유 | 정상 (`planned using fast-model-stub`) | — |
| 독립 파일로 옮긴 함수 직접 호출 | **`NameError: name 'fast_llm' is not defined`** | 정상 (`planned using fast-model-stub`) |
| 단위 테스트처럼 deps 교체 호출 | 불가능 | 정상 (`planned using unit-test-model`) |

> `NameError`는 스크립트가 의도적으로 잡아서 원문을 보여주는 것이다 — 실습이 중간에
> 멈추지 않는다. 출력은 결정적이다.

## 전체 흐름 시퀀스 다이어그램

아래 단계들을 한 줄씩 따라 치기 전에, 이 실습의 두 흐름 — **나이브한 접근**(closure 숨은
의존)과 **개선된 접근**(deps 명시적 주입) — 을 고수준(무슨 일이 일어나는가) 다이어그램으로
먼저 조망한다.

<a id="naive-high"></a>

### 나이브한 접근 (closure 숨은 의존) — 고수준

```mermaid
sequenceDiagram
    participant R as 학습자 (터미널)
    participant S as naive_closure_bug.py
    participant N as planning 노드 함수

    R->>S: ① 스크립트 실행
    S->>N: ② closure 경유 호출 — build_supervisor_graph() 안에서
    N-->>S: ③ 정상 결과 반환 (바깥 지역 변수 fast_llm이 보임)
    S->>N: ④ "파일만 옮긴" 독립 함수를 직접 호출
    N--xS: ⑤ NameError 발생 — fast_llm이라는 이름이 존재하지 않음
    S-->>R: ⑥ 잡아둔 traceback 원문 출력 (실습은 멈추지 않음)
```

| 번호 | 제목 | 내용 | 수행 주체 | 결과물/효과 | 기타 |
|---|---|---|---|---|---|
| ① | 스크립트 실행 | 나이브 데모 스크립트를 실행한다 | 학습자 | 두 가지 호출 실험이 순서대로 수행됨 | 표준 라이브러리만 사용 |
| ② | closure 경유 호출 | 그래프 빌더 안에 정의된 노드 함수를 closure를 거쳐 호출 | 스크립트 | 노드가 바깥 함수의 지역 변수 `fast_llm`을 참조 가능 | 원래 코드가 동작하던 경로 |
| ③ | 정상 결과 반환 | closure 스코프 덕분에 문제없이 결과가 나온다 | 노드 함수 | "closure 안에서는 문제없어 보인다"의 근거 | |
| ④ | 독립 함수 직접 호출 | 같은 본문의 함수를 "파일만 옮긴" 상태로 직접 호출 | 스크립트 | 숨은 의존이 드러나는 순간 | 코드는 한 줄도 안 고침 |
| ⑤ | NameError 발생 | `fast_llm`이라는 이름이 독립 함수에는 존재하지 않음 | 노드 함수 | 런타임 에러 — 숨은 의존(Hidden Dependency)의 증거 | 이 실습의 관찰 포인트 |
| ⑥ | traceback 출력 | 스크립트가 의도적으로 잡아 원문을 보여준다 | 스크립트 | 실습이 중간에 멈추지 않고 에러 원문 확인 | 출력은 결정적 |

<a id="improved-high"></a>

### 개선된 접근 (deps 명시적 주입) — 고수준

```mermaid
sequenceDiagram
    participant R as 학습자 (터미널)
    participant S as improved_deps_injection.py
    participant N as planning 노드 함수 (순수 함수)

    R->>S: ① 스크립트 실행
    S->>N: ② SupervisorDeps를 partial로 묶어 노드 호출
    N-->>S: ③ 성공 — 주입된 fast-model-stub 사용
    S->>N: ④ 단위 테스트처럼 deps만 교체해 직접 호출
    N-->>S: ⑤ 성공 — 교체된 unit-test-model 사용
    Note over R: ⑥ 어디로 옮겨도·누가 호출해도 같은 결과 — 순수 함수 확인
```

| 번호 | 제목 | 내용 | 수행 주체 | 결과물/효과 | 기타 |
|---|---|---|---|---|---|
| ① | 스크립트 실행 | 개선 데모 스크립트를 실행한다 | 학습자 | 두 가지 호출 실험이 순서대로 수행됨 | |
| ② | partial 주입 호출 | 그래프 등록 시 deps를 `functools.partial`로 묶어 호출 | 스크립트 | 노드가 필요로 하는 것이 시그니처에 드러남 | 이 실습의 핵심 패턴 |
| ③ | 성공 (주입값) | 주입된 fast-model-stub으로 정상 동작 | 노드 함수 | 나이브 ③과 같은 결과를 closure 없이 획득 | |
| ④ | deps 교체 호출 | unit-test-model을 담은 deps를 그대로 넘겨 직접 호출 | 스크립트 | 나이브에서는 불가능했던 호출 방식 | 단위 테스트 시나리오 |
| ⑤ | 성공 (교체값) | 교체된 unit-test-model으로 정상 동작 | 노드 함수 | deps 하나만 바꿔 끼우면 독립 테스트 가능 | |
| ⑥ | 순수 함수 확인 | 호출 경로와 무관하게 같은 규칙으로 동작함을 확인 | 학습자 | "단순 이동"이 더 이상 런타임 에러가 아님 | |

### 두 쌍을 겹쳐 읽으면 드러나는 차이

실행(①)과 "노드 함수를 두 가지 경로로 호출한다"는 구도 자체는 두 흐름이 같다. 갈라지는
지점은 **노드 함수가 `fast_llm`을 어디서 얻는가** 하나다. 나이브는 closure 스코프(나이브
②·③)에 암묵적으로 의존하므로, 함수 본문을 한 줄도 안 고친 "단순 이동"(나이브 ④)만으로
⑤에서 `NameError`가 터진다. 개선은 필요한 것이 `deps` 인자로 시그니처에 명시되어 있어
같은 직접 호출(개선 ②~③)이 성공할 뿐 아니라, 나이브에서는 아예 불가능했던 deps 교체
호출(개선 ④~⑤)까지 열린다 — 숨은 의존이 사라지면 이동 가능성과 테스트 가능성이 동시에
생긴다는 것이 두 다이어그램의 대비다.

## 0단계 — 이동

```bash
cd wave13_modularization
```

## 1단계 — 나이브: closure 경유는 정상, 파일만 옮기면 NameError

```bash
python3 naive_closure_bug.py
```

**실행 결과 예시**:

```
[closure 경유 호출 -- 정상] planned using fast-model-stub

[독립 파일로 옮긴 함수를 직접 호출 시도]
실제로 발생한 NameError (traceback 원문):
------------------------------------------------------------
Traceback (most recent call last):
  File ".../naive_closure_bug.py", line 54, in <module>
    result = planning_node_moved_to_own_file(state)
  File ".../naive_closure_bug.py", line 40, in planning_node_moved_to_own_file
    return f"planned using {fast_llm}"
NameError: name 'fast_llm' is not defined
------------------------------------------------------------
-> fast_llm은 build_supervisor_graph()의 closure 안에서만 존재했다. 노드 함수를 그대로 파일만 옮기면 이 암묵적 의존(Hidden Dependency)이 깨진다.
```

**같은 함수 본문**인데 호출 경로에 따라 운명이 갈렸다 — closure 안에서는 바깥 함수의
`fast_llm`이 보이지만, 파일만 옮긴 독립 함수에는 그 이름이 존재하지 않는다. 코드를 한 줄도
고치지 않은 "단순 이동"이 런타임 에러가 되는 것이 숨은 의존의 본질이다.

![closure 경유 호출은 정상 동작하지만 독립 파일로 옮긴 같은 함수를 직접 호출하면 NameError: name 'fast_llm' is not defined가 발생하는 터미널 실행 화면](image_followup/follow_01_naive_closure_bug.png)

## 2단계 — 개선: SupervisorDeps + partial 명시적 주입

```bash
python3 improved_deps_injection.py
```

**실행 결과 예시**:

```
[partial로 주입된 노드 호출 -- 성공] planned using fast-model-stub

[단위 테스트처럼 deps만 바꿔서 직접 호출 -- 성공] planned using unit-test-model
-> closure나 전역 상태 없이, deps 하나만 바꿔 끼우면 완전히 독립적으로 테스트할 수 있다.
```

노드 함수가 필요로 하는 것(`fast_llm`)이 함수 시그니처의 `deps` 인자로 드러나 있으므로,
그래프에 등록할 때는 `functools.partial(node, deps=...)`로 묶고, 단위 테스트에서는
`unit-test-model`을 담은 deps를 그대로 넘기면 된다 — 어디로 옮겨도, 누가 호출해도 같은
결과가 나오는 순수 함수가 됐다.

![SupervisorDeps를 partial로 주입한 노드가 독립 호출과 unit-test-model deps 교체 호출 모두 성공하는 터미널 실행 화면](image_followup/follow_02_improved_deps_injection.png)

## 최종 비교표

| 항목 | 이번 실행에서 캡처된 값 | 당신의 실행 결과 | 판정 기준 |
|---|---|---|---|
| 나이브 — closure 경유 호출 | `planned using fast-model-stub` | | 정상이어야 "closure 안에서는 문제없어 보인다"가 성립 |
| 나이브 — 독립 함수 직접 호출 | `NameError: name 'fast_llm' is not defined` | | NameError가 나면 숨은 의존 재현 성공 (❌) |
| 개선 — 독립 호출 / deps 교체 호출 | 둘 다 성공 (`fast-model-stub` / `unit-test-model`) | | 두 호출 모두 성공하면 ✅ |
