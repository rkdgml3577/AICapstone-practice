"""
05. Query Routing — 개선 버전, 실제 `langgraph.StateGraph` + 로컬 LLM(Ollama `qwen3:8b`).

`routing_node_real_llm.routing_node`로 실제 로컬 LLM에게 먼저 route를 판정하게
한 뒤, `add_conditional_edges`로 그래프 경로를 실제로 분기한다:
- simple  -> simple_response_node: 실제 로컬 LLM 1회 호출로 즉시 짧은 응답
- complex -> naive_no_routing_real_llm.planning_node(실제 LLM Plan/Task 분해)를 그대로 재사용

Wave 4 `supervisor_graph.py`와 동일하게 실제
`langgraph.StateGraph` + `add_conditional_edges`로 컴파일·실행된다 — LLM
자리에는 로컬 Ollama가 실제로 호출된다. 라우팅 판단 자체도 결정론적이지
않으므로, 같은 입력이 어떤 실행에서는 simple로, 어떤 실행에서는 complex로
갈릴 수 있다 — 이것이 바로 "라우팅조차 모델의 재량에만 맡기면 신뢰할 수
없다"는 것을 보여주는 지점이다.
"""

from __future__ import annotations

import json
from typing import Literal

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, StateGraph

from naive_no_routing_real_llm import planning_node
from ollama_llm import OllamaChatModel
from routing_node_real_llm import routing_node
from state import SupervisorState

SIMPLE_RESPONSE_SYSTEM_PROMPT = (
    "당신은 사용자에게 짧고 친근하게 응답하는 assistant입니다. 인사말이나 "
    "간단한 요청에는 2문장 이내로 자연스럽게 답하세요. 반드시 한국어로만 "
    "응답하세요."
)

simple_llm = OllamaChatModel()


def simple_response_node(state: SupervisorState) -> dict:
    """Plan/Task 분해 없이 실제 로컬 LLM 1회 호출로 즉시 답하는 LangGraph 노드."""
    user_message = state["messages"][-1].content
    response = simple_llm.invoke([
        SystemMessage(content=SIMPLE_RESPONSE_SYSTEM_PROMPT),
        HumanMessage(content=user_message),
    ])
    return {"response": response.content}


def route_after_routing(state: SupervisorState) -> Literal["simple_response", "planning"]:
    """routing_node가 채운 `route` 값에 따라 실제로 그래프 경로를 가른다."""
    return "simple_response" if state["route"] == "simple" else "planning"


def build_improved_graph():
    """routing -> (simple_response | planning) 조건부 분기를 실제
    langgraph.StateGraph + add_conditional_edges로 컴파일한다."""
    workflow = StateGraph(SupervisorState)
    workflow.add_node("routing", routing_node)
    workflow.add_node("simple_response", simple_response_node)
    workflow.add_node("planning", planning_node)
    workflow.set_entry_point("routing")
    workflow.add_conditional_edges(
        "routing",
        route_after_routing,
        {"simple_response": "simple_response", "planning": "planning"},
    )
    workflow.add_edge("simple_response", END)
    workflow.add_edge("planning", END)
    return workflow.compile()


def improved_handle(user_message: str) -> dict:
    """먼저 라우팅한 뒤 경로에 따라 처리하는 개선된 진입점 — 내부적으로 실제
    컴파일된 LangGraph(`build_improved_graph()`)를 `.invoke()`한다."""
    graph = build_improved_graph()
    initial_state: SupervisorState = {
        "messages": [HumanMessage(content=user_message)],
        "route": None,
        "reasoning": None,
        "plan": "",
        "tasks": [],
        "current_task_index": 0,
        "response": None,
    }
    final_state = graph.invoke(initial_state)

    if final_state["route"] == "simple":
        return {
            "route": final_state["route"],
            "reasoning": final_state["reasoning"],
            "mode": "simple_response",
            "response": final_state["response"],
        }
    return {
        "route": final_state["route"],
        "reasoning": final_state["reasoning"],
        "mode": "planning",
        "plan": final_state["plan"],
        "tasks": final_state["tasks"],
        "current_task_index": final_state["current_task_index"],
    }


if __name__ == "__main__":
    import sys

    message = sys.argv[1] if len(sys.argv) > 1 else "안녕하세요, 김영희입니다"
    output = improved_handle(message)
    print(f"[입력] {message}")
    print(json.dumps(output, ensure_ascii=False, indent=2))
