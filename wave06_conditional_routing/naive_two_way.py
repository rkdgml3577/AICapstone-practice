"""
Wave 6 나이브한 접근 — 실제 `langgraph.StateGraph` + 실제 로컬 Ollama 모델
(`qwen3:8b`)로 2-way task 매핑을 재현한다.

이전 버전은 `naive_plan()`이라는 순수 함수가 고정된 task 2개를 하드코딩으로
반환했다. 이 버전은 실제 LLM을 호출하되, planning 노드에 "agent는 research
아니면 writing만 쓸 수 있다"는 2-way schema(`ollama_llm.NAIVE_JSON_SCHEMA`)를
강제한다 — "분석"이라는 선택지 자체가 모델에게 없다는 나이브 접근의 핵심 제약을
실제 LangGraph 그래프 + 실제 모델 호출로 그대로 재현한다. 그래서 "장애 유형을
분류/비교해달라"처럼 명백히 분석이 필요한 요청도 research 아니면 writing 둘 중
하나로 억지로 욱여넣어진다.
"""

from __future__ import annotations

from typing import Any, TypedDict

from langgraph.graph import END, StateGraph

from ollama_llm import call_naive_planning_llm


class NaiveTaskSpec(TypedDict):
    id: str
    description: str
    agent: str  # "research" | "writing" — 나이브: 두 종류뿐, 분석 옵션 자체가 없음


class NaiveState(TypedDict, total=False):
    user_request: str
    tasks: list[NaiveTaskSpec]
    events: list[dict[str, Any]]


def naive_planning_node(state: NaiveState) -> dict:
    """실제 로컬 LLM을 2-way schema로 호출한다 — agent에 "analysis"는 애초에
    선택지로 주어지지 않으므로, 모델이 아무리 분석이 필요하다고 판단해도
    research/writing 중 하나로만 답할 수밖에 없다."""
    decision, usage = call_naive_planning_llm(state["user_request"])
    tasks = decision.get("tasks", [])
    event = {"type": "PlanCreated", "task_count": len(tasks), "usage": usage}
    return {"tasks": tasks, "events": state.get("events", []) + [event]}


def build_naive_graph():
    workflow = StateGraph(NaiveState)
    workflow.add_node("planning", naive_planning_node)
    workflow.set_entry_point("planning")
    workflow.add_edge("planning", END)
    return workflow.compile()


def naive_plan(user_request: str) -> list[NaiveTaskSpec]:
    """구버전과 같은 이름의 편의 함수 — 내부적으로는 실제 그래프를 1회 실행한다."""
    graph = build_naive_graph()
    result = graph.invoke({"user_request": user_request, "events": []})
    return result["tasks"]


if __name__ == "__main__":
    request = "최근 incident들을 종합해 가장 빈번한 장애 유형 3가지를 분류해줘"
    plan = naive_plan(request)
    print(f"요청: {request}")
    for t in plan:
        print(f"  - {t['id']}: [{t['agent']}] {t['description']}")
    print(
        "-> 분류/비교가 필요한 요청인데도 실제 모델 호출에서 'analysis' 옵션 자체가 "
        "schema에 없어 research/writing 두 단계로만 처리된다."
    )
