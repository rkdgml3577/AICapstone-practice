# followup.md — in-memory 세션 vs 파일 기반 영속 세션을 한 줄씩 확인하기

"서버가 재시작되면 대화 이력은 어떻게 되는가"를 두 가지 체크포인터로 직접 비교한다 —
in-memory dict에 저장하는 나이브 버전(재시작 = 새 인스턴스 = 전부 소실)과, SQLite 파일에
저장하는 개선 버전(재시작해도 같은 `checkpoint.db` 파일을 다시 열므로 그대로 유지). 두
스크립트 모두 "재시작"을 **체크포인터 인스턴스를 새로 만드는 것**으로 시뮬레이션한다.

## 필요한 파일

| 파일 | 역할 | 어느 단계에서 쓰이나 |
|---|---|---|
| `naive_memory_checkpointer.py` | MemorySaver처럼 in-memory dict에 저장 → 재시작 시뮬레이션(새 인스턴스) 후 복원 시도 | 1단계 |
| `improved_sqlite_checkpointer.py` | AsyncPostgresSaver처럼 외부 영속 저장소(SQLite 파일 `checkpoint.db`)에 저장 → 재시작 후에도 복원 성공 | 3단계 |

추가로 필요한 것: Python 3 (표준 라이브러리의 `sqlite3` 사용 — 패키지 설치가 전혀 없다).

## 무엇을 확인해야 하는가

| 대상 | 재시작 전 | 재시작 후 정상 패턴 |
|---|---|---|
| 나이브(in-memory) | 메시지 2건 저장 | 복원 결과 **`[]` (완전 소실)** |
| 개선(SQLite 파일) | 같은 메시지 2건 저장 | 복원 결과 **2건 그대로** + `checkpoint.db` 파일이 실제로 생김 |

> 두 버전이 같은 `thread_id=abc`, 같은 메시지 2건으로 시작한다 — 갈리는 것은 저장소가
> 프로세스 메모리 안에 있느냐, 프로세스 밖(파일)에 있느냐뿐이다. 출력은 결정적이다.

## 전체 흐름 시퀀스 다이어그램

아래 단계들을 한 줄씩 따라 하기 전에, 이 followup의 두 흐름 — **나이브**(1단계: in-memory
저장 → 재시작 → 소실)와 **개선**(2~3단계: SQLite 파일 저장 → 재시작 → 유지) — 을
고수준(무슨 일이 일어나는가) 다이어그램으로 먼저 조망한다.

<a id="naive-high"></a>

### 나이브 — 고수준

```mermaid
sequenceDiagram
    participant U as 학습자 (터미널)
    participant N as naive_memory_checkpointer.py
    participant M as in-memory dict (MemorySaver)

    U->>N: ① 나이브 스크립트 실행
    N->>M: ② thread_id=abc로 메시지 2건 저장
    M-->>N: ③ 저장된 메시지 2건 출력 (재시작 전)
    N->>N: ④ 재시작 시뮬레이션 — 체크포인터 인스턴스를 새로 생성
    N->>M: ⑤ 새 인스턴스에서 같은 thread_id=abc로 복원 시도
    M-->>N: ⑥ 복원 결과 `[]` 반환 — 새 인스턴스는 빈 dict로 시작
    Note over U: ⑦ 메시지 2건 → `[]` — 재시작 한 번에 대화 이력 완전 소실
```

| 번호 | 제목 | 내용 | 수행 주체 | 결과물/효과 | 기타 |
|---|---|---|---|---|---|
| ① | 스크립트 실행 | 나이브 버전을 실행 | 학습자 (터미널) | 저장 시나리오 시작 | followup 1단계 |
| ② | 메시지 저장 | `thread_id=abc`로 메시지 2건을 in-memory dict에 저장 | naive_memory_checkpointer.py | 재시작 전 상태 확보 | |
| ③ | 저장 결과 출력 | 저장된 메시지 2건을 출력 | in-memory dict | `['제 이름은 김영희입니다', '제 이름이 뭐였죠?']` | |
| ④ | 재시작 시뮬레이션 | 체크포인터 인스턴스를 새로 생성 | naive_memory_checkpointer.py | 메모리상의 dict도 함께 새로 생성됨 | 실제 프로세스 재시작을 흉내 |
| ⑤ | 복원 시도 | 같은 `thread_id=abc`로 복원을 시도 | naive_memory_checkpointer.py | 새 인스턴스에는 해당 키가 없음 | |
| ⑥ | 복원 결과 | 빈 목록 반환 | in-memory dict | `[]` | 이 실습의 관찰 포인트 |
| ⑦ | 소실 확인 | 재시작 전후 메시지 수를 비교 | 학습자 | in-memory 저장소의 한계 증거 | 최종 비교표 1행 |

