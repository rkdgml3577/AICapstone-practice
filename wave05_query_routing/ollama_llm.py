"""
로컬 Ollama 모델(`qwen3:8b`)을 호출하는 헬퍼 + LangGraph용 BaseChatModel 래퍼.

이 폴더(05_query_routing)는 이제 실제 `langgraph.StateGraph`로 Supervisor를
구성한다 — Wave 4 `supervisor_graph.py`의 `planning_llm`과 같은 자리
(LLM 호출 지점)에 로컬 Ollama를 실제로 호출하는 `OllamaChatModel`을
꽂는다. `langchain_core.BaseChatModel`을
상속하므로 `routing_node`/`planning_node`/`simple_response_node`가
`llm.invoke([SystemMessage(...), HumanMessage(...)])` 형태로 호출할 수 있고,
`bind_json_schema()`로 Ollama 0.5+의 구조화 출력(`format: <JSON Schema>`)을
`fast_llm.with_structured_output(...)`와 같은 역할로 사용한다.

비용이 전혀 들지 않고 인터넷 연결도 필요 없다 — 로컬에서 실행 중인 Ollama 서버
(`http://localhost:11434`)에 요청을 보낸다.

사전 조건: `ollama serve`가 실행 중이어야 하고, `ollama pull qwen3:8b`로 모델이
로컬에 받아져 있어야 한다.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any, Optional

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, SystemMessage
from langchain_core.outputs import ChatGeneration, ChatResult

OLLAMA_URL = "http://localhost:11434/api/chat"
DEFAULT_MODEL = "qwen3:8b"


def ollama_chat(
    system_prompt: str,
    user_message: str,
    json_schema: Optional[dict] = None,
    model: str = DEFAULT_MODEL,
    temperature: float = 0.7,
    timeout_sec: int = 120,
) -> str:
    """로컬 Ollama 서버에 채팅 요청을 보내고 응답 텍스트(content)를 반환한다.

    `json_schema`를 넘기면 응답 content는 그 스키마를 따르는 JSON 문자열이 된다.
    이 함수도 결정론적이지 않다 — 매 호출이 실제 로컬 모델의 실제 추론 결과다.
    """
    messages = []
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.append({"role": "user", "content": user_message})

    payload: dict = {
        "model": model,
        "messages": messages,
        "stream": False,
        "options": {"temperature": temperature},
    }
    if json_schema is not None:
        payload["format"] = json_schema

    req = urllib.request.Request(
        OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            result = json.loads(resp.read())
    except urllib.error.URLError as e:
        raise RuntimeError(
            f"Ollama 서버({OLLAMA_URL})에 연결할 수 없습니다. "
            f"`ollama serve`가 실행 중인지, `ollama pull {model}`로 모델을 "
            f"받았는지 확인하세요. 원인: {e}"
        ) from e

    return result["message"]["content"]


class OllamaChatModel(BaseChatModel):
    """로컬 Ollama를 실제로 호출하는 `langchain_core.BaseChatModel` 구현체.

    LangGraph 노드 함수 안에서 `routing_llm.invoke([SystemMessage(...),
    HumanMessage(...)])`처럼 다른 실제 LangChain 모델과 동일하게 쓸 수 있다.
    `bind_json_schema()`로 반환된 새 인스턴스는 그 스키마를 강제하는
    구조화 출력 모드로 동작한다(원문의 `with_structured_output(...)` 자리).
    """

    model: str = DEFAULT_MODEL
    temperature: float = 0.7
    json_schema: Optional[dict] = None

    @property
    def _llm_type(self) -> str:
        return "ollama-chat-model"

    def bind_json_schema(self, schema: dict) -> "OllamaChatModel":
        return self.__class__(model=self.model, temperature=self.temperature, json_schema=schema)

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: Optional[list[str]] = None,
        run_manager: Optional[Any] = None,
        **kwargs: Any,
    ) -> ChatResult:
        system_prompt = ""
        user_parts: list[str] = []
        for m in messages:
            if isinstance(m, SystemMessage):
                system_prompt = m.content
            else:
                user_parts.append(m.content)
        user_message = "\n".join(user_parts)

        content = ollama_chat(
            system_prompt,
            user_message,
            json_schema=self.json_schema,
            model=self.model,
            temperature=self.temperature,
        )
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=content))])
