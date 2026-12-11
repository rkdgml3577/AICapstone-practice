"""
Wave 9(Error Handling) 실습용 도구 함수 모음.

- flaky_call: 일시적 네트워크 장애(Transient error)를 흉내낸다.
  처음 fail_times번은 asyncio.TimeoutError를 던지고, 그 이후에는 성공한다.
  call_counter는 호출 측이 넘겨주는 mutable list([0])로, 호출 횟수를 추적한다.
- permanent_fail_call: 재시도해도 절대 해결되지 않는 오류(Non-transient error)를 흉내낸다.
  항상 일반 ValueError를 던진다 — asyncio.TimeoutError가 아니므로 with_retry가
  재시도 대상으로 삼지 않아야 하는 케이스다.
"""

import asyncio


async def flaky_call(fail_times: int, call_counter: list):
    """처음 fail_times번은 asyncio.TimeoutError, 그 이후에는 성공하는 비동기 호출."""
    call_counter[0] += 1
    attempt_no = call_counter[0]
    if attempt_no <= fail_times:
        raise asyncio.TimeoutError(
            f"transient timeout on attempt {attempt_no} (fail_times={fail_times})"
        )
    return f"tool succeeded on attempt {attempt_no}"


async def permanent_fail_call():
    """항상 실패하는 비-일시적(non-transient) 오류. 재시도로 해결되지 않는다."""
    raise ValueError("permanent failure: invalid arguments — retrying will never help")
