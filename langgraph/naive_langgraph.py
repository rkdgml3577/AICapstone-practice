# /// script
# requires-python = ">=3.11"
# dependencies = ["langgraph>=0.2,<0.3"]
# ///
"""
07_Dynamic_Planning — LangGraph 버전 (나이브한 접근, Wave6까지)

improved_langgraph.py와 같은 execute_all_research_tasks_node를 재사용하지만,
그래프에 replan_check/replan 노드를 아예 연결하지 않는다 — "결과가 부족한지 확인하는
코드 경로 자체가 없다"는 것을 함수 로직이 아니라 그래프 구조로 직접 보여준다.

실행: uv run naive_langgraph.py <query>
"""
import sys
from typing import Literal, TypedDict

from langgraph.graph import END, StateGraph

from mock_sufficiency_judge import mock_search


class ResearchTask(TypedDict):
    id: str
    status: Literal["pending", "completed"]


class SupervisorState(TypedDict):
    query: str
    tasks: list[ResearchTask]
    collected: list[str]


def execute_all_research_tasks_node(state: SupervisorState) -> SupervisorState:
    tasks = list(state["tasks"])
    collected = list(state["collected"])
    for i, task in enumerate(tasks):
        if task["status"] != "pending":
            continue
        results = mock_search(state["query"], task["id"])
        collected.extend(results)
        tasks[i] = {"id": task["id"], "status": "completed"}
        print(f"[langgraph-naive] {task['id']} 실행 완료: {len(results)}건 수집 -> {results}")
    return {**state, "tasks": tasks, "collected": collected}


def build_graph():
    graph = StateGraph(SupervisorState)
    graph.add_node("execute_research", execute_all_research_tasks_node)
    graph.set_entry_point("execute_research")
    # (평가 단계 없음) — execute_research 다음 노드가 바로 END로 이어진다.
    # replan_check/replan 노드 자체가 그래프에 없으므로, 결과가 부족해도
    # 되돌아갈 엣지가 구조적으로 존재하지 않는다.
    graph.add_edge("execute_research", END)
    return graph.compile()


def run(query: str) -> SupervisorState:
    app = build_graph()
    initial_state: SupervisorState = {
        "query": query,
        "tasks": [{"id": "task-0", "status": "pending"}],
        "collected": [],
    }
    print(f"[langgraph-naive] research 시작: query='{query}'")
    final_state = app.invoke(initial_state)
    print("[langgraph-naive] (평가 단계 없음) -> 그래프에 replan_check 노드 자체가 없어 곧바로 종료")
    print(
        f"[langgraph-naive] 최종 결과: {len(final_state['collected'])}건만 수집된 채로 진행됨 "
        f"(재계획 없음, has_replan_node=False)"
    )
    return final_state


if __name__ == "__main__":
    q = sys.argv[1] if len(sys.argv) > 1 else "DB 관련 모든 incident 빠짐없이"
    run(q)
