"""
로컬 Ollama 모델(`qwen3:8b`)을 실제 LLM 백엔드로 사용하는
langchain_core.BaseChatModel 래퍼.

`langchain_core.BaseChatModel`을 상속해 Planning/Research/Writing 노드가
공통 인터페이스(`llm.invoke([...])`)로 호출할 수 있게 한다 — 로컬에서 실행
중인 Ollama 서버(`http://localhost:11434`)에 HTTP로 요청을 보낸다 — 비용이
전혀 들지 않고 인터넷 연결도 필요 없다.
`requests`/`ollama` 같은 추가 패키지 설치 없이 표준 라이브러리 `urllib`만으로
호출한다.

Ollama 0.5+가 지원하는 `format: <JSON Schema>` 구조화 출력 기능을 그대로
사용해, Planning 노드가 필요로 하는 `{"plan": ..., "tasks": [...]}` 형태를
강제한다. 이 모델도 결정론적이지 않다 — 매 호출이 로컬 모델의 실제 추론
결과이며, 온도(temperature)에 따라 매번 다르게 응답할 수 있다.

사전 조건: `ollama serve`가 실행 중이어야 하고, `ollama pull qwen3:8b`로
모델이 로컬에 받아져 있어야 한다.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any, Optional

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage
from langchain_core.outputs import ChatGeneration, ChatResult

OLLAMA_URL = "http://localhost:11434/api/chat"


class OllamaChatModel(BaseChatModel):
    """로컬 Ollama 서버를 호출해 실제 응답을 받아오는 채팅 모델.

    Args:
        model: Ollama에 받아져 있는 모델 이름 (기본 qwen3:8b).
        system_prompt: 시스템 메시지로 넘길 역할 지시문.
        json_schema: 지정하면 Ollama의 `format` 파라미터로 구조화 출력을
            강제하고, 응답 content는 그 구조화 결과의 JSON 문자열이 된다.
            지정하지 않으면 자유 형식 텍스트를 그대로 받는다.
        temperature: 응답의 다양성(무작위성) 정도.
        timeout_sec: HTTP 요청 타임아웃(초) — 로컬 CPU/GPU 추론은 첫 호출 시
            모델 로딩 때문에 특히 느릴 수 있어 넉넉히 잡는다.
    """

    model: str = "qwen3:8b"
    system_prompt: str = ""
    json_schema: Optional[dict] = None
    temperature: float = 0.7
    timeout_sec: int = 120

    @property
    def _llm_type(self) -> str:
        return "ollama-chat-model"

    def _generate(self, messages, stop=None, run_manager=None, **kwargs: Any) -> ChatResult:
        user_content = messages[-1].content

        chat_messages = []
        if self.system_prompt:
            chat_messages.append({"role": "system", "content": self.system_prompt})
        chat_messages.append({"role": "user", "content": user_content})

        payload: dict[str, Any] = {
            "model": self.model,
            "messages": chat_messages,
            "stream": False,
            "options": {"temperature": self.temperature},
        }
        if self.json_schema is not None:
            payload["format"] = self.json_schema

        req = urllib.request.Request(
            OLLAMA_URL,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout_sec) as resp:
                result = json.loads(resp.read())
        except urllib.error.URLError as e:
            raise RuntimeError(
                f"Ollama 서버({OLLAMA_URL})에 연결할 수 없습니다. "
                f"`ollama serve`가 실행 중인지, `ollama pull {self.model}`로 "
                f"모델을 받았는지 확인하세요. 원인: {e}"
            ) from e

        content = result["message"]["content"]
        message = AIMessage(
            content=content,
            response_metadata={
                "total_duration_ns": result.get("total_duration"),
                "eval_count": result.get("eval_count"),
                "model": result.get("model"),
            },
        )
        return ChatResult(generations=[ChatGeneration(message=message)])
