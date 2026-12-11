# followup.md — 에러를 구분 없이 다루기 vs Transient만 백오프 재시도를 한 줄씩 확인하기

에러 처리의 두 가지 실패 유형과 그 해법을 직접 실행해 비교한다. 나이브 버전은 (1) 잠깐
기다리면 성공할 일시적(Transient) 에러를 재시도 없이 그대로 크래시시키고, (2) 절대 성공할
수 없는 영구적(Non-transient) 에러를 구분 없이 3번이나 재시도해 시간을 낭비한다. 개선
버전은 `TimeoutError`만 exponential backoff로 재시도하고 그 외(`ValueError` 등)는 즉시
실패시킨다 — 모든 시간은 `time.perf_counter()`로 실측된다.

## 필요한 파일

| 파일 | 역할 | 어느 단계에서 쓰이나 |
|---|---|---|
| `flaky_tool.py` | 처음 2번은 `TimeoutError`를 던지고 3번째에 성공하는 flaky 도구 + 항상 `ValueError`를 던지는 영구 실패 도구 | 1~2단계 (간접) |
| `naive_handling.py` | 재시도 없음(Transient 크래시) + 에러 구분 없는 블라인드 3회 재시도(영구 에러에 시간 낭비) | 1단계 |
| `improved_with_retry.py` | `with_retry()` — `TimeoutError`만 exponential backoff(0.5초→1.5초) 재시도, 그 외 즉시 실패 | 2단계 |

추가로 필요한 것: Python 3, `uv`. 표준 라이브러리만 사용하므로 `uv venv`로 만든
가상환경에 별도 패키지를 설치할 필요는 없다 — 실행 환경만 프로젝트별로 격리해서 쓴다.

## 무엇을 확인해야 하는가

| 에러 종류 | 나이브의 처리 | 개선의 처리 |
|---|---|---|
| Transient (`TimeoutError`, 2번 실패 후 성공하는 도구) | 재시도 없음 → **1번 실패에 그대로 크래시** | backoff 재시도 → **3번째 시도에 성공** (약 2.0초 대기 포함) |
| Non-transient (`ValueError`, 절대 성공 불가) | 구분 없이 3회 재시도 → **약 1.0초 낭비** | **즉시 실패** (elapsed ≈ 0초) + 사용자용 메시지 분리 |

> 경과 시간은 `time.perf_counter()` 실측값이라 소수점 이하 자릿수는 실행마다 조금씩
> 다르다. **숫자 자체가 아니라 "약 1.0초 낭비 / 약 2.0초(=0.5+1.5 backoff) / 거의 0초"
> 라는 패턴**을 비교하라.

## 전체 흐름 시퀀스 다이어그램

0단계를 거쳐 1~2단계를 직접 치기 전에, 이 문서의 두 흐름 — **나이브**(1단계: 에러 종류
구분 없이 처리)와 **개선**(2단계: `TimeoutError`만 backoff 재시도) — 을 고수준 다이어그램으로
먼저 조망한다.

<a id="naive-high"></a>

### 나이브 (에러 구분 없음, 1단계) — 고수준

```mermaid
sequenceDiagram
    participant U as 학습자 (터미널)
    participant N as naive_handling.py
    participant F as flaky_tool.py

    U->>N: ① naive_handling.py 실행
    N->>F: ② 데모1 — flaky_call(fail_times=2)을 재시도 없이 단 1회만 await
    F--xN: ③ 1번째 시도에서 TimeoutError 발생 → 재시도 없이 그대로 크래시
    N->>F: ④ 데모2 — permanent_fail_call() 호출, 에러 구분 없이 3회 블라인드 재시도 시작
    loop 시도 3회
        F--xN: ⑤ 매번 ValueError 발생 — 그래도 구분 없이 대기 후 재시도
    end
    N-->>U: ⑥ 실측 낭비 시간 ≈1.0024초 출력
    Note over U: ⑦ 정확히 반대의 실수 — Transient는 즉시 포기(③), 영구는 끝까지 집착(⑤)
```

| 번호 | 제목 | 내용 | 수행 주체 | 결과물/효과 | 기타 |
|---|---|---|---|---|---|
| ① | 스크립트 실행 | 나이브 버전 실행 | 학습자 (터미널) | 두 데모 순차 시작 | 1단계 |
| ② | Transient 호출 | `flaky_call`을 재시도 로직 없이 단 1회만 await | naive_handling.py | flaky_tool.py 호출 | 데모 1 |
| ③ | 즉시 크래시 | 첫 시도의 `TimeoutError`가 그대로 전파되어 크래시 | flaky_tool.py → naive_handling.py | 재시도 없이 실패 | 한 번만 더 기다리면 성공했을 에러 |
| ④ | 영구 에러 호출 | `permanent_fail_call`을 에러 종류 구분 없이 3회 재시도 시작 | naive_handling.py | flaky_tool.py 반복 호출 | 데모 2 |
| ⑤ | 블라인드 재시도 | 매 시도 `ValueError`가 나도 구분 없이 대기 후 재시도 (3회) | flaky_tool.py → naive_handling.py | 시간만 낭비 | 절대 성공 못 하는 에러 |
| ⑥ | 낭비 시간 출력 | 3회 재시도에 걸린 실측 시간 출력 | naive_handling.py | `실측 낭비 시간 1.0024초` | `time.perf_counter()` 기준 |
| ⑦ | 패턴 확인 | 두 데모가 정반대 실수를 보임을 확인 | 학습자 | 에러 구분 없는 처리의 증거 | 최종 비교표 1·2행 |

