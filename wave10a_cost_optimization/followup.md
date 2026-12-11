# followup.md — 모든 단계 고품질 모델 vs 분류만 저비용 모델 분리를 한 줄씩 확인하기

파이프라인의 모든 단계(라우팅 분류·research·writing)에 고품질 모델 단가를 적용하는
나이브 버전과, "짧고 정형적인 분류 단계"만 저비용 모델로 분리하는 개선 버전의 비용을
직접 계산해 비교한다. 토큰 수는 그대로 두고 **단계별 모델 단가만** 바꿨을 때 총비용이
얼마나 줄어드는지 실측 계산으로 확인한다.

## 필요한 파일

| 파일 | 역할 | 어느 단계에서 쓰이나 |
|---|---|---|
| `pricing.py` | fast_llm/quality_llm의 1K 토큰당 예시 단가와 비용 계산 함수 — 두 스크립트가 공유 | 1~2단계 (간접) |
| `naive_all_quality.py` | 세 단계 모두 quality_llm 단가로 계산 | 1단계 |
| `improved_split_models.py` | routing_classification만 fast_llm 단가로 분리해 계산 + 나이브 대비 절감률 출력 | 2단계 |

추가로 필요한 것: Python 3, `uv`. 표준 라이브러리만 사용하므로 `uv venv`로 만든
가상환경에 별도 패키지를 설치할 필요는 없다 — 실행 환경만 프로젝트별로 격리해서 쓴다.

## 무엇을 확인해야 하는가

| 대상 | 정상 패턴 |
|---|---|
| 나이브 | 3개 단계 전부 `$0.005/1K` 단가 → 총 `$0.013500` |
| 개선 | 분류 단계만 `$0.00015/1K`로 교체 → 총 `$0.012530`, **절감률 7.19%** |

> 단가와 토큰 수가 코드에 고정된 예시 값이라 출력은 실행할 때마다 동일하다. 절감률이
> 크지 않아 보이는 것도 관찰 포인트다 — 분류 단계는 토큰이 200개뿐이라, **"토큰이 많은
> 단계가 아니라 호출 빈도·단가 배율이 큰 단계를 노려야 한다"**는 감각을 얻는 것이 목적이다
> (fast_llm 단가는 quality_llm의 1/33 수준이다).

## 전체 흐름 시퀀스 다이어그램

0단계를 거쳐 1~2단계를 직접 치기 전에, 이 문서의 두 흐름 — **나이브**(1단계: 모든 단계
고품질 모델)와 **개선**(2단계: 분류 단계만 저비용 모델로 분리) — 을 고수준 다이어그램으로
먼저 조망한다.

<a id="naive-high"></a>

### 나이브 (모든 단계 고품질 모델, 1단계) — 고수준

```mermaid
sequenceDiagram
    participant U as 학습자 (터미널)
    participant N as naive_all_quality.py
    participant P as pricing.py

    U->>N: ① naive_all_quality.py 실행
    N->>P: ② routing_classification(200 tokens)을 quality_llm 단가로 계산
    N->>P: ③ research(1500 tokens)를 quality_llm 단가로 계산
    N->>P: ④ writing(1000 tokens)을 quality_llm 단가로 계산
    N-->>U: ⑤ 세 비용을 합산한 총비용 $0.013500 출력
    Note over U: ⑥ "예/아니오 수준의 분류"인 routing_classification까지 고품질 단가를 그대로 물림
```

| 번호 | 제목 | 내용 | 수행 주체 | 결과물/효과 | 기타 |
|---|---|---|---|---|---|
| ① | 스크립트 실행 | 나이브 버전 실행 | 학습자 (터미널) | 세 단계 비용 계산 시작 | 1단계 |
| ② | 분류 비용 계산 | `routing_classification`(200 tokens)을 quality_llm 단가로 계산 | naive_all_quality.py → pricing.py | `$0.001000` | 분류도 고품질 단가 적용 |
| ③ | research 비용 계산 | `research`(1500 tokens)를 quality_llm 단가로 계산 | naive_all_quality.py → pricing.py | `$0.007500` | |
| ④ | writing 비용 계산 | `writing`(1000 tokens)을 quality_llm 단가로 계산 | naive_all_quality.py → pricing.py | `$0.005000` | |
| ⑤ | 총비용 출력 | 세 단계 비용을 합산해 출력 | naive_all_quality.py | `총 비용(나이브): $0.013500` | |
| ⑥ | 패턴 확인 | 짧고 정형적인 분류 단계까지 고품질 단가가 적용됨을 확인 | 학습자 | 비용 낭비의 증거 | 최종 비교표 1행 |

<a id="improved-high"></a>

### 개선 (분류 단계만 저비용 모델로 분리, 2단계) — 고수준

```mermaid
sequenceDiagram
    participant U as 학습자 (터미널)
    participant I as improved_split_models.py
    participant P as pricing.py

    U->>I: ① improved_split_models.py 실행
    I->>P: ② routing_classification(200 tokens)을 fast_llm 단가로 계산 (quality_llm의 1/33)
    I->>P: ③ research(1500 tokens)는 그대로 quality_llm 단가로 계산
    I->>P: ④ writing(1000 tokens)도 그대로 quality_llm 단가로 계산
    I->>P: ⑤ 비교용으로 나이브 총비용을 재계산
    I-->>U: ⑥ 총비용 $0.012530 + 절감률 7.19% 출력
    Note over U: ⑦ 바뀐 건 분류 단계 단가 한 줄뿐인데 총비용이 줄어듦
```

