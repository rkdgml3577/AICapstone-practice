"""
나이브한 접근: 노드 함수가 closure 안의 지역 변수(fast_llm)에 암묵적으로 의존한다.

진화관점(12) Wave 13 원본 코드:

    # 나이브: 노드 함수를 nodes/planning.py로 그냥 옮김
    # nodes/planning.py
    async def planning_node(state: SupervisorState) -> dict:
        decision = await fast_llm.with_structured_output(PlanDecision).ainvoke([...])
        # NameError: fast_llm이 정의되지 않음 -- build_supervisor_graph()의 closure 안에서만 존재했다

이 파일은 그 상황을 실제로 재현한다.
- build_supervisor_graph()는 v1처럼 fast_llm을 closure 안에 감춰둔 채 planning_node를 만든다.
  closure를 통해서만 호출하면 문제없이 동작한다.
- planning_node_moved_to_own_file()은 "이 함수를 별도 파일(nodes/planning.py)로 옮겼다"는
  상황을 흉내낸 것으로, closure 밖에서 독립적으로 정의되어 fast_llm이라는 이름을 모듈 스코프
  어디에도 갖고 있지 않다. 그래서 직접 호출하면 진짜 NameError가 발생한다.
"""

import traceback


def build_supervisor_graph():
    """v1 스타일: LLM·의존성이 closure 안에 숨어 있다."""
    fast_llm = "fast-model-stub"

    def planning_node(state):
        # fast_llm은 이 함수를 감싸는 build_supervisor_graph()의 지역 변수다.
        # closure를 통해서만 접근 가능하다 -- 이 함수를 파일 밖으로 옮기면 이 접근은 깨진다.
        return f"planned using {fast_llm}"

    return planning_node


# "나이브하게 nodes/planning.py로 그냥 옮겼다"고 가정한 함수.
# 독립 모듈로 옮겨졌으니 이 함수 바깥(모듈 스코프)에 fast_llm이 정의돼 있어야 하는데,
# 실제로는 어디에도 정의돼 있지 않다 -- v1 원본 버그를 그대로 재현.
def planning_node_moved_to_own_file(state):
    # NameError: fast_llm이 정의되지 않음 -- build_supervisor_graph()의 closure 안에서만 존재했다
    return f"planned using {fast_llm}"


if __name__ == "__main__":
    # 1) closure를 통해 호출하면 정상 동작한다 (아직 파일을 안 옮긴 v1 상태와 동일)
    planning_node = build_supervisor_graph()
    state = {"query": "테스트 쿼리"}
    result = planning_node(state)
    print(f"[closure 경유 호출 -- 정상] {result}")
    print()

    # 2) 하지만 "파일만 옮긴" 버전을 독립적으로 호출하면 진짜 NameError가 난다
    print("[독립 파일로 옮긴 함수를 직접 호출 시도]")
    try:
        result = planning_node_moved_to_own_file(state)
        print(f"예상과 다르게 성공: {result}")
    except NameError:
        print("실제로 발생한 NameError (traceback 원문):")
        print("-" * 60)
        traceback.print_exc()
        print("-" * 60)
        print(
            "-> fast_llm은 build_supervisor_graph()의 closure 안에서만 존재했다. "
            "노드 함수를 그대로 파일만 옮기면 이 암묵적 의존(Hidden Dependency)이 깨진다."
        )