<a id="improved-high"></a>

### 개선 (Transient만 backoff 재시도, 2단계) — 고수준

```mermaid
sequenceDiagram
    participant U as 학습자 (터미널)
    participant I as improved_with_retry.py
    participant F as flaky_tool.py

    U->>I: ① improved_with_retry.py 실행
    I->>F: ② 데모1 — with_retry(flaky_call, fail_times=2) 호출
    F--xI: ③ 시도 1 TimeoutError → 0.5초 backoff 대기 후 재시도
    F--xI: ④ 시도 2 TimeoutError → 1.5초 backoff 대기 후 재시도
    F-->>I: ⑤ 시도 3 성공 — 실측 elapsed 2.0018초
    I->>F: ⑥ 데모2 — with_retry(permanent_fail_call) 호출
    F--xI: ⑦ ValueError 감지 — 재시도 없이 즉시 실패 (elapsed 0.0000초)
    I-->>U: ⑧ 내부 에러 message와 사용자 노출 메시지를 분리해 출력
    Note over U: ⑨ 에러 종류로 재시도 여부를 가른 결과 — Transient만 구제, 영구는 즉시 포기
```

| 번호 | 제목 | 내용 | 수행 주체 | 결과물/효과 | 기타 |
|---|---|---|---|---|---|
| ① | 스크립트 실행 | 개선 버전 실행 | 학습자 (터미널) | 두 데모 순차 시작 | 2단계 |
| ② | Transient 호출 | `flaky_call`을 `with_retry`로 감싸 호출 | improved_with_retry.py | flaky_tool.py 호출 | 데모 1 |
| ③ | backoff 1차 | 시도 1 `TimeoutError` 감지 → 0.5초 대기 후 재시도 | flaky_tool.py → improved_with_retry.py | exponential backoff 시작 | |
| ④ | backoff 2차 | 시도 2 `TimeoutError` 감지 → 1.5초 대기 후 재시도 | flaky_tool.py → improved_with_retry.py | 누적 대기 2.0초 | |
| ⑤ | 재시도 성공 | 시도 3에서 성공 | flaky_tool.py → improved_with_retry.py | `elapsed=2.0018초` | 나이브 ③과 달리 복구됨 |
| ⑥ | 영구 에러 호출 | `permanent_fail_call`을 `with_retry`로 감싸 호출 | improved_with_retry.py | flaky_tool.py 호출 | 데모 2 |
| ⑦ | 즉시 실패 | `ValueError`는 Transient가 아니므로 재시도 없이 바로 실패 | flaky_tool.py → improved_with_retry.py | `elapsed=0.0000초` | 나이브 ⑤와 달리 시간 낭비 없음 |
| ⑧ | 메시지 분리 출력 | 내부 메시지와 사용자 노출 메시지를 분리해 출력 | improved_with_retry.py | 사용자용 메시지 노출 | |
| ⑨ | 패턴 확인 | 에러 종류별로 처리가 갈림을 확인 | 학습자 | 선택적 재시도의 증거 | 최종 비교표 3·4행 |

### 두 흐름을 겹쳐 읽으면 드러나는 차이

두 흐름 모두 같은 두 도구(`flaky_tool.py`의 `flaky_call`/`permanent_fail_call`)를 그대로
재사용한다(②). 갈라지는 지점은 에러가 발생했을 때 재시도할지를 **에러 종류로 판단하는가**다.
나이브는 그 판단 자체가 없어 Transient(③)는 즉시 포기하고 영구(④⑤)에는 끝까지 집착하지만,
개선은 `TimeoutError`만 backoff로 구제(③④⑤)하고 `ValueError`는 즉시 포기(⑥⑦)한다. 그
결과 실측 시간도 정반대로 바뀐다 — 나이브의 "약 1초 낭비"(⑥)가 개선에서는 "거의 0초"(⑦)로,
나이브의 "크래시"(③)가 개선에서는 "약 2초 뒤 성공"(⑤)으로 바뀐다.

## 0단계 — 이동 및 준비

