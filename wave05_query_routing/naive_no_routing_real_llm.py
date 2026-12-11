"""
05. Query Routing — 나이브 버전, 실제 `langgraph.StateGraph` + 로컬 LLM(Ollama `qwen3:8b`).

`planning_node`는 Wave 4 `supervisor_graph.py`의
`planning_node`와 같은 자리다.
`build_naive_graph()`가 컴파일하는 그래프는 라우팅 노드 없이 `planning`
하나로만 구성된다 — 입력이 무엇이든 항상 무거운 Plan/Task 분해 파이프라인을
실제 LangGraph 런타임으로 그대로 태운다. 이것이 Wave 5가 고치려는 낭비
그 자체이며, 실제 LLM 호출이므로 여전히 결정론적이지 않다.
"""

from __future__ import annotations

import json
import re

from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import END, StateGraph

from ollama_llm import OllamaChatModel
from state import SupervisorState

PLANNING_SYSTEM_PROMPT = (
    "당신은 Supervisor 에이전트의 Planning 노드입니다. 사용자 요청을 분석해 "
    "계획(plan)을 세우고, Research(정보 수집)와 Writing(답변 작성) 담당 "
    "sub-agent에게 위임할 작업(tasks) 목록으로 분해합니다. plan과 각 task의 "
    "description은 반드시 한국어로만 작성하세요."
)

PLAN_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "plan": {"type": "string"},
        "tasks": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "description": {"type": "string"},
                    "agent": {"type": "string", "enum": ["research", "writing"]},
                },
                "required": ["description", "agent"],
            },
        },
    },
    "required": ["plan", "tasks"],
}

planning_llm = OllamaChatModel().bind_json_schema(PLAN_JSON_SCHEMA)


def planning_node(state: SupervisorState) -> dict:
    """실제 로컬 LLM 호출로 계획을 세우는 LangGraph 노드 — 라우팅 없이 항상
    호출된다(이것이 Wave 5가 고치려는 낭비 그 자체다)."""
    user_message = state["messages"][-1].content
    response = planning_llm.invoke([
        SystemMessage(content=PLANNING_SYSTEM_PROMPT),
        HumanMessage(content=user_message),
    ])
    parsed = json.loads(re.search(r"\{.*\}", response.content, re.DOTALL).group())
    tasks = [
        {
            "id": f"task_{i + 1}",
            "description": t["description"],
            "agent": t["agent"],
            "status": "pending",
            "result": None,
        }
        for i, t in enumerate(parsed.get("tasks", []))
    ]
    return {"plan": parsed["plan"], "tasks": tasks, "current_task_index": 0}


def build_naive_graph():
    """라우팅 없이 `planning` 노드 하나로만 끝나는 실제 LangGraph를 컴파일한다."""
    workflow = StateGraph(SupervisorState)
    workflow.add_node("planning", planning_node)
    workflow.set_entry_point("planning")
    workflow.add_edge("planning", END)
    return workflow.compile()


def naive_handle(user_message: str) -> dict:
    """라우팅 없이 항상 Plan/Task 분해를 수행하는 나이브 진입점 — 내부적으로
    실제 컴파일된 LangGraph(`build_naive_graph()`)를 `.invoke()`한다."""
    graph = build_naive_graph()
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
    return {
        "route": None,
        "mode": "always_plan",
        "plan": final_state["plan"],
        "tasks": final_state["tasks"],
        "current_task_index": final_state["current_task_index"],
    }


if __name__ == "__main__":
    import sys

    message = sys.argv[1] if len(sys.argv) > 1 else "안녕하세요, 김영희입니다"
    output = naive_handle(message)
    print(f"[입력] {message}")
    print(json.dumps(output, ensure_ascii=False, indent=2))