| 번호 | 제목 | 내용 | 수행 주체 | 결과물/효과 | 기타 |
|---|---|---|---|---|---|
| ① | 스크립트 실행 | 개선 버전 실행 | 학습자 (터미널) | 세 단계 비용 계산 시작 | 2단계 |
| ② | 분류 비용 계산(분리) | `routing_classification`(200 tokens)을 fast_llm 단가로 계산 | improved_split_models.py → pricing.py | `$0.000030` | 나이브 ②와 달리 저비용 모델 사용 |
| ③ | research 비용 계산 | `research`(1500 tokens)를 quality_llm 단가로 계산 (변경 없음) | improved_split_models.py → pricing.py | `$0.007500` | 나이브 ③과 동일 |
| ④ | writing 비용 계산 | `writing`(1000 tokens)을 quality_llm 단가로 계산 (변경 없음) | improved_split_models.py → pricing.py | `$0.005000` | 나이브 ④와 동일 |
| ⑤ | 나이브 재계산 | 절감률 계산을 위해 나이브 총비용을 비교용으로 재계산 | improved_split_models.py | `총 비용(나이브, 비교용 재계산): $0.013500` | |
| ⑥ | 총비용·절감률 출력 | 개선 총비용과 절감률을 출력 | improved_split_models.py | `$0.012530`, `절감률 7.19%` | |
| ⑦ | 패턴 확인 | 분류 단가 한 줄만 바꿔 총비용이 줄었음을 확인 | 학습자 | 모델 분리 전략의 증거 | 최종 비교표 2~4행 |

### 두 흐름을 겹쳐 읽으면 드러나는 차이

두 흐름 모두 같은 세 단계(②~④)를 거치고, research/writing 계산(나이브 ③④/개선 ③④)은
완전히 동일하다. 갈라지는 지점은 분류 단계(②) 하나뿐이다 — 나이브는 이 단계에도
quality_llm 단가를 그대로 적용해 `$0.001000`이 되고, 개선은 같은 단계를 fast_llm 단가로
바꿔 `$0.000030`(약 1/33)으로 낮춘다. 그 결과 총비용은 나이브 ⑤의 `$0.013500`에서 개선
⑥의 `$0.012530`으로, 토큰 수는 하나도 바꾸지 않고 7.19% 줄어든다.

## 0단계 — 이동 및 준비

```bash
cd wave10a_cost_optimization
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

## 1단계 — 나이브: 모든 단계가 고품질 모델 단가

```bash
python3 naive_all_quality.py
```

**실행 결과 예시**:

```
[나이브] 모든 단계가 quality_llm 단가를 사용
  quality_llm 단가: $0.005 / 1K tokens (예시 단가)

  - routing_classification  :   200 tokens -> $0.001000
  - research                :  1500 tokens -> $0.007500
  - writing                 :  1000 tokens -> $0.005000

  총 비용(나이브): $0.013500
NAIVE_TOTAL_COST=0.01350000
```

"예/아니오 수준의 분류"인 routing_classification(200 tokens)까지 research/writing과 같은
고품질 단가를 물고 있다.

## 2단계 — 개선: 분류 단계만 저비용 모델로 분리

```bash
python3 improved_split_models.py
```

**실행 결과 예시**:

```
[개선] 라우팅/분류 단계만 fast_llm 단가로 분리
  fast_llm 단가:    $0.00015 / 1K tokens (예시 단가)
  quality_llm 단가: $0.005 / 1K tokens (예시 단가)

  - routing_classification  :   200 tokens (fast_llm   ) -> $0.000030
  - research                :  1500 tokens (quality_llm) -> $0.007500
  - writing                 :  1000 tokens (quality_llm) -> $0.005000

  총 비용(개선):   $0.012530
  총 비용(나이브, 비교용 재계산): $0.013500

  비용 절감률: 7.19% (나이브 대비)
IMPROVED_TOTAL_COST=0.01253000
REDUCTION_PCT=7.1852
```

바뀐 것은 단 한 줄 — 분류 단계의 단가가 `$0.001000 → $0.000030`(약 1/33)이 됐다.
research/writing 품질은 건드리지 않고도 총비용이 7.19% 줄었다. 분류 요청의 비중이 큰
실서비스일수록(모든 요청이 분류를 거치므로) 이 절감은 요청 수에 비례해 커진다.

두 계산을 연이어 실행한 실제 화면:

![세 단계 모두 quality_llm 단가인 나이브 총비용 $0.013500과, 분류 단계만 fast_llm으로 분리해 $0.012530(절감률 7.19%)이 된 개선 계산이 함께 보이는 터미널 화면](image_followup/follow_01_cost_split.png)

## 최종 비교표

| 항목 | 이번 실행에서 캡처된 값 | 당신의 실행 결과 | 판정 기준 |
|---|---|---|---|
| 나이브 총비용 | $0.013500 | | — |
| 개선 총비용 | $0.012530 | | 나이브보다 작으면 ✅ |
| 분류 단계 비용 (나이브 → 개선) | $0.001000 → $0.000030 | | 분류 단계만 약 1/33로 줄면 모델 분리 확인 |
| 절감률 | 7.19% | | — |