<a id="improved-high"></a>

### 개선 — 고수준

```mermaid
sequenceDiagram
    participant U as 학습자 (터미널)
    participant I as improved_sqlite_checkpointer.py
    participant F as checkpoint.db (SQLite 파일)

    U->>F: ① 이전 실행 잔재 정리 (rm -f checkpoint.db)
    U->>I: ② 개선 스크립트 실행
    I->>F: ③ thread_id=abc로 메시지 2건을 파일에 저장
    F-->>I: ④ 저장된 메시지 2건 출력 (재시작 전)
    I->>I: ⑤ 재시작 시뮬레이션 — 체크포인터 인스턴스를 새로 생성
    I->>F: ⑥ 새 인스턴스가 같은 checkpoint.db 파일을 다시 열어 복원 시도
    F-->>I: ⑦ 복원 결과 메시지 2건 그대로 반환
    U->>F: ⑧ ls -la checkpoint.db로 파일 생성 확인 (8192 bytes)
    Note over U: ⑨ 메시지 2건 → 2건 그대로 — 상태가 프로세스 밖에 있어 재시작에도 살아남음
```

| 번호 | 제목 | 내용 | 수행 주체 | 결과물/효과 | 기타 |
|---|---|---|---|---|---|
| ① | 잔재 정리 | 이전 실행이 남긴 `checkpoint.db`를 삭제 | 학습자 (터미널) | 깨끗한 상태로 시작 | followup 2단계 |
| ② | 스크립트 실행 | 개선 버전을 실행 | 학습자 (터미널) | 저장 시나리오 시작 | followup 3단계 |
| ③ | 메시지 저장 | 같은 `thread_id=abc`로 메시지 2건을 SQLite 파일에 저장 | improved_sqlite_checkpointer.py | 나이브 ②와 동일한 입력 | |
| ④ | 저장 결과 출력 | 저장된 메시지 2건을 출력 | checkpoint.db | 나이브 ③과 동일한 값 | |
| ⑤ | 재시작 시뮬레이션 | 체크포인터 인스턴스를 새로 생성 | improved_sqlite_checkpointer.py | 나이브 ④와 동일한 시뮬레이션 방식 | 파일 경로는 그대로 유지 |
| ⑥ | 복원 시도 | 새 인스턴스가 같은 파일을 다시 열어 복원 시도 | improved_sqlite_checkpointer.py | 저장소가 프로세스 밖(파일)에 있어 내용이 살아 있음 | 나이브 ⑤와 대비되는 핵심 |
| ⑦ | 복원 결과 | 메시지 2건을 그대로 반환 | checkpoint.db | 재시작 전과 완전히 동일 | |
| ⑧ | 파일 확인 | `ls -la`로 파일이 실제 디스크에 있는지 확인 | 학습자 (터미널) | `checkpoint.db` 8192 bytes 존재 | 크기·날짜는 환경마다 다름 |
| ⑨ | 유지 확인 | 재시작 전후 메시지 수를 비교 | 학습자 | 외부 영속 저장소 패턴의 증거 | 최종 비교표 2·3행 |

### 두 흐름을 겹쳐 읽으면 드러나는 차이

