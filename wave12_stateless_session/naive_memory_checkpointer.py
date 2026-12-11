"""
나이브한 접근: 그래프 코드 안에서 in-memory checkpointer를 직접 생성한다.

MemorySaver와 동일한 성질(프로세스 메모리 안의 dict에만 상태를 저장)을 재현한
최소 스텁이다. 실제 서버가 재시작되면 이 dict는 통째로 사라진다 — 그 순간을
"새 InMemoryCheckpointer() 인스턴스 생성"으로 시뮬레이션한다.
"""

from __future__ import annotations


class InMemoryCheckpointer:
    """MemorySaver를 흉내낸 in-memory checkpointer.

    thread_id -> [message, ...] 형태의 dict를 인스턴스 속성으로 들고 있다.
    프로세스가 재시작되면(=새 인스턴스가 생성되면) 이 dict는 빈 상태로
    다시 시작되므로, 이전에 저장된 대화 이력은 전부 사라진다.
    """

    def __init__(self) -> None:
        self._store: dict[str, list[str]] = {}

    def save(self, thread_id: str, message: str) -> None:
        self._store.setdefault(thread_id, []).append(message)

    def load(self, thread_id: str) -> list[str]:
        return list(self._store.get(thread_id, []))


if __name__ == "__main__":
    # 1) 첫 번째 "프로세스"에서 대화 두 건을 저장한다.
    checkpointer = InMemoryCheckpointer()
    checkpointer.save("abc", "제 이름은 김영희입니다")
    checkpointer.save("abc", "제 이름이 뭐였죠?")
    print(f"[재시작 전] thread_id=abc 저장된 메시지: {checkpointer.load('abc')}")

    # 2) "Backend 프로세스 재시작"을 시뮬레이션한다.
    #    실제로는 서버 프로세스가 죽었다 다시 뜨는 것이지만, 여기서는
    #    완전히 새로운 InMemoryCheckpointer() 인스턴스를 만드는 것으로
    #    "메모리 안의 dict가 통째로 초기화된다"는 핵심 성질을 재현한다.
    restarted_checkpointer = InMemoryCheckpointer()
    restored = restarted_checkpointer.load("abc")
    print(f"[재시작 후] thread_id=abc 복원된 메시지: {restored}")

    if restored == []:
        print("결과: 대화 이력이 완전히 소실되었다 (MemorySaver의 한계 재현됨)")
    else:
        print("결과: 예상과 다르게 데이터가 남아있다 (버그 확인 필요)")
