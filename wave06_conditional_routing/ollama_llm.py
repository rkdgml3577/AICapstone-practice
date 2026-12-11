"""
로컬 Ollama 모델(`qwen3:8b`)을 호출해 구조화 출력을 받아오는 최소 헬퍼.

naive_two_way.py와 improved_gate.py가 공유한다 — 둘 다 "실제 LLM planning 호출"이
필요하지만 schema가 다르다(나이브는 agent가 research/writing 2종뿐이고
needs_analysis 필드 자체가 없음, 개선은 agent 3종 + needs_analysis 포함).

표준 라이브러리 `urllib`만으로 Ollama REST API(`/api/chat`)를 호출하고, Ollama
0.5+의 구조화 출력 기능(`format: <JSON Schema>`)으로 응답 형식을 강제한다. 비용이
전혀 들지 않고 인터넷 연결도 필요 없다 — 로컬에서 실행 중인 Ollama 서버
(`http://localhost:11434`)에 요청을 보낸다.

사전 조건: `ollama serve`가 실행 중이어야 하고, `ollama pull qwen3:8b`로 모델이
로컬에 받아져 있어야 한다.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request

OLLAMA_URL = "http://localhost:11434/api/chat"
DEFAULT_MODEL = "qwen3:8b"

# 나이브: NaiveTaskSpec과 동일한 모양 — agent가 research/writing 2종뿐이고
# needs_analysis·plan 필드 자체가 없다(애초에 "분석"이라는 선택지가 없다는 게 핵심).
NAIVE_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "tasks": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "description": {"type": "string"},
                    "agent": {"type": "string", "enum": ["research", "writing"]},
                },
                "required": ["id", "description", "agent"],
            },
        },
    },
    "required": ["tasks"],
}

NAIVE_SYSTEM_PROMPT = (
    "당신은 ICT 운영 지원 Supervisor의 planning 노드다. 사용자 요청을 보고 이를 "
    "수행할 task 목록을 만들어라. 각 task의 agent는 research(검색/조사) 또는 "
    "writing(최종 답변 작성) 둘 중 하나만 쓸 수 있다 — 그 외 분류는 존재하지 않는다."
)

# 개선: PlanDecision과 동일한 모양 — agent에 analysis가 추가되고, needs_analysis로
# 분석 필요 여부를 먼저 선언하게 한다. 이 선언과 tasks 내용이 실제로 일치하는지는
# gate_node(코드)가 별도로 검증한다 — 모델이 스스로 안 지킬 수 있다는 전제다.
PLAN_JSON_SCHEMA = {
    "type": "object",
    "properties": {
        "plan": {"type": "string"},
        "needs_analysis": {"type": "boolean"},
        "tasks": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "id": {"type": "string"},
                    "description": {"type": "string"},
                    "agent": {
                        "type": "string",
                        "enum": ["research", "analysis", "writing"],
                    },
                },
                "required": ["id", "description", "agent"],
            },
        },
    },
    "required": ["plan", "needs_analysis", "tasks"],
}

PLANNING_SYSTEM_PROMPT = (
    "당신은 ICT 운영 지원 Supervisor의 planning 노드다. 사용자 요청을 보고 "
    "작업 계획(plan)을 세우고, 분석(패턴 식별·비교/분류·통합·우선순위화)이 "
    "필요한지(needs_analysis)를 먼저 판단한 뒤, 이를 수행할 task 목록을 만들어라. "
    "각 task의 agent는 research(검색/조사), analysis(패턴 비교·분류 등 분석), "
    "writing(최종 답변 작성) 중 하나다. "
    "needs_analysis가 false면 tasks에 agent=analysis인 항목을 절대 넣지 마라 — "
    "이 규칙을 지키는지는 별도로 코드가 다시 한번 검증한다."
)


def _call_ollama(
    system_prompt: str, user_request: str, schema: dict,
    model: str = DEFAULT_MODEL, timeout_sec: float = 120.0,
) -> tuple[dict, dict]:
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_request},
        ],
        "stream": False,
        "format": schema,
        "options": {"temperature": 0.7},
    }
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        OLLAMA_URL, data=data, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            body = json.loads(resp.read().decode("utf-8"))
    except urllib.error.URLError as exc:
        raise RuntimeError(
            f"Ollama 서버({OLLAMA_URL})에 연결할 수 없습니다 — "
            f"'ollama serve'가 실행 중인지 확인하세요. 원인: {exc}"
        ) from exc

    content = body["message"]["content"]
    result = json.loads(content)
    tokens = (body.get("prompt_eval_count") or 0) + (body.get("eval_count") or 0)
    usage = {"model": model, "tokens": tokens}
    return result, usage


def call_naive_planning_llm(
    user_request: str, model: str = DEFAULT_MODEL
) -> tuple[dict, dict]:
    """나이브 버전 — agent가 research/writing 2종뿐인 schema로 호출한다."""
    return _call_ollama(NAIVE_SYSTEM_PROMPT, user_request, NAIVE_JSON_SCHEMA, model)


def call_planning_llm(
    user_request: str, model: str = DEFAULT_MODEL
) -> tuple[dict, dict]:
    """개선 버전 — agent 3종 + needs_analysis를 포함한 PlanDecision schema로 호출한다.

    받은 JSON을 코드가 보정하지 않고 그대로 반환한다(보정은 gate_node의 역할)."""
    return _call_ollama(PLANNING_SYSTEM_PROMPT, user_request, PLAN_JSON_SCHEMA, model)