두 흐름 모두 메시지 2건을 `thread_id=abc`로 저장(나이브 ②/개선 ③)한 뒤 체크포인터
인스턴스를 새로 만들어 재시작을 흉내 낸다(나이브 ④/개선 ⑤). 갈라지는 지점은 **그 상태가
어디에 있었는가**다. 나이브는 저장소가 프로세스 메모리 안의 dict(②)였기 때문에 재시작이
곧 빈 dict를 의미해 복원 결과가 `[]`(⑥)가 되고, 개선은 저장소가 프로세스 밖의
`checkpoint.db` 파일(③)이었기 때문에 새 인스턴스도 같은 파일을 다시 열어(⑥) 메시지
2건이 그대로 복원(⑦)된다. 개선 쪽의 ⑧파일 확인은 "상태가 정말 프로세스 밖에 있다"는
물증이다.

## 0단계 — 이동

```bash
cd wave12_stateless_session
```

## 1단계 — 나이브: in-memory 저장 → 재시작 → 소실

```bash
python3 naive_memory_checkpointer.py
```

**실행 결과 예시**:

```
[재시작 전] thread_id=abc 저장된 메시지: ['제 이름은 김영희입니다', '제 이름이 뭐였죠?']
[재시작 후] thread_id=abc 복원된 메시지: []
결과: 대화 이력이 완전히 소실되었다 (MemorySaver의 한계 재현됨)
```

재시작(새 인스턴스 생성) 한 번에 `thread_id=abc`의 이력이 `[]`가 됐다 — 사용자 입장에서는
"제 이름이 뭐였죠?"라고 물었던 대화가 통째로 증발한 것이다.

![in-memory 체크포인터가 재시작 시뮬레이션 후 thread_id=abc의 메시지 2건을 빈 목록으로 소실하는 터미널 실행 화면](image_followup/follow_01_naive_memory_lost.png)

## 2단계 — 이전 실행 잔재 정리

이전에 이 실습을 돌린 적이 있다면 남아 있는 SQLite 파일을 지우고 깨끗하게 시작한다.

```bash
rm -f checkpoint.db
```

(출력 없음 — 파일이 없어도 에러가 나지 않는다.)

## 3단계 — 개선: SQLite 파일 저장 → 재시작 → 유지

```bash
python3 improved_sqlite_checkpointer.py
ls -la checkpoint.db
```

**실행 결과 예시**:

```
[재시작 전] thread_id=abc 저장된 메시지: ['제 이름은 김영희입니다', '제 이름이 뭐였죠?']
[재시작 후] thread_id=abc 복원된 메시지: ['제 이름은 김영희입니다', '제 이름이 뭐였죠?']
결과: 대화 이력이 파일 기반 저장소 덕분에 그대로 유지되었다
-rw-r--r--  1 manure  staff  8192 Sep 17 21:12 checkpoint.db
```

같은 재시작 시뮬레이션인데 이번에는 2건이 그대로 복원됐다 — 새 인스턴스가 **같은
`checkpoint.db` 파일**을 다시 열기 때문이다. `ls`로 그 파일이 실제로 디스크에 생성된 것까지
확인한다(크기·날짜는 실행 환경마다 다르다). 상태가 프로세스 밖에 있으면 프로세스는 얼마든지
죽고 다시 떠도 된다 — 이것이 stateless 서버 + 외부 세션 저장소 패턴의 핵심이다.

![SQLite 파일 체크포인터가 재시작 시뮬레이션 후에도 메시지 2건을 그대로 복원하고 checkpoint.db 파일이 실제로 생성된 터미널 실행 화면](image_followup/follow_02_improved_sqlite_kept.png)

## 4단계 — 정리

데모를 언제든 다시 처음부터 돌릴 수 있도록 생성된 파일을 지운다.

```bash
rm -f checkpoint.db
```

## 최종 비교표

| 항목 | 이번 실행에서 캡처된 값 | 당신의 실행 결과 | 판정 기준 |
|---|---|---|---|
| 나이브 — 재시작 후 복원된 메시지 | `[]` | | 빈 목록이면 소실 재현 (❌) |
| 개선 — 재시작 후 복원된 메시지 | 2건 그대로 | | 재시작 전과 동일하면 ✅ |
| 개선 — `checkpoint.db` 존재 여부 | 생성됨 (8192 bytes) | | 파일이 실제로 생기면 "상태가 프로세스 밖에 있다"는 물증 |
