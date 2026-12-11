# /// script
# requires-python = ">=3.11"
# dependencies = ["langgraph>=0.2,<0.3"]
# ///
"""
07_Dynamic_Planning — LangGraph 버전 (개선된 접근)

원본 07_Dynamic_Planning/improved_replan.py와 같은 성질(1차 결과 부족 → 재계획 → gap만
보강 → 충분)을, 손으로 짠 while 루프가 아니라 실제 LangGraph의 StateGraph/노드/조건부
엣지로 구현한다. `replan_check_node`(평가 전용) / `replan_node`(행동 전용)를 분리된
노드로 두고, `route_after_replan`을 조건부 엣지로 연결해 "그래프 구조 자체가 Static인지
Dynamic인지"를 보여준다.

실행: uv run improved_langgraph.py <query>
"""
import sys
from typing import Literal, TypedDict

from langgraph.graph import END, StateGraph

from mock_sufficiency_judge import is_sufficient, mock_search

MAX_REPLAN_ROUNDS = 1  # 초기 + 1회 = 최대 2번 research


class ResearchTask(TypedDict):
    id: str
    status: Literal["pending", "completed"]


class ReplanDecision(TypedDict):
    is_sufficient: bool
    reasoning: str


class SupervisorState(TypedDict):
    query: str
    tasks: list[ResearchTask]
    collected: list[str]
    replan_rounds: int
    replan_decision: ReplanDecision


def execute_all_research_tasks_node(state: SupervisorState) -> SupervisorState:
    """pending 상태의 task만 실행한다 — 이미 completed인 task는 재실행하지 않아 멱등성을 확보한다."""
    tasks = list(state["tasks"])
    collected = list(state["collected"])
    for i, task in enumerate(tasks):
        if task["status"] != "pending":
            continue
        results = mock_search(state["query"], task["id"])
        collected.extend(results)
        tasks[i] = {"id": task["id"], "status": "completed"}
        print(f"[langgraph-improved] {task['id']} 실행 완료: {len(results)}건 수집 -> {results}")
    return {**state, "tasks": tasks, "collected": collected}


def replan_check_node(state: SupervisorState) -> SupervisorState:
    """평가만 수행한다 — plan/tasks를 바꾸지 않는다."""
    ok, reasoning = is_sufficient(state["query"], state["collected"])
    print(
        f"[langgraph-improved] replan_check (round={state['replan_rounds']}): "
        f"수집 {len(state['collected'])}건 -> is_sufficient={ok}"
    )
    return {**state, "replan_decision": {"is_sufficient": ok, "reasoning": reasoning}}


def replan_node(state: SupervisorState) -> SupervisorState:
    """행동만 수행한다 — 아직 채워지지 않은 gap 전용 task 1개만 추가한다."""
    new_round = state["replan_rounds"] + 1
    gap_task_id = f"task-gap-{new_round}"
    tasks = list(state["tasks"]) + [{"id": gap_task_id, "status": "pending"}]
    print(f"[langgraph-improved] replan 실행 (round={new_round}): gap task 추가 -> {gap_task_id}")
    return {**state, "tasks": tasks, "replan_rounds": new_round}


def route_after_replan(state: SupervisorState) -> Literal["replan", "end"]:
    """conditional edge: is_sufficient와 replan_rounds를 보고 replan 또는 종료로 분기한다."""
    decision = state["replan_decision"]
    if decision["is_sufficient"] or state["replan_rounds"] >= MAX_REPLAN_ROUNDS:
        if not decision["is_sufficient"]:
            print(
                f"[langgraph-improved] MAX_REPLAN_ROUNDS={MAX_REPLAN_ROUNDS} 도달 — "
                f"여전히 부족해도 Graceful Degradation으로 강제 진행"
            )
        else:
            print(f"[langgraph-improved] 충분 판정 -> next stage 진행 (round={state['replan_rounds']})")
        return "end"
    return "replan"


def build_graph():
    graph = StateGraph(SupervisorState)
    graph.add_node("execute_research", execute_all_research_tasks_node)
    graph.add_node("replan_check", replan_check_node)
    graph.add_node("replan", replan_node)

    graph.set_entry_point("execute_research")
    graph.add_edge("execute_research", "replan_check")
    graph.add_conditional_edges(
        "replan_check", route_after_replan, {"replan": "replan", "end": END}
    )
    graph.add_edge("replan", "execute_research")  # 재계획 후 다시 research로 루프

    return graph.compile()


def run(query: str) -> SupervisorState:
    app = build_graph()
    initial_state: SupervisorState = {
        "query": query,
        "tasks": [{"id": "task-0", "status": "pending"}],
        "collected": [],
        "replan_rounds": 0,
        "replan_decision": {"is_sufficient": False, "reasoning": ""},
    }
    final_state = app.invoke(initial_state)
    print(
        f"[langgraph-improved] 최종 상태: replan_rounds={final_state['replan_rounds']}, "
        f"collected={len(final_state['collected'])}건"
    )
    return final_state


if __name__ == "__main__":
    q = sys.argv[1] if len(sys.argv) > 1 else "DB 다운 대응 가이드"
    run(q)
