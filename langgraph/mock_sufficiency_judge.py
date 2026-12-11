# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""
07_Dynamic_Planning_langgraph 공용 mock 모듈.

실제 프로덕션 코드에서는 `is_sufficient`가 quality_llm.with_structured_output(ReplanDecision)으로
LLM이 판단하고, research는 실제 MCP 도구를 호출한다. 이 실습(LangGraph 버전)에서도 원본
07_Dynamic_Planning/mock_sufficiency_judge.py와 동일하게 외부 API 호출 없이 핵심 성질만
결정론적 mock으로 재현한다 — 두 구현(원본 vs LangGraph)이 같은 시나리오로 비교 가능하도록
숫자와 문구를 그대로 맞췄다.
"""

QUERY_A = "DB 다운 대응 가이드"
QUERY_B = "DB 관련 모든 incident 빠짐없이"

# task-0의 1차 검색 결과 (쿼리별로 다름 — 원본과 동일한 데이터)
MOCK_TASK0_RESULTS = {
    QUERY_A: [
        "운영 매뉴얼: DB 다운 대응 절차 v3",
        "incident-014: 유사 DB 다운 사례 및 조치 내역",
    ],
    QUERY_B: [
        "incident-101: 최근 DB 커넥션 풀 고갈 사고",
    ],
}

# replan이 추가하는 gap task의 결과 (시나리오B에서만 쓰임)
MOCK_GAP_RESULTS = [
    "incident-088: DB 디스크 풀 사고",
    "incident-073: 리플리케이션 지연 사고",
    "incident-052: 커넥션 타임아웃 사고",
    "incident-039: 백업 실패로 인한 DB 다운 사고",
]


def mock_search(query: str, task_id: str) -> list[str]:
    """task_id에 해당하는 mock 검색 결과를 반환한다. 실제로는 MCP 검색 도구 호출."""
    if task_id == "task-0":
        return list(MOCK_TASK0_RESULTS.get(query, []))
    if task_id.startswith("task-gap-"):
        return list(MOCK_GAP_RESULTS)
    return []


def is_sufficient(query: str, collected: list[str]) -> tuple[bool, str]:
    """
    Research 결과가 raw material 수집 관점에서 충분한지 결정론적으로 판정한다.
    시나리오A(query=QUERY_A)는 항상 즉시 충분, 시나리오B(query=QUERY_B)는
    수집 건수가 5건 미만이면 부족, 5건 이상이면 충분 — 원본과 동일한 판정 기준.
    """
    if query == QUERY_A:
        return True, "요청이 특정 절차 하나를 묻고 있어 첫 검색 결과만으로 충분하다."
    if query == QUERY_B:
        if len(collected) >= 5:
            return True, f"수집 {len(collected)}건으로 '빠짐없이' 요구를 충족한다고 판단."
        return False, f"수집 {len(collected)}건만으로는 '빠짐없이' 요구를 충족하지 못한다고 판단."
    return True, "알 수 없는 쿼리 — 기본값으로 충분 처리."


if __name__ == "__main__":
    print("이 파일은 공용 mock 모듈입니다. improved_langgraph.py / naive_langgraph.py에서 import해서 씁니다.")
