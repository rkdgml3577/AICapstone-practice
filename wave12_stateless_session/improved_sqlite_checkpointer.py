"""
개선된 접근: checkpointer를 외부 저장소(파일 기반 DB)에 위임한다.

원본(진화관점 Wave 12 / 개념맵 Ch12)은 `AsyncPostgresSaver`로 PostgreSQL에
상태를 영속화한다. 이 실습에서는 Docker 없이도 "외부의, 영속적인, 재시작에도
살아남는 저장소"라는 동일한 원칙을 확인할 수 있도록, Python 표준 라이브러리
`sqlite3`만으로 실제 디스크 파일(checkpoint.db)에 상태를 저장하는 SQLite 버전으로
대체했다. 프로세스가 재시작돼도 파일은 디스크에 그대로 남아있다는 점에서
AsyncPostgresSaver가 PostgreSQL에 대해 갖는 성질과 동일하다.
"""

from __future__ import annotations

import os
import sqlite3

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "checkpoint.db")


class SqliteCheckpointer:
    """SQLite 파일(checkpoint.db)에 상태를 영속화하는 checkpointer.

    원본의 `create_checkpointer()` factory + `checkpointer.setup()`과 동일하게,
    인스턴스를 생성할 때마다 필요한 테이블을 idempotent하게 준비한다
    (이미 테이블이 있으면 아무 동작도 하지 않는다).
    """

    def __init__(self, db_path: str = DB_PATH) -> None:
        self.db_path = db_path
        self._setup()

    def _setup(self) -> None:
        # AsyncPostgresSaver.setup()과 동일한 역할: idempotent하게 테이블을 준비한다.
        conn = sqlite3.connect(self.db_path)
        try:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS checkpoints ("
                "thread_id TEXT NOT NULL, "
                "message TEXT NOT NULL"
                ")"
            )
            conn.commit()
        finally:
            conn.close()

    def save(self, thread_id: str, message: str) -> None:
        conn = sqlite3.connect(self.db_path)
        try:
            conn.execute(
                "INSERT INTO checkpoints (thread_id, message) VALUES (?, ?)",
                (thread_id, message),
            )
            conn.commit()
        finally:
            conn.close()

    def load(self, thread_id: str) -> list[str]:
        conn = sqlite3.connect(self.db_path)
        try:
            cursor = conn.execute(
                "SELECT message FROM checkpoints WHERE thread_id = ? ORDER BY rowid",
                (thread_id,),
            )
            return [row[0] for row in cursor.fetchall()]
        finally:
            conn.close()


if __name__ == "__main__":
    # 0) 깨끗한 상태에서 시작하기 위해 이전에 남은 DB 파일을 지운다.
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    # 1) 첫 번째 "프로세스"에서 checkpointer 인스턴스를 만들고 대화 두 건을 저장한다.
    checkpointer = SqliteCheckpointer()
    checkpointer.save("abc", "제 이름은 김영희입니다")
    checkpointer.save("abc", "제 이름이 뭐였죠?")
    print(f"[재시작 전] thread_id=abc 저장된 메시지: {checkpointer.load('abc')}")

    # 2) "Backend 프로세스 재시작"을 시뮬레이션한다.
    #    첫 번째 인스턴스와는 완전히 별개인 두 번째 SqliteCheckpointer() 인스턴스를
    #    만들지만, 같은 checkpoint.db 파일을 가리키므로(=같은 PostgreSQL을 다시
    #    연결하는 것과 동일한 원리) 디스크에 저장된 데이터를 그대로 읽어올 수 있다.
    restarted_checkpointer = SqliteCheckpointer()
    restored = restarted_checkpointer.load("abc")
    print(f"[재시작 후] thread_id=abc 복원된 메시지: {restored}")

    if restored == ["제 이름은 김영희입니다", "제 이름이 뭐였죠?"]:
        print("결과: 대화 이력이 파일 기반 저장소 덕분에 그대로 유지되었다")
    else:
        print("결과: 예상과 다르게 데이터가 유지되지 않았다 (버그 확인 필요)")
