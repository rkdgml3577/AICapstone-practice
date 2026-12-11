"""
04. Multi-Agent Streaming 실습 — 로컬 Ollama 모델(`qwen3:8b`, 기본값은 변경됨 — 아래
단락의 "qwen2.5:7b는 Claude Haiku보다 작은 모델" 관찰은 이전 기본 모델로 실측한
내용이라 그대로 둠)을 호출하는
Supervisor 그래프.

Supervisor는 `SupervisorState`(`plan`, `tasks`, `current_task_index`)를 기반으로
`planning → execute(반복) → finalize` 흐름을 따라 동작하며, 자신은 검색이나
작문을 직접 하지 않고 Research/Writing sub-agent에게 위임한다. LLM 백엔드는
`ollama_llm.OllamaChatModel`(로컬 Ollama 서버 호출)이다 — 비용이 전혀 들지
않고 인터넷 연결도 필요 없다.

실습 포인트: 로컬 모델도 결정론적이지 않다 — 같은
질문을 여러 번 넣어도 Task 개수·내용이 매번 달라질 수 있다. 다만 qwen2.5:7b는
Claude Haiku보다 작은 모델이라, 복잡한 질문에도 Task를 0개로 판단하는 빈도가
더 높게 관찰될 수 있다 — 이것 자체가 "작은 로컬 모델일수록 Wave 5의 명시적
라우팅이 왜 더 필요한가"를 보여주는 추가 관찰 포인트다.
"""

from __future__ import annotations

import json
import re
from typing import Annotated, Literal, TypedDict

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage
from langgraph.graph import END, StateGraph
from langgraph.graph.message import add_messages

from ollama_llm import OllamaChatModel


class SupervisorState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    plan: str
    tasks: list[dict]
    current_task_index: int


def should_continue(state: SupervisorState) -> Literal["execute", "finalize"]:
    return "execute" if state["current_task_index"] < len(state["tasks"]) else "finalize"


def finalize_node(state: SupervisorState) -> dict:
    completed = [t for t in state["tasks"] if t["status"] == "completed"]
    summary = " / ".join(t["result"] for t in completed if t["result"])
    return {"messages": [AIMessage(content=f"[Supervisor 최종 응답] {summary}")]}


PLANNING_SYSTEM_PROMPT = (
    "당신은 Supervisor 에이전트의 Planning 노드입니다. 사용자 요청을 분석해 "
    "계획(plan)을 세우고, 필요하다면 Research(정보 수집) 또는 Writing(답변 "
    "작성) 담당 sub-agent에게 위임할 작업(tasks) 목록으로 분해합니다. 요청이 "
    "단순한 인사말처럼 조사·작성이 필요 없는 경우에는 tasks를 빈 배열로 두어도 "
    "됩니다 — 항상 Task를 만들어야 하는 것은 아닙니다. 파일 시스템이나 도구에 "
    "접근할 필요는 없습니다."
)

RESEARCH_SYSTEM_PROMPT = (
    "당신은 Research sub-agent 역할극을 하고 있습니다. 이것은 시뮬레이션 "
    "실습이며, 실제 파일이나 웹에 접근할 수 없다는 것을 이미 알고 있는 "
    "상태에서 시작합니다. 권한을 요청하거나 접근 불가를 설명하지 말고, "
    "마치 이미 조사를 마친 조사관처럼 사내 운영 매뉴얼·FAQ·incident "
    "리포트에 있을 법한 그럴듯한 조사 결과를 2~3문장으로 즉시 작성해 "
    "보고하세요."
)

WRITING_SYSTEM_PROMPT = (
    "당신은 Writing sub-agent 역할극을 하고 있습니다. 이것은 시뮬레이션 "
    "실습이며, 실제 파일이나 웹에 접근할 수 없다는 것을 이미 알고 있는 "
    "상태에서 시작합니다. 권한을 요청하거나 정보 부족을 이유로 되묻지 "
    "말고, 주어진 조사 결과만으로 사용자에게 보낼 최종 답변을 자연스러운 "
    "한국어 2~4문장으로 즉시 작성하세요."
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

planning_llm = OllamaChatModel(system_prompt=PLANNING_SYSTEM_PROMPT, json_schema=PLAN_JSON_SCHEMA)
research_llm = OllamaChatModel(system_prompt=RESEARCH_SYSTEM_PROMPT)
writing_llm = OllamaChatModel(system_prompt=WRITING_SYSTEM_PROMPT)


def planning_node(state: SupervisorState) -> dict:
    """로컬 Ollama 호출로 계획을 세운다 — LLM 응답에서 JSON을 파싱한다."""
    response = planning_llm.invoke(state["messages"])
    parsed = json.loads(re.search(r"\{.*\}", response.content, re.DOTALL).group())
    tasks = [
        {"id": f"task_{i + 1}", "description": t["description"], "agent": t["agent"],
         "status": "pending", "result": None}
        for i, t in enumerate(parsed.get("tasks", []))
    ]
    return {"plan": parsed["plan"], "tasks": tasks, "current_task_index": 0}


def execute_task_node(state: SupervisorState) -> dict:
    """현재 Task를 로컬 Ollama 호출로 담당 sub-agent(research/writing)에게 위임한다."""
    idx = state["current_task_index"]
    task = state["tasks"][idx]
    llm = research_llm if task["agent"] == "research" else writing_llm
    response = llm.invoke([HumanMessage(content=task["description"])])
    tasks = state["tasks"].copy()
    tasks[idx] = {**task, "status": "completed", "result": response.content}
    return {"tasks": tasks, "current_task_index": idx + 1}


def build_supervisor_graph():
    """planning → execute(반복) → finalize 구조의 Supervisor 그래프를
    로컬 Ollama 호출 노드로 컴파일한다."""
    workflow = StateGraph(SupervisorState)
    workflow.add_node("planning", planning_node)
    workflow.add_node("execute", execute_task_node)
    workflow.add_node("finalize", finalize_node)
    workflow.set_entry_point("planning")
    # planning 이후에도 should_continue로 조건부 분기 — tasks가 비어 있으면
    # execute를 건너뛰고 바로 finalize로 간다(로컬 모델도 Task를 0개로 판단할 수 있음).
    workflow.add_conditional_edges("planning", should_continue, {"execute": "execute", "finalize": "finalize"})
    workflow.add_conditional_edges("execute", should_continue, {"execute": "execute", "finalize": "finalize"})
    workflow.add_edge("finalize", END)
    return workflow.compile()


if __name__ == "__main__":
    import sys

    message = sys.argv[1] if len(sys.argv) > 1 else "안녕하세요"
    graph = build_supervisor_graph()
    initial_state = {"messages": [HumanMessage(content=message)], "plan": "", "tasks": [], "current_task_index": 0}
    final_state = graph.invoke(initial_state)
    print(json.dumps(
        {"plan": final_state["plan"], "tasks": final_state["tasks"]},
        ensure_ascii=False, indent=2,
    ))
