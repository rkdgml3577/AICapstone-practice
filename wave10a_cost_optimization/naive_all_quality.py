"""
나이브 버전: 3단계 파이프라인(라우팅/분류 -> 리서치 -> 작성)이
전부 고품질 모델(quality_llm) 단가로 계산된다고 가정한다.

단순 분류 단계에도 비싼 모델을 그대로 쓰는 것이 이 버전의 문제점이다.
"""

from pricing import QUALITY_MODEL_PRICE_PER_1K_TOKENS, estimate_cost

# 3단계 토큰 사용량 가정치
STAGES = {
    "routing_classification": 200,   # 라우팅/분류
    "research": 1500,                # 리서치
    "writing": 1000,                 # 작성
}


def main() -> None:
    print("[나이브] 모든 단계가 quality_llm 단가를 사용")
    print(f"  quality_llm 단가: ${QUALITY_MODEL_PRICE_PER_1K_TOKENS} / 1K tokens (예시 단가)")
    print()

    total_cost = 0.0
    for stage_name, tokens in STAGES.items():
        cost = estimate_cost(tokens, QUALITY_MODEL_PRICE_PER_1K_TOKENS)
        total_cost += cost
        print(f"  - {stage_name:24s}: {tokens:5d} tokens -> ${cost:.6f}")

    print()
    print(f"  총 비용(나이브): ${total_cost:.6f}")

    # 다음 스크립트(improved_split_models.py / run.sh)가 그대로 이용할 수 있도록 출력
    print(f"NAIVE_TOTAL_COST={total_cost:.8f}")


if __name__ == "__main__":
    main()
