"""
04. Multi-Agent Streaming 실습 — 로컬 Ollama 모델(`qwen3:8b`) 기반
Supervisor 그래프 데모.

단순 인사말/복잡한 질문 두 가지 입력으로 Supervisor 그래프를 스트리밍 실행해,
실제 로컬 LLM이 Task를 몇 개로 분해하는지 관찰한다. 실제 모델을 호출하므로
비결정적으로 동작한다. `ollama serve`가 실행 중이고 `qwen3:8b`가
`ollama pull`로 받아져 있어야 한다.
"""

from __future__ import annotations

from langchain_core.messages import HumanMessage

from supervisor_graph import build_supervisor_graph

TEST_MESSAGES = [
    ("단순 인사말", "안녕하세요, 김영희입니다"),
    ("복잡한 질문", "DB 다운 시 대응 절차와 최근 incident 3건을 종합해줘"),
]


def describe_update(update: dict) -> str:
    node_name, payload = next(iter(update.items()))
    if node_name == "planning":
        n_tasks = len(payload["tasks"])
        return f"  📋 [PlanCreatedEvent] 로컬 모델이 Plan 수립 완료 — Task {n_tasks}개로 분해됨"
    if node_name == "execute":
        idx = payload["current_task_index"] - 1
        task = payload["tasks"][idx]
        return f"  ✅ [TaskCompletedEvent] {task['id']} ({task['agent']}) 완료 — {task['result']}"
    if node_name == "finalize":
        return f"  🏁 [FinalizeEvent] {payload['messages'][-1].content}"
    return f"  ? [{node_name}] {payload}"


def run_case(label: str, message: str) -> None:
    print("#" * 70)
    print(f"# {label}: \"{message}\"")
    print("#" * 70)

    graph = build_supervisor_graph()
    initial_state = {
        "messages": [HumanMessage(content=message)],
        "plan": "",
        "tasks": [],
        "current_task_index": 0,
    }

    final_tasks: list[dict] = []
    for update in graph.stream(initial_state, stream_mode="updates"):
        print(describe_update(update))
        if "execute" in update:
            final_tasks = update["execute"]["tasks"]
        if "planning" in update:
            final_tasks = update["planning"]["tasks"]

    n_tasks = len(final_tasks)
    print(f"\n  → 최종 결과: 로컬 모델이 Task {n_tasks}개를 생성함")
    print()


def main() -> None:
    for label, message in TEST_MESSAGES:
        run_case(label, message)

    print("=" * 70)
    print("관찰 결과")
    print("=" * 70)
    print(
        "Wave 4 시점 Supervisor의 planning 노드는 입력과 무관하게 항상 Plan +\n"
        "Task로 분해하도록 설계돼 있다(과잉 계획 문제). 실제 로컬 LLM은 매 호출\n"
        "스스로 판단하므로, 단순 인사말에는 Task를 아예 만들지 않거나, 복잡한\n"
        "질문에도 과소/과대 판단할 수 있는 등 입력에 따라 다르게 동작한다. 즉\n"
        "'실제 LLM(클라우드든 로컬이든)은 모델·호출마다 판단이 달라져 신뢰할 수\n"
        "없다'는 것이 이번 실행에서도 확인된다 — 그래서 Wave 5(Query Routing)가\n"
        "'모델의 재량'이 아니라 '명시적 라우팅 단계'로 이 문제를 결정론적으로\n"
        "해결하는 것이 왜 필요한지가 드러난다."
    )


if __name__ == "__main__":
    main()
