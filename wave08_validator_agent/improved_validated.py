"""
improved_validated.py
Wave 8의 "개선된 접근": writing_attempts / validation_attempts 이중 카운터로
안전장치를 두고, 한계 도달 시에도 draft를 그대로 전달하는
Graceful Degradation을 적용한다.

MAX_WRITING_ATTEMPTS = 2    # 최초 1회 + 재시도 1회
MAX_VALIDATION_ROUNDS = 3   # 방어적 hard stop

def route_after_validation(state) -> Literal["retry_writing", "finalize"]:
    if state.get("validation_result", {}).get("is_acceptable", True):
        return "finalize"
    if state.get("validation_attempts", 0) >= MAX_VALIDATION_ROUNDS: return "finalize"
    if state.get("writing_attempts", 0) >= MAX_WRITING_ATTEMPTS: return "finalize"
    return "retry_writing"

async def finalize_node(state: SupervisorState) -> dict:
    draft = state.get("draft_response")
    if draft is None:
        final = "죄송합니다. 요청 처리 중 문제가 발생했습니다."
    elif not state.get("validation_result", {}).get("is_acceptable", True):
        final = draft + "\n\n---\n*응답 품질 기준에 완전히 도달하지 못했습니다.*"
    else:
        final = draft
    return {"messages": [AIMessage(content=final)]}
"""

from mock_validator import validate
from mock_writer import write_draft

MAX_WRITING_ATTEMPTS = 2    # 최초 1회 + 재시도 1회
MAX_VALIDATION_ROUNDS = 3   # 방어적 hard stop


def route_after_validation(state: dict) -> str:
    """Literal["retry_writing", "finalize"]와 동등한 라우팅 로직."""
    if state.get("validation_result", {}).get("is_acceptable", True):
        return "finalize"
    if state.get("validation_attempts", 0) >= MAX_VALIDATION_ROUNDS:
        return "finalize"
    if state.get("writing_attempts", 0) >= MAX_WRITING_ATTEMPTS:
        return "finalize"
    return "retry_writing"


def finalize_node(state: dict) -> dict:
    """검증 결과에 따라 최종 응답을 확정한다 (Graceful Degradation)."""
    draft = state.get("draft_response")
    if draft is None:
        final = "죄송합니다. 요청 처리 중 문제가 발생했습니다."
    elif not state.get("validation_result", {}).get("is_acceptable", True):
        final = draft + "\n\n---\n*응답 품질 기준에 완전히 도달하지 못했습니다.*"
    else:
        final = draft
    return {"final_response": final}


def run_validated_writing_loop() -> dict:
    """execute_writing -> validator -> route_after_validation 순환을 실행한다."""
    state: dict = {
        "draft_response": None,
        "writing_attempts": 0,
        "validation_attempts": 0,
        "validation_result": {},
    }

    while True:
        # --- execute_writing ---
        # writing_attempts는 성공/실패와 무관하게 항상 증가시켜야
        # 무한 루프 방지 장치가 확실히 동작한다.
        state["writing_attempts"] += 1
        draft = write_draft(state["writing_attempts"])
        state["draft_response"] = draft
        print(f"  [작성 시도 #{state['writing_attempts']}] draft: {draft!r}")

        # --- validator ---
        state["validation_attempts"] += 1
        result = validate(draft)
        state["validation_result"] = result
        verdict = "합격" if result["is_acceptable"] else "불합격"
        print(f"  [검증 시도 #{state['validation_attempts']}] 판정: {verdict}"
              + (f" ({result['feedback']})" if result["feedback"] else ""))

        # --- route_after_validation ---
        route = route_after_validation(state)
        if route == "finalize":
            break
        # retry_writing: 다음 루프에서 write_draft를 다시 호출

    result = finalize_node(state)
    return {
        "final_response": result["final_response"],
        "writing_attempts": state["writing_attempts"],
        "validation_attempts": state["validation_attempts"],
    }


def main() -> None:
    result = run_validated_writing_loop()
    print(f"\n[최종 응답]\n{result['final_response']}")
    print(f"\nwriting_attempts={result['writing_attempts']}, "
          f"validation_attempts={result['validation_attempts']}")


if __name__ == "__main__":
    main()
