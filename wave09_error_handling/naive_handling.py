"""
나이브한 접근: 에러를 층 구분 없이 균일하게 다룬다 (무재시도 또는 무차별 재시도).

이 스크립트는 두 가지 극단을 동시에 보여준다.
1) flaky_call: 재시도 로직이 전혀 없다 — 첫 시도에서 실패하면 그대로 크래시(예외 전파).
   Transient error(일시적 오류)인데도 한 번 더 시도해볼 기회조차 주지 않는다.
2) permanent_fail_call: 반대로 "일단 안전하게 재시도해보자"는 식으로 에러 종류를
   구분하지 않고 3번을 무조건 재시도한다. ValueError는 절대 복구되지 않는 에러인데도
   재시도 사이에 대기 시간을 넣어 실제 시간을 낭비한다 — time.perf_counter()로
   그 낭비된 시간을 실측한다.
"""

import asyncio
import time

from flaky_tool import flaky_call, permanent_fail_call


async def naive_flaky():
    print("[나이브] flaky_call(fail_times=2) 호출 — 재시도 로직 없음, 딱 한 번만 await")
    counter = [0]
    try:
        result = await flaky_call(fail_times=2, call_counter=counter)
        print(f"[나이브] 성공: {result}")
    except asyncio.TimeoutError as e:
        # 실제 나이브 코드라면 여기서 그대로 예외가 전파되어 프로그램/요청이 크래시한다.
        # 데모 스크립트가 이어서 실행되도록 여기서만 잡아 크래시 상황을 로그로 보여준다.
        print(f"[나이브] 크래시: 재시도 없이 TimeoutError가 그대로 전파됨 -> {type(e).__name__}: {e}")
        print("[나이브] (실제 서비스라면 이 지점에서 요청이 그대로 실패 응답 없이 죽는다)")


async def naive_blind_retry_permanent():
    print()
    print("[나이브] permanent_fail_call() — 에러 종류를 구분하지 않고 무조건 3번 재시도")
    start = time.perf_counter()
    fixed_delay = 0.5  # 나이브 접근: transient/permanent 구분 없이 고정 지연 재시도
    for attempt in range(1, 4):
        try:
            await permanent_fail_call()
            print(f"  시도 {attempt}: 성공")
            break
        except Exception as e:
            print(f"  시도 {attempt}: 실패 ({type(e).__name__}: {e}) - 그래도 대기 후 재시도")
            if attempt < 3:
                await asyncio.sleep(fixed_delay)
    elapsed = time.perf_counter() - start
    print(
        f"[나이브] 결론: ValueError는 절대 성공하지 않는 에러인데 3번 다 재시도함 "
        f"-> 실측 낭비 시간 {elapsed:.4f}초 (time.perf_counter() 기준)"
    )


async def main():
    print("### 나이브 데모 1: Transient error인데도 재시도 없이 즉시 크래시 ###")
    await naive_flaky()

    print()
    print("### 나이브 데모 2: Non-transient error인데도 구분 없이 블라인드 재시도 ###")
    await naive_blind_retry_permanent()


if __name__ == "__main__":
    asyncio.run(main())
