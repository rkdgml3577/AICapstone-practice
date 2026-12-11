"""
naive_no_validation.py
Wave 8의 "나이브한 접근": 검증 없이 draft를 그대로 finalize.

# 나이브: 검증 없이 draft를 그대로 finalize
async def finalize_node(state: SupervisorState) -> dict:
    return {"messages": [AIMessage(content=state["draft_response"])]}   # 품질 미달이어도 그대로 전달

Writing 결과가 얼마나 짧고 부실하든 상관없이, 단 한 번 작성한 뒤
검증 절차 없이 즉시 사용자에게 노출한다.
"""

from mock_writer import write_draft


def finalize_node_naive() -> dict:
    """검증 없이 1회 작성한 draft를 그대로 최종 응답으로 확정한다."""
    draft = write_draft(1)  # 단 1회만 작성, 재시도/검증 없음
    final_response = draft  # 그대로 노출 (품질 미달이어도 무조건 전달)
    return {
        "final_response": final_response,
        "writing_attempts": 1,
        "validation_attempts": 0,
    }


def main() -> None:
    result = finalize_node_naive()
    print(f"[최종 응답]\n{result['final_response']}")
    print(f"\n(글자 수: {len(result['final_response'])}자)")
    print(f"writing_attempts={result['writing_attempts']}, "
          f"validation_attempts={result['validation_attempts']}")


if __name__ == "__main__":
    main()