```bash
cd wave09_error_handling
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

## 1단계 — 나이브: 두 에러를 정확히 반대로 다룬다

```bash
python3 naive_handling.py
```

**실행 결과 예시**:

```
### 나이브 데모 1: Transient error인데도 재시도 없이 즉시 크래시 ###
[나이브] flaky_call(fail_times=2) 호출 — 재시도 로직 없음, 딱 한 번만 await
[나이브] 크래시: 재시도 없이 TimeoutError가 그대로 전파됨 -> TimeoutError: transient timeout on attempt 1 (fail_times=2)
[나이브] (실제 서비스라면 이 지점에서 요청이 그대로 실패 응답 없이 죽는다)

### 나이브 데모 2: Non-transient error인데도 구분 없이 블라인드 재시도 ###

[나이브] permanent_fail_call() — 에러 종류를 구분하지 않고 무조건 3번 재시도
  시도 1: 실패 (ValueError: permanent failure: invalid arguments — retrying will never help) - 그래도 대기 후 재시도
  시도 2: 실패 (ValueError: permanent failure: invalid arguments — retrying will never help) - 그래도 대기 후 재시도
  시도 3: 실패 (ValueError: permanent failure: invalid arguments — retrying will never help) - 그래도 대기 후 재시도
[나이브] 결론: ValueError는 절대 성공하지 않는 에러인데 3번 다 재시도함 -> 실측 낭비 시간 1.0024초 (time.perf_counter() 기준)
```

두 데모가 정확히 반대의 실수를 보여준다 — 한 번만 더 기다리면 성공할 도구는 즉시
포기했고(데모 1), 몇 번을 다시 불러도 절대 성공 못 할 도구는 1초 넘게 붙잡고
재시도했다(데모 2).

![나이브 버전이 Transient TimeoutError는 재시도 없이 크래시시키고, 영구 ValueError는 3번 블라인드 재시도해 약 1초를 낭비하는 터미널 실행 화면](image_followup/follow_01_naive_handling.png)

## 2단계 — 개선: 에러 종류로 재시도 여부를 가른다

```bash
python3 improved_with_retry.py
```

**실행 결과 예시**:

```
### 개선 데모 1: Transient error -> backoff 재시도 후 복구 ###
[개선] with_retry(flaky_call, fail_times=2) — Transient error만 backoff 재시도
  [with_retry] TimeoutError 감지 (시도 1/3) -> 0.5초 대기 후 재시도 (exponential backoff)
  [with_retry] TimeoutError 감지 (시도 2/3) -> 1.5초 대기 후 재시도 (exponential backoff)
[개선] 성공: tool succeeded on attempt 3 (실측 elapsed=2.0018초 — 0.5초+1.5초 backoff 대기가 실제로 포함됨)

### 개선 데모 2: Non-transient error -> 즉시 실패, 시간 낭비 없음 ###

[개선] with_retry(permanent_fail_call) — ValueError는 재시도 없이 즉시 실패
[개선] 즉시 실패: TOOL_EXECUTION_ERROR - permanent failure: invalid arguments — retrying will never help (실측 elapsed=0.0000초 — 재시도/대기 없이 바로 실패했으므로 거의 0에 가까움)
[개선] 사용자 노출 메시지: 'permanent_tool' 도구가 일시적으로 사용 불가합니다. (내부 message와 분리됨)
```

나이브가 크래시시켰던 flaky 도구는 backoff(0.5초 → 1.5초)를 거쳐 3번째 시도에
성공했고, 나이브가 1초를 낭비했던 영구 실패 도구는 `ValueError`를 보자마자 즉시
실패했다(elapsed ≈ 0초). 마지막 줄처럼 내부 에러 message와 사용자 노출 메시지를 분리하는
것까지가 개선의 범위다.

![개선 버전이 TimeoutError만 0.5초→1.5초 exponential backoff로 재시도해 3번째에 성공하고, ValueError는 elapsed 0초로 즉시 실패시키는 터미널 실행 화면](image_followup/follow_02_improved_with_retry.png)

## 최종 비교표

| 항목 | 이번 실행에서 캡처된 값 | 당신의 실행 결과 | 판정 기준 |
|---|---|---|---|
| 나이브 — flaky 도구(Transient) | 시도 1에서 크래시 | | 재시도 없이 죽으면 문제 재현 (❌) |
| 나이브 — 영구 실패 도구 낭비 시간 | 1.0024초 | | 약 1초 안팎이면 블라인드 재시도 낭비 재현 (❌) |
| 개선 — flaky 도구 결과 / elapsed | attempt 3 성공 / 2.0018초 | | 성공 + 약 2초(backoff 0.5+1.5 포함)면 ✅ |
| 개선 — 영구 실패 도구 elapsed | 0.0000초 | | 거의 0초로 즉시 실패하면 ✅ |
