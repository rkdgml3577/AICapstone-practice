"""
개선: asyncio.gather로 병렬 실행 (Wave 10b '개선된 접근' 재현)

동일한 4개의 독립적인 research task를 asyncio.gather로 동시에 실행한다.
전체 소요 시간은 task들의 합이 아니라, 가장 오래 걸리는 단일 task 수준
(약 1.5초)으로 단축된다.

여기에 5번째 task로 "일부러 실패하는 task"를 추가해, Wave 9에서 확립한
task 단위 에러 격리가 asyncio.gather 하에서도 유지되는지 확인한다.
각 task를 run_single_task 코루틴 안에서 try/except로 감싸는 방식으로
격리한다 (return_exceptions=True 없이도, 개별 task가 예외를 삼키고
"failed" 결과를 반환하므로 gather 전체가 죽지 않는다).
"""

import asyncio
import time

from mock_research_task import run_research_task, run_research_task_that_fails

TASKS = [
    ("task-1", 1.0),
    ("task-2", 1.2),
    ("task-3", 0.8),
    ("task-4", 1.5),
]

# Wave 9 에러 격리 데모용: 반드시 실패하는 5번째 task (0.5초 후 예외 발생)
FAILING_TASK = ("task-5-fail", 0.5)


async def run_single_task(task_id: str, duration: float, should_fail: bool = False) -> dict:
    """개별 task를 try/except로 감싸 에러를 격리한다 (Wave 9 패턴 유지)."""
    try:
        if should_fail:
            return await run_research_task_that_fails(task_id, duration)
        return await run_research_task(task_id, duration)
    except RuntimeError as e:
        return {
            "task_id": task_id,
            "status": "failed",
            "error_message": str(e),
        }


async def execute_all_research_tasks_node() -> list[dict]:
    """asyncio.gather로 모든 task를 동시에 실행한다 (Fan-out/Fan-in)."""
    coros = [run_single_task(task_id, duration) for task_id, duration in TASKS]
    coros.append(run_single_task(FAILING_TASK[0], FAILING_TASK[1], should_fail=True))
    results = await asyncio.gather(*coros)
    return results


async def main() -> None:
    start = time.perf_counter()
    results = await execute_all_research_tasks_node()
    elapsed = time.perf_counter() - start

    for r in results:
        if r["status"] == "completed":
            print(f"  - {r['result']}")
        else:
            print(f"  - [FAILED] {r['task_id']}: {r['error_message']} (다른 task는 정상 진행됨)")

    max_duration = max(d for _, d in TASKS + [FAILING_TASK])
    print(f"\n[개선: asyncio.gather 병렬 실행] task 개수: {len(TASKS) + 1} (실패 유도 1개 포함)")
    print(f"[개선: asyncio.gather 병렬 실행] 가장 긴 단일 task 소요 시간(이론값): {max_duration:.1f}초")
    print(f"[개선: asyncio.gather 병렬 실행] 실제 측정 총 소요 시간: {elapsed:.2f}초")

    failed = [r for r in results if r["status"] == "failed"]
    completed = [r for r in results if r["status"] == "completed"]
    print(f"[개선: asyncio.gather 병렬 실행] 성공 {len(completed)}개 / 실패 {len(failed)}개 "
          f"→ 한 task 실패가 나머지 결과를 날리지 않음 (task 단위 에러 격리 확인)")


if __name__ == "__main__":
    asyncio.run(main())
