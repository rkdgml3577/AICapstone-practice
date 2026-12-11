"""
Wave 6 개선된 접근 — 실제 `langgraph.StateGraph` + 실제 로컬 Ollama 모델
(`qwen3:8b`)로 코드 레벨 권위 게이트(Authoritative Gate)를 검증한다.

이전 버전은 `mock_model_output.py`가 "LLM이 needs_analysis=False라 해놓고
analysis task를 끼워 넣는 자기모순"을 하드코딩으로 재현하고, 이 파일은 그
mock 출력에 게이트만 적용했다. 이 버전은 mock을 완전히 걷어내고, planning
노드가 실제로 로컬 LLM을 호출해 PlanDecision(plan/needs_analysis/tasks)을
받는다 — 자기모순이 "항상 일어난다고 가정"하는 대신 "실제로 일어나는지"를
매 실행마다 직접 확인한다.

`needs_analysis` 필드를 두는 것만으로는 부족하다 — LLM이 그 필드와 모순되는
tasks를 만들어낼 위험이 늘 있기 때문이다. 그래서 Planning 결과를 신뢰하지
않고, gate_node가 needs_analysis=False이면 코드가 analysis task를 강제로
제거하는 이중 안전장치를 둔다. 이건 실제 `all_total/agent/graph.py`의
`gate_node`와 같은 로직이다:

    if not state.get("needs_analysis", False):
        kept = [t for t in tasks if t["agent"] != "analysis"]
"""

from __future__ import annotations

from typing import Any, TypedDict

from langgraph.graph import END, StateGraph

from ollama_llm import call_planning_llm


class TaskSpec(TypedDict):
    id: str
    description: str
    agent: str  # "research" | "analysis" | "writing"


class PlanState(TypedDict, total=False):
    user_request: str
    plan: str
    needs_analysis: bool
    tasks: list[TaskSpec]
    gate_removed: int
    events: list[dict[str, Any]]


def planning_node(state: PlanState) -> dict:
    """실제 로컬 LLM을 호출해 PlanDecision을 받는다 — 모델 출력을 코드가 보정하지
    않고 그대로 state에 담는다. 자기모순 여부는 다음 gate_node가 검증한다."""
    decision, usage = call_planning_llm(state["user_request"])
    tasks = decision.get("tasks", [])
    event = {
        "type": "PlanCreated",
        "needs_analysis": decision.get("needs_analysis"),
        "task_count": len(tasks),
        "analysis_task_count": sum(1 for t in tasks if t.get("agent") == "analysis"),
        "usage": usage,
    }
    return {
        "plan": decision.get("plan", ""),
        "needs_analysis": bool(decision.get("needs_analysis", False)),
        "tasks": tasks,
        "events": state.get("events", []) + [event],
    }


def apply_authoritative_gate(
    needs_analysis: bool, tasks: list[TaskSpec]
) -> tuple[list[TaskSpec], int]:
    """needs_analysis=False인데도 섞여 들어간 agent="analysis" task를 코드
    레벨에서 강제로 제거한다.

    - needs_analysis가 True면 아무것도 건드리지 않고 그대로 반환한다.
    - needs_analysis가 False면 tasks 중 agent == "analysis"인 항목을 모두
      걸러낸다(LLM이 프롬프트 규칙을 지켰는지와 무관하게, 코드가 최종 권위를 갖는다).
    """
    if needs_analysis is False:
        kept = [t for t in tasks if t.get("agent") != "analysis"]
    else:
        kept = list(tasks)
    removed = len(tasks) - len(kept)
    return kept, removed


def gate_node(state: PlanState) -> dict:
    tasks = state.get("tasks", [])
    kept, removed = apply_authoritative_gate(state.get("needs_analysis", False), tasks)
    event = {
        "type": "GateApplied",
        "removed_analysis_tasks": removed,
        "task_count_after": len(kept),
    }
    return {"tasks": kept, "gate_removed": removed,
            "events": state["events"] + [event]}


def finalize_node(state: PlanState) -> dict:
    event = {
        "type": "Finalize",
        "final_task_count": len(state.get("tasks", [])),
        "gate_removed": state.get("gate_removed", 0),
    }
    return {"events": state["events"] + [event]}


def build_gate_graph():
    workflow = StateGraph(PlanState)
    workflow.add_node("planning", planning_node)
    workflow.add_node("gate", gate_node)
    workflow.add_node("finalize", finalize_node)

    workflow.set_entry_point("planning")
    workflow.add_edge("planning", "gate")
    workflow.add_edge("gate", "finalize")
    workflow.add_edge("finalize", END)

    return workflow.compile()


if __name__ == "__main__":
    request = "최근 incident들을 종합해 가장 빈번한 장애 유형 3가지를 분류해줘"
    graph = build_gate_graph()
    result = graph.invoke({"user_request": request, "events": []})

    raw_task_count = next(
        ev["task_count"] for ev in result["events"] if ev["type"] == "PlanCreated"
    )
    print(f"요청: {request}")
    print(f"모델이 선언한 needs_analysis: {result['needs_analysis']}")
    print(f"필터링 전 task 수: {raw_task_count}")
    print(f"필터링 후 task 수: {len(result['tasks'])}")
    for t in result["tasks"]:
        print(f"  - {t['id']}: [{t['agent']}] {t['description']}")
    print(f"게이트가 제거한 analysis task 수: {result['gate_removed']}")
