"""
개선된 접근: SupervisorDeps dataclass + functools.partial로 의존성을 명시적으로 주입한다.

진화관점(12) Wave 13 원본 코드:

    @dataclass
    class SupervisorDeps:
        fast_llm: BaseChatModel
        quality_llm: BaseChatModel
        research_agent: Any
        writing_agent: Any
        analysis_agent: Any
        validator_llm: BaseChatModel

    async def build_supervisor_graph(checkpointer):
        deps = await build_supervisor_deps()   # 1회 생성
        workflow = StateGraph(SupervisorState)
        workflow.add_node("routing", partial(nodes.routing_node, deps=deps))
        workflow.add_node("planning", partial(nodes.planning_node, deps=deps))
        workflow.add_node("finalize", nodes.finalize_node)  # partial 없이 직접 등록
        return workflow.compile(checkpointer=checkpointer)

이 파일은 원본의 LLM/sub-agent 타입을 표준 라이브러리만으로 축약한 버전이다.
핵심은 동일하다: planning_node는 순수 함수이고, 의존성(deps)은 함수 시그니처에
명시적으로 드러난다 -- closure도, 모듈 전역 변수도 없다.
"""

from dataclasses import dataclass
from functools import partial


@dataclass
class SupervisorDeps:
    fast_llm: str
    quality_llm: str


def planning_node(state, deps: SupervisorDeps) -> str:
    # closure도 전역 변수도 없다 -- 필요한 의존성은 전부 deps 인자로 명시적으로 들어온다.
    return f"planned using {deps.fast_llm}"


if __name__ == "__main__":
    # 1) SupervisorDeps를 한 번 생성한다 (원본의 build_supervisor_deps()에 해당)
    deps = SupervisorDeps(fast_llm="fast-model-stub", quality_llm="quality-model-stub")

    # 2) functools.partial로 deps를 미리 고정해 노드에 주입한다
    #    (원본의 workflow.add_node("planning", partial(nodes.planning_node, deps=deps)))
    bound_planning_node = partial(planning_node, deps=deps)

    # 3) mock state로 호출 -- 독립 파일로 옮겨져 있어도 문제없이 동작한다
    state = {"query": "테스트 쿼리"}
    result = bound_planning_node(state)
    print(f"[partial로 주입된 노드 호출 -- 성공] {result}")
    print()

    # 4) 단위 테스트 가능성 증명: partial 없이도 deps만 명시적으로 넘기면
    #    똑같은 함수를 어떤 숨은 상태도 없이 독립적으로 호출/테스트할 수 있다.
    test_deps = SupervisorDeps(fast_llm="unit-test-model", quality_llm="unused")
    test_result = planning_node({"query": "unit test state"}, deps=test_deps)
    assert test_result == "planned using unit-test-model"
    print(f"[단위 테스트처럼 deps만 바꿔서 직접 호출 -- 성공] {test_result}")
    print("-> closure나 전역 상태 없이, deps 하나만 바꿔 끼우면 완전히 독립적으로 테스트할 수 있다.")
