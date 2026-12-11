"""
Wave 10b 실습용 mock research task.

실제 research_agent.ainvoke(...) 호출 대신, asyncio.sleep(duration)으로
"이 task가 실제로 duration 초 만큼 걸린다"는 상황을 그대로 재현한다.
표준 라이브러리(asyncio)만 사용한다.
"""

import asyncio


async def run_research_task(task_id: str, duration: float) -> dict:
    """research task 하나를 흉내낸다: duration초 동안 실제로 대기한 뒤 결과를 반환한다."""
    await asyncio.sleep(duration)
    return {
        "task_id": task_id,
        "status": "completed",
        "duration": duration,
        "result": f"[{task_id}] {duration:.1f}초짜리 research 결과 (mock)",
    }


async def run_research_task_that_fails(task_id: str, duration: float) -> dict:
    """Wave 9의 에러 격리 데모용: duration초 대기 후 항상 예외를 던지는 task."""
    await asyncio.sleep(duration)
    raise RuntimeError(f"[{task_id}] research task 강제 실패 (에러 격리 데모용)")
