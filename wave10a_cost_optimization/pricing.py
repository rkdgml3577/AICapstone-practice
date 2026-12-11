"""
예시 단가표 — 실제 요금표가 아니라 상대적 비율 비교 목적의 가정값이다.

주의:
- 아래 상수는 실제 OpenAI/Anthropic 등의 공식 가격을 그대로 옮긴 것이 아니다.
- "고품질 모델이 저비용 모델보다 대략 몇 배 비싼가"라는 상대적 비율을
  체감하기 위한 예시 단가일 뿐이며, 실습 시점의 실제 요금과 다를 수 있다.
- 실제 비용을 계산할 때는 각 모델 제공사의 공식 가격표를 확인해야 한다.
"""

# 예시 단가 — 실제 요금표 아님, 상대적 비율 비교 목적 (1,000 토큰당 USD)
QUALITY_MODEL_PRICE_PER_1K_TOKENS = 0.005    # 예: 고품질 모델(quality_llm) 가정 단가
FAST_MODEL_PRICE_PER_1K_TOKENS = 0.00015     # 예: 저비용 모델(fast_llm) 가정 단가


def estimate_cost(tokens: int, price_per_1k: float) -> float:
    """토큰 수와 1,000토큰당 단가로 비용(USD)을 계산한다.

    Args:
        tokens: 사용된 토큰 수.
        price_per_1k: 1,000 토큰당 단가(USD). pricing.py의 예시 상수 사용을 권장.

    Returns:
        계산된 비용(USD).
    """
    return (tokens / 1000) * price_per_1k
