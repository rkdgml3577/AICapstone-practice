"""
나이브: current_task_index로 하나씩 순차 실행 (Wave 10b '나이브한 접근' 재현)

4개의 독립적인 research task를 for-loop 안에서 await로 하나씩 실행한다.
task들이 서로 아무 관계가 없는데도, 앞 task가 끝나야 다음 task가 시작되므로
전체 소요 시간은 각 task 소요 시간의 합(약 4.5초)에 수렴한다.
"""

import asyncio
import time

from mock_research_task import run_research_task

TASKS = [
    ("task-1", 1.0),
    ("task-2", 1.2),
    ("task-3", 0.8),
    ("task-4", 1.5),
]


async def execute_task_node_naive() -> list[dict]:
    """current_task_index 방식: 인덱스를 하나씩 증가시키며 순차 실행한다."""
    results = []
    current_task_index = 0
    while current_task_index < len(TASKS):
        task_id, duration = TASKS[current_task_index]
        result = await run_research_task(task_id, duration)
        results.append(result)
        current_task_index += 1  # 다음 task는 이 loop이 다시 돌아야 시작됨
    return results


async def main() -> None:
    start = time.perf_counter()
    results = await execute_task_node_naive()
    elapsed = time.perf_counter() - start

    for r in results:
        print(f"  - {r['result']}")

    expected_sum = sum(d for _, d in TASKS)
    print(f"\n[나이브: 순차 실행] task 개수: {len(TASKS)}")
    print(f"[나이브: 순차 실행] 각 task 소요 시간 합계(이론값): {expected_sum:.1f}초")
    print(f"[나이브: 순차 실행] 실제 측정 총 소요 시간: {elapsed:.2f}초")


if __name__ == "__main__":
    asyncio.run(main())
