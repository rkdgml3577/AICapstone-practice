"""
05. Query Routing — LangGraph Supervisor가 공유하는 상태 스키마.

Wave 4(`supervisor_graph.py`)의 `SupervisorState`에
`route`/`reasoning`/`response` 필드를 추가한 버전이다. routing_node가 먼저
route를 판정해 이 필드들을 채우고, 그 값에 따라 simple_response_node 또는
planning_node 중 하나로 그래프가 분기한다.
"""

from __future__ import annotations

from typing import Annotated, Optional, TypedDict

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages


class SupervisorState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
    route: Optional[str]
    reasoning: Optional[str]
    plan: str
    tasks: list[dict]
    current_task_index: int
    response: Optional[str]
