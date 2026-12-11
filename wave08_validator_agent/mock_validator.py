"""
mock_validator.py
Validator Agent(LLM-as-a-Judge)를 흉내낸 모의(mock) 모듈.

실제 구현은 quality_llm.with_structured_output(ValidationResult)로
relevance/completeness/clarity/domain appropriateness 네 기준을 평가하지만,
이 실습에서는 그 판단을 아주 단순한 규칙으로 대체한다:
  draft 길이가 30자 미만이면 "정보가 부족하다"고 보고 불합격 처리한다.
"""

MIN_ACCEPTABLE_LENGTH = 30


def validate(draft: str) -> dict:
    """draft를 검증하고 {"is_acceptable": bool, "feedback": str}를 반환한다."""
    if len(draft) < MIN_ACCEPTABLE_LENGTH:
        return {
            "is_acceptable": False,
            "feedback": (
                f"응답이 너무 짧습니다({len(draft)}자, 최소 {MIN_ACCEPTABLE_LENGTH}자 필요). "
                "절차를 단계별로 구체적으로 설명해 주세요."
            ),
        }

    return {
        "is_acceptable": True,
        "feedback": "",
    }
