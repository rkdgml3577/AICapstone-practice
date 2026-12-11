"""
개선 버전: 3단계 파이프라인 중 라우팅/분류 단계만 저비용 모델(fast_llm) 단가로
전환하고, 리서치/작성 단계는 여전히 고품질 모델(quality_llm) 단가를 사용한다.

나이브 버전(naive_all_quality.py) 대비 총비용이 얼마나 줄었는지
퍼센트로 계산해 출력한다.
"""

from pricing import (
    FAST_MODEL_PRICE_PER_1K_TOKENS,
    QUALITY_MODEL_PRICE_PER_1K_TOKENS,
    estimate_cost,
)
from naive_all_quality import STAGES

# 단계별로 사용할 모델 단가를 분리 배정
STAGE_PRICE = {
    "routing_classification": FAST_MODEL_PRICE_PER_1K_TOKENS,   # 단순 분류 -> fast_llm
    "research": QUALITY_MODEL_PRICE_PER_1K_TOKENS,               # 품질 중요 -> quality_llm
    "writing": QUALITY_MODEL_PRICE_PER_1K_TOKENS,                # 품질 중요 -> quality_llm
}


def compute_naive_total() -> float:
    return sum(
        estimate_cost(tokens, QUALITY_MODEL_PRICE_PER_1K_TOKENS)
        for tokens in STAGES.values()
    )


def main() -> None:
    print("[개선] 라우팅/분류 단계만 fast_llm 단가로 분리")
    print(f"  fast_llm 단가:    ${FAST_MODEL_PRICE_PER_1K_TOKENS} / 1K tokens (예시 단가)")
    print(f"  quality_llm 단가: ${QUALITY_MODEL_PRICE_PER_1K_TOKENS} / 1K tokens (예시 단가)")
    print()

    improved_total = 0.0
    for stage_name, tokens in STAGES.items():
        price = STAGE_PRICE[stage_name]
        cost = estimate_cost(tokens, price)
        improved_total += cost
        model_label = "fast_llm" if price == FAST_MODEL_PRICE_PER_1K_TOKENS else "quality_llm"
        print(f"  - {stage_name:24s}: {tokens:5d} tokens ({model_label:11s}) -> ${cost:.6f}")

    naive_total = compute_naive_total()

    print()
    print(f"  총 비용(개선):   ${improved_total:.6f}")
    print(f"  총 비용(나이브, 비교용 재계산): ${naive_total:.6f}")

    reduction_pct = (1 - (improved_total / naive_total)) * 100
    print()
    print(f"  비용 절감률: {reduction_pct:.2f}% (나이브 대비)")

    print(f"IMPROVED_TOTAL_COST={improved_total:.8f}")
    print(f"REDUCTION_PCT={reduction_pct:.4f}")


if __name__ == "__main__":
    main()
