"""
05. Query Routing — routing_node, 실제 `langgraph.StateGraph` 노드 + 로컬 LLM(Ollama `qwen3:8b`).

`fast_llm.with_structured_output(RoutingDecision)` 패턴을 `OllamaChatModel`의
`bind_json_schema()`로 재현한다 — 실제로 로컬 LLM에게 route를 판정하게 하고,
그 결과를 `SupervisorState`에 반영할 수 있는 형태(`dict` 부분 업데이트)로
반환하는 실제 LangGraph 노드 함수다. 결정론적이지 않다 — 매 호출이 실제 로컬
모델의 실제 판단이며, 같은 입력에도 다른 route가 나올 수 있다.
"""

from __future__ import annotations

import json

from langchain_core.messages import HumanMessage, SystemMessage

from ollama_llm import OllamaChatModel
from state import SupervisorState

ROUTING_SYSTEM_PROMPT = (
    "당신은 사용자 메시지를 simple 또는 complex로 분류하는 라우터입니다. "
    "simple은 인사말이나 짧은 잡담처럼 조사·계획 수립이 필요 없는 메시지입니다. "
    "complex는 정보 수집·종합·절차 안내처럼 여러 단계로 나눠 처리해야 하는 "
    "메시지입니다. route와 그렇게 판단한 이유(reasoning)를 함께 반환하세요. "
    "reasoning은 반드시 한국어로만 작성하세요."
)

ROUTING_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "route": {"type": "string", "enum": ["simple", "complex"]},
        "reasoning": {"type": "string"},
    },
    "required": ["route", "reasoning"],
}

routing_llm = OllamaChatModel().bind_json_schema(ROUTING_JSON_SCHEMA)


def routing_node(state: SupervisorState) -> dict:
    """실제 로컬 LLM 호출로 route(simple/complex)를 판정하는 LangGraph 노드."""
    user_message = state["messages"][-1].content
    response = routing_llm.invoke([
        SystemMessage(content=ROUTING_SYSTEM_PROMPT),
        HumanMessage(content=user_message),
    ])
    parsed = json.loads(response.content)
    return {"route": parsed["route"], "reasoning": parsed["reasoning"]}


if __name__ == "__main__":
    import sys

    message = sys.argv[1] if len(sys.argv) > 1 else "안녕하세요, 김영희입니다"
    state: SupervisorState = {
        "messages": [HumanMessage(content=message)],
        "route": None,
        "reasoning": None,
        "plan": "",
        "tasks": [],
        "current_task_index": 0,
        "response": None,
    }
    print(f"[입력] {message}")
    print(json.dumps(routing_node(state), ensure_ascii=False, indent=2))
