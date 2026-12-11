"""
개선된 접근: 진화관점(12) Wave 9 / 개념맵(11) Ch9의 with_retry를 그대로 구현한다.

- asyncio.TimeoutError(Transient error)만 잡아서 exponential backoff로 재시도한다.
  delay는 0.5초에서 시작해 매 재시도마다 3배씩 늘어난다 (0.5 -> 1.5 -> 4.5 ...).
- 그 외의 예외(예: permanent_fail_call의 ValueError)는 재시도 없이 즉시 ToolError로
  변환해 실패를 인정한다 — 복구 불가능한 에러에 시간을 낭비하지 않는다.

이 스크립트는 두 케이스 모두 time.perf_counter()로 실제 경과 시간을 측정해 출력한다:
1) flaky_call: 재시도를 거쳐 결국 성공 -> 실측 elapsed는 backoff 대기 시간만큼 걸린다.
2) permanent_fail_call: 재시도 없이 즉시 실패 -> 실측 elapsed는 0에 가깝다.
"""

import asyncio
import time

from flaky_tool import flaky_call, permanent_fail_call


class ToolError(Exception):
    """Tool Layer 에러. 원본 개념맵(11) Ch9의 ToolError를 단순화한 버전."""

    def __init__(self, code: str, message: str, tool_name: str):
        self.code = code
        self.tool_name = tool_name
        self.user_message = f"'{tool_name}' 도구가 일시적으로 사용 불가합니다."
        super().__init__(message)


async def with_retry(func, max_retries=2, initial_delay=0.5, tool_name="unknown"):
    """개념맵(11) Ch9 / 진화관점(12) Wave 9의 with_retry를 그대로 구현."""
    delay = initial_delay
    for attempt in range(max_retries + 1):
        try:
            return await func()
        except asyncio.TimeoutError as e:  # Transient error만 재시도
            if attempt < max_retries:
                print(
                    f"  [with_retry] TimeoutError 감지 (시도 {attempt + 1}/{max_retries + 1}) "
                    f"-> {delay}초 대기 후 재시도 (exponential backoff)"
                )
                await asyncio.sleep(delay)
                delay *= 3  # 0.5 -> 1.5 -> 4.5
                continue
            raise ToolError(
                code="TOOL_TIMEOUT_AFTER_RETRY",
                message=str(e),
                tool_name=tool_name,
            )
        except Exception as e:  # 그 외는 즉시 실패 인정 (재시도하지 않음)
            raise ToolError(
                code="TOOL_EXECUTION_ERROR",
                message=str(e),
                tool_name=tool_name,
            )
    # max_retries가 0인 경우 등 방어적 종료 (도달하지 않는 것이 정상)
    raise ToolError(code="TOOL_TIMEOUT_AFTER_RETRY", message="unreachable", tool_name=tool_name)


async def improved_flaky():
    print("[개선] with_retry(flaky_call, fail_times=2) — Transient error만 backoff 재시도")
    counter = [0]
    start = time.perf_counter()
    result = await with_retry(
        lambda: flaky_call(fail_times=2, call_counter=counter),
        max_retries=2,
        initial_delay=0.5,
        tool_name="flaky_tool",
    )
    elapsed = time.perf_counter() - start
    print(
        f"[개선] 성공: {result} "
        f"(실측 elapsed={elapsed:.4f}초 — 0.5초+1.5초 backoff 대기가 실제로 포함됨)"
    )


async def improved_permanent():
    print()
    print("[개선] with_retry(permanent_fail_call) — ValueError는 재시도 없이 즉시 실패")
    start = time.perf_counter()
    try:
        await with_retry(
            permanent_fail_call,
            max_retries=2,
            initial_delay=0.5,
            tool_name="permanent_tool",
        )
    except ToolError as e:
        elapsed = time.perf_counter() - start
        print(
            f"[개선] 즉시 실패: {e.code} - {e} "
            f"(실측 elapsed={elapsed:.4f}초 — 재시도/대기 없이 바로 실패했으므로 거의 0에 가까움)"
        )
        print(f"[개선] 사용자 노출 메시지: {e.user_message} (내부 message와 분리됨)")


async def main():
    print("### 개선 데모 1: Transient error -> backoff 재시도 후 복구 ###")
    await improved_flaky()

    print()
    print("### 개선 데모 2: Non-transient error -> 즉시 실패, 시간 낭비 없음 ###")
    await improved_permanent()


if __name__ == "__main__":
    asyncio.run(main())
