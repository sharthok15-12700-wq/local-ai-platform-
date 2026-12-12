'''
# backend/app/db/sqlite_store.py

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional


def _backend_dir() -> Path:
    # .../backend
    return Path(__file__).resolve().parents[2]


def default_db_path() -> str:
    # backend/app_data/localai.sqlite
    p = _backend_dir() / "app_data" / "localai.sqlite"
    p.parent.mkdir(parents=True, exist_ok=True)
    return str(p)


def normalize_question(q: str) -> str:
    """
    Case-insensitive + whitespace-normalized key.
    - lowercases
    - strips leading/trailing whitespace
    - collapses internal whitespace runs to single spaces
    """
    return " ".join((q or "").strip().lower().split())


class SQLiteStore:
    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or default_db_path()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            cur = conn.cursor()

            # Chat history table
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS chat_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    question TEXT NOT NULL,
                    answer TEXT NOT NULL,
                    citations_json TEXT NOT NULL
                )
                """
            )

            # Corrections table
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS corrections (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    question TEXT NOT NULL,
                    original_answer TEXT NOT NULL,
                    corrected_answer TEXT NOT NULL,
                    note TEXT
                )
                """
            )

            conn.commit()

            # ---- Simple migration: add question_key if missing ----
            cur.execute("PRAGMA table_info(corrections)")
            cols = [row[1] for row in cur.fetchall()]
            if "question_key" not in cols:
                cur.execute("ALTER TABLE corrections ADD COLUMN question_key TEXT")
                conn.commit()

    # -------------------------
    # Chat history
    # -------------------------
    def save_chat(
        self,
        question: str,
        answer: str,
        citations: List[Dict[str, Any]],
    ) -> int:
        created_at = datetime.utcnow().isoformat()
        citations_json = json.dumps(citations, ensure_ascii=False)

        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO chat_messages (created_at, question, answer, citations_json)
                VALUES (?, ?, ?, ?)
                """,
                (created_at, question, answer, citations_json),
            )
            conn.commit()
            return int(cur.lastrowid)

    def list_chat(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT id, created_at, question, answer, citations_json
                FROM chat_messages
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            )
            rows = cur.fetchall()

        out: List[Dict[str, Any]] = []
        for r in rows:
            out.append(
                {
                    "id": r["id"],
                    "created_at": r["created_at"],
                    "question": r["question"],
                    "answer": r["answer"],
                    "citations": json.loads(r["citations_json"]) if r["citations_json"] else [],
                }
            )
        return out

    # -------------------------
    # Corrections
    # -------------------------
    def save_correction(
        self,
        question: str,
        original_answer: str,
        corrected_answer: str,
        note: Optional[str] = None,
    ) -> int:
        created_at = datetime.utcnow().isoformat()
        qkey = normalize_question(question)

        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO corrections (created_at, question, question_key, original_answer, corrected_answer, note)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (created_at, question, qkey, original_answer, corrected_answer, note),
            )
            conn.commit()
            return int(cur.lastrowid)

    def list_corrections(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT id, created_at, question, original_answer, corrected_answer, note
                FROM corrections
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            )
            rows = cur.fetchall()

        out: List[Dict[str, Any]] = []
        for r in rows:
            out.append(
                {
                    "id": r["id"],
                    "created_at": r["created_at"],
                    "question": r["question"],
                    "original_answer": r["original_answer"],
                    "corrected_answer": r["corrected_answer"],
                    "note": r["note"],
                }
            )
        return out

    def get_latest_correction(self, question: str) -> Optional[Dict[str, Any]]:
        qkey = normalize_question(question)

        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT id, created_at, question, original_answer, corrected_answer, note
                FROM corrections
                WHERE question_key = ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (qkey,),
            )
            row = cur.fetchone()

        if not row:
            return None

        return {
            "id": row["id"],
            "created_at": row["created_at"],
            "question": row["question"],
            "original_answer": row["original_answer"],
            "corrected_answer": row["corrected_answer"],
            "note": row["note"],
        }
'''

'''
# backend/app/db/sqlite_store.py

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional


# =========================================================
# Database path helpers
# =========================================================

def _backend_dir() -> Path:
    # .../backend
    return Path(__file__).resolve().parents[2]


def default_db_path() -> str:
    # backend/app_data/localai.sqlite
    p = _backend_dir() / "app_data" / "localai.sqlite"
    p.parent.mkdir(parents=True, exist_ok=True)
    return str(p)


def normalize_question(q: str) -> str:
    """
    Case-insensitive + whitespace-normalized question key.

    - lowercases
    - strips leading/trailing whitespace
    - collapses internal whitespace runs to single spaces
    """
    return " ".join((q or "").strip().lower().split())


# =========================================================
# SQLite Store
# =========================================================

class SQLiteStore:

    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or default_db_path()
        self._init_db()


    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn


    # =====================================================
    # Database initialization + migrations
    # =====================================================

    def _init_db(self) -> None:

        with self._connect() as conn:

            cur = conn.cursor()

            # -------------------------------------------------
            # General chat history
            # -------------------------------------------------

            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS chat_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    question TEXT NOT NULL,
                    answer TEXT NOT NULL,
                    citations_json TEXT NOT NULL
                )
                """
            )

            # -------------------------------------------------
            # Human corrections
            # -------------------------------------------------

            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS corrections (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    question TEXT NOT NULL,
                    original_answer TEXT NOT NULL,
                    corrected_answer TEXT NOT NULL,
                    note TEXT
                )
                """
            )

            # -------------------------------------------------
            # Persistent Research Experts
            # -------------------------------------------------

            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS research_experts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    name TEXT NOT NULL,
                    research_focus TEXT,
                    sources_json TEXT NOT NULL,
                    profile_json TEXT
                )
                """
            )

            # -------------------------------------------------
            # Research Expert conversation history
            # -------------------------------------------------

            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS expert_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    expert_id INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    question TEXT NOT NULL,
                    answer TEXT NOT NULL,
                    citations_json TEXT NOT NULL
                )
                """
            )

            conn.commit()

            # =================================================
            # Corrections migrations
            # =================================================

            cur.execute(
                "PRAGMA table_info(corrections)"
            )

            correction_cols = [
                row[1]
                for row in cur.fetchall()
            ]

            # Question normalization key
            if "question_key" not in correction_cols:
                cur.execute(
                    """
                    ALTER TABLE corrections
                    ADD COLUMN question_key TEXT
                    """
                )
                conn.commit()

            # Trust layer
            if "is_supported" not in correction_cols:
                cur.execute(
                    """
                    ALTER TABLE corrections
                    ADD COLUMN is_supported INTEGER DEFAULT 1
                    """
                )
                conn.commit()

            if "support_note" not in correction_cols:
                cur.execute(
                    """
                    ALTER TABLE corrections
                    ADD COLUMN support_note TEXT
                    """
                )
                conn.commit()

            # Numeric support score for programmatic use
            if "support_score" not in correction_cols:
                cur.execute(
                    """
                    ALTER TABLE corrections
                    ADD COLUMN support_score REAL DEFAULT 1.0
                    """
                )
                conn.commit()

            # Link a correction to an exact Research Expert
            # conversation message.
            if "expert_message_id" not in correction_cols:
                cur.execute(
                    """
                    ALTER TABLE corrections
                    ADD COLUMN expert_message_id INTEGER
                    """
                )
                conn.commit()


    # =====================================================
    # General chat history
    # =====================================================

    def save_chat(
        self,
        question: str,
        answer: str,
        citations: List[Dict[str, Any]],
    ) -> int:

        created_at = datetime.utcnow().isoformat()

        citations_json = json.dumps(
            citations or [],
            ensure_ascii=False,
        )

        with self._connect() as conn:

            cur = conn.cursor()

            cur.execute(
                """
                INSERT INTO chat_messages (
                    created_at,
                    question,
                    answer,
                    citations_json
                )
                VALUES (?, ?, ?, ?)
                """,
                (
                    created_at,
                    question,
                    answer,
                    citations_json,
                ),
            )

            conn.commit()

            return int(
                cur.lastrowid
            )


    def list_chat(
        self,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:

        with self._connect() as conn:

            cur = conn.cursor()

            cur.execute(
                """
                SELECT
                    id,
                    created_at,
                    question,
                    answer,
                    citations_json
                FROM chat_messages
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            )

            rows = cur.fetchall()

        out: List[Dict[str, Any]] = []

        for row in rows:

            out.append(
                {
                    "id": row["id"],
                    "created_at": row["created_at"],
                    "question": row["question"],
                    "answer": row["answer"],
                    "citations": (
                        json.loads(
                            row["citations_json"]
                        )
                        if row["citations_json"]
                        else []
                    ),
                }
            )

        return out


    # =====================================================
    # Corrections
    # =====================================================

    def save_correction(
        self,
        question: str,
        original_answer: str,
        corrected_answer: str,
        note: Optional[str] = None,
        is_supported: int = 1,
        support_note: Optional[str] = None,
        support_score: float = 1.0,
        expert_message_id: Optional[int] = None,
    ) -> int:

        created_at = datetime.utcnow().isoformat()

        qkey = normalize_question(
            question
        )

        with self._connect() as conn:

            cur = conn.cursor()

            cur.execute(
                """
                INSERT INTO corrections (
                    created_at,
                    question,
                    question_key,
                    original_answer,
                    corrected_answer,
                    note,
                    is_supported,
                    support_note,
                    support_score,
                    expert_message_id
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    created_at,
                    question,
                    qkey,
                    original_answer,
                    corrected_answer,
                    note,
                    int(is_supported),
                    support_note,
                    float(support_score),
                    expert_message_id,
                ),
            )

            conn.commit()

            return int(
                cur.lastrowid
            )


    def list_corrections(
        self,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:

        with self._connect() as conn:

            cur = conn.cursor()

            cur.execute(
                """
                SELECT
                    id,
                    created_at,
                    question,
                    original_answer,
                    corrected_answer,
                    note,
                    is_supported,
                    support_note,
                    support_score,
                    expert_message_id
                FROM corrections
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            )

            rows = cur.fetchall()

        out: List[Dict[str, Any]] = []

        for row in rows:

            out.append(
                {
                    "id": row["id"],
                    "created_at": row["created_at"],
                    "question": row["question"],
                    "original_answer": row["original_answer"],
                    "corrected_answer": row["corrected_answer"],
                    "note": row["note"],
                    "is_supported": (
                        bool(
                            row["is_supported"]
                        )
                        if row["is_supported"] is not None
                        else True
                    ),
                    "support_note": (
                        row["support_note"]
                    ),
                "support_score": (
                    float(row["support_score"]) if row["support_score"] is not None else 1.0
                    ),
                "expert_message_id": (
                    row["expert_message_id"]
                ),
            }
        )

        return out


    def get_latest_correction(
        self,
        question: str,
    ) -> Optional[Dict[str, Any]]:
        """
        Return the latest NORMAL ASSISTANT correction only.

        Research Expert corrections are deliberately excluded.
        """

        qkey = normalize_question(
            question
        )

        with self._connect() as conn:

            cur = conn.cursor()

            cur.execute(
                """
                SELECT
                    id,
                    created_at,
                    question,
                    original_answer,
                    corrected_answer,
                    note,
                    is_supported,
                    support_note,
                    expert_message_id
                FROM corrections
                WHERE question_key = ?
                AND expert_message_id IS NULL
                ORDER BY id DESC
                LIMIT 1
                """,
                (
                    qkey,
                ),
            )

            row = cur.fetchone()

        if not row:
            return None

        return {
            "id": row["id"],
            "created_at": row["created_at"],
            "question": row["question"],
            "original_answer": row["original_answer"],
            "corrected_answer": row["corrected_answer"],
            "note": row["note"],
            "is_supported": (
                bool(row["is_supported"])
                if row["is_supported"] is not None
                else True
            ),
            "support_note": row["support_note"],
            "expert_message_id": row["expert_message_id"],
        }
        
    def get_latest_correction_for_expert(
        self,
        expert_id: int,
        question: str,
    ) -> Optional[Dict[str, Any]]:
        """
        Find the latest correction for this question
        specifically inside one Research Expert.

        This allows a corrected answer to be reused when the
        same question is asked again inside the SAME Expert,
        without leaking into other Experts or normal Assistant.
        """

        qkey = normalize_question(
            question
        )

        with self._connect() as conn:

            cur = conn.cursor()

            cur.execute(
                """
                SELECT
                    c.id,
                    c.created_at,
                    c.question,
                    c.original_answer,
                    c.corrected_answer,
                    c.note,
                    c.is_supported,
                    c.support_note,
                    c.expert_message_id
                FROM corrections AS c
                INNER JOIN expert_messages AS em
                    ON em.id = c.expert_message_id
                WHERE em.expert_id = ?
                AND c.question_key = ?
                AND c.expert_message_id IS NOT NULL
                ORDER BY c.id DESC
                LIMIT 1
                """,
                (
                    expert_id,
                    qkey,
                ),
            )

            row = cur.fetchone()

        if not row:
            return None

        return {
            "id": row["id"],
            "created_at": row["created_at"],
            "question": row["question"],
            "original_answer": row["original_answer"],
            "corrected_answer": row["corrected_answer"],
            "note": row["note"],
            "is_supported": (
                bool(row["is_supported"])
                if row["is_supported"] is not None
                else True
            ),
            "support_note": row["support_note"],
            "expert_message_id": row["expert_message_id"],
        }


    def get_latest_correction_for_expert_message(
        self,
        expert_message_id: int,
    ) -> Optional[Dict[str, Any]]:

        with self._connect() as conn:

            cur = conn.cursor()

            cur.execute(
                """
                SELECT
                    id,
                    created_at,
                    question,
                    original_answer,
                    corrected_answer,
                    note,
                    is_supported,
                    support_note,
                    expert_message_id
                FROM corrections
                WHERE expert_message_id = ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (
                    expert_message_id,
                ),
            )

            row = cur.fetchone()

        if not row:
            return None

        return {
            "id": row["id"],
            "created_at": row["created_at"],
            "question": row["question"],
            "original_answer": row["original_answer"],
            "corrected_answer": row["corrected_answer"],
            "note": row["note"],
            "is_supported": (
                bool(
                    row["is_supported"]
                )
                if row["is_supported"] is not None
                else True
            ),
            "support_note": (
                row["support_note"]
            ),
            "support_score": (
                float(row["support_score"]) if row["support_score"] is not None else 1.0
            ),
            "expert_message_id": (
                row["expert_message_id"]
            ),
        }


    def delete_correction_by_id(
        self,
        correction_id: int,
    ) -> int:

        with self._connect() as conn:

            cur = conn.cursor()

            cur.execute(
                """
                DELETE FROM corrections
                WHERE id = ?
                """,
                (
                    correction_id,
                ),
            )

            conn.commit()

            return int(
                cur.rowcount
            )


    def revert_latest_correction(
        self,
        question: str,
    ) -> Optional[int]:
        """
        Revert the latest NORMAL ASSISTANT correction only.
        """

        qkey = normalize_question(
            question
        )

        with self._connect() as conn:

            cur = conn.cursor()

            cur.execute(
                """
                SELECT id
                FROM corrections
                WHERE question_key = ?
                AND expert_message_id IS NULL
                ORDER BY id DESC
                LIMIT 1
                """,
                (
                    qkey,
                ),
            )

            row = cur.fetchone()

            if not row:
                return None

            correction_id = int(
                row["id"]
            )

            cur.execute(
                """
                DELETE FROM corrections
                WHERE id = ?
                """,
                (
                    correction_id,
                ),
            )

            conn.commit()

            return correction_id


    def revert_latest_expert_correction(
        self,
        expert_message_id: int,
    ) -> Optional[int]:

        with self._connect() as conn:

            cur = conn.cursor()

            cur.execute(
                """
                SELECT id
                FROM corrections
                WHERE expert_message_id = ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (
                    expert_message_id,
                ),
            )

            row = cur.fetchone()

            if not row:
                return None

            correction_id = int(
                row["id"]
            )

            cur.execute(
                """
                DELETE FROM corrections
                WHERE id = ?
                """,
                (
                    correction_id,
                ),
            )

            conn.commit()

            return correction_id


    # =====================================================
    # Research Experts
    # =====================================================

    def save_research_expert(
        self,
        name: str,
        research_focus: Optional[str],
        sources: List[str],
        profile: Optional[Dict[str, Any]] = None,
    ) -> int:

        created_at = datetime.utcnow().isoformat()

        sources_json = json.dumps(
            sources or [],
            ensure_ascii=False,
        )

        profile_json = (
            json.dumps(
                profile,
                ensure_ascii=False,
            )
            if profile is not None
            else None
        )

        with self._connect() as conn:

            cur = conn.cursor()

            cur.execute(
                """
                INSERT INTO research_experts (
                    created_at,
                    name,
                    research_focus,
                    sources_json,
                    profile_json
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    created_at,
                    name,
                    research_focus,
                    sources_json,
                    profile_json,
                ),
            )

            conn.commit()

            return int(
                cur.lastrowid
            )


    def list_research_experts(
        self,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:

        with self._connect() as conn:

            cur = conn.cursor()

            cur.execute(
                """
                SELECT
                    id,
                    created_at,
                    name,
                    research_focus,
                    sources_json,
                    profile_json
                FROM research_experts
                ORDER BY id DESC
                LIMIT ?
                """,
                (
                    limit,
                ),
            )

            rows = cur.fetchall()

        out: List[Dict[str, Any]] = []

        for row in rows:

            out.append(
                {
                    "id": row["id"],
                    "created_at": row["created_at"],
                    "name": row["name"],
                    "research_focus": (
                        row["research_focus"]
                    ),
                    "sources": (
                        json.loads(
                            row["sources_json"]
                        )
                        if row["sources_json"]
                        else []
                    ),
                    "profile": (
                        json.loads(
                            row["profile_json"]
                        )
                        if row["profile_json"]
                        else None
                    ),
                }
            )

        return out


    def get_research_expert(
        self,
        expert_id: int,
    ) -> Optional[Dict[str, Any]]:

        with self._connect() as conn:

            cur = conn.cursor()

            cur.execute(
                """
                SELECT
                    id,
                    created_at,
                    name,
                    research_focus,
                    sources_json,
                    profile_json
                FROM research_experts
                WHERE id = ?
                LIMIT 1
                """,
                (
                    expert_id,
                ),
            )

            row = cur.fetchone()

        if not row:
            return None

        return {
            "id": row["id"],
            "created_at": row["created_at"],
            "name": row["name"],
            "research_focus": (
                row["research_focus"]
            ),
            "sources": (
                json.loads(
                    row["sources_json"]
                )
                if row["sources_json"]
                else []
            ),
            "profile": (
                json.loads(
                    row["profile_json"]
                )
                if row["profile_json"]
                else None
            ),
        }


    def delete_research_expert(
        self,
        expert_id: int,
    ) -> int:

        with self._connect() as conn:

            cur = conn.cursor()

            cur.execute(
                """
                DELETE FROM research_experts
                WHERE id = ?
                """,
                (
                    expert_id,
                ),
            )

            conn.commit()

            return int(
                cur.rowcount
            )


    def update_research_expert_profile(
        self,
        expert_id: int,
        profile: Dict[str, Any],
    ) -> int:

        profile_json = json.dumps(
            profile or {},
            ensure_ascii=False,
        )

        with self._connect() as conn:

            cur = conn.cursor()

            cur.execute(
                """
                UPDATE research_experts
                SET profile_json = ?
                WHERE id = ?
                """,
                (
                    profile_json,
                    expert_id,
                ),
            )

            conn.commit()

            return int(
                cur.rowcount
            )


    # =====================================================
    # Research Expert conversation history
    # =====================================================

    def save_expert_message(
        self,
        expert_id: int,
        question: str,
        answer: str,
        citations: List[Dict[str, Any]],
    ) -> int:

        created_at = datetime.utcnow().isoformat()

        citations_json = json.dumps(
            citations or [],
            ensure_ascii=False,
        )

        with self._connect() as conn:

            cur = conn.cursor()

            cur.execute(
                """
                INSERT INTO expert_messages (
                    expert_id,
                    created_at,
                    question,
                    answer,
                    citations_json
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    expert_id,
                    created_at,
                    question,
                    answer,
                    citations_json,
                ),
            )

            conn.commit()

            return int(
                cur.lastrowid
            )


    def list_expert_messages(
        self,
        expert_id: int,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:

        with self._connect() as conn:

            cur = conn.cursor()

            cur.execute(
                """
                SELECT
                    id,
                    expert_id,
                    created_at,
                    question,
                    answer,
                    citations_json
                FROM expert_messages
                WHERE expert_id = ?
                ORDER BY id ASC
                LIMIT ?
                """,
                (
                    expert_id,
                    limit,
                ),
            )

            rows = cur.fetchall()

        out: List[Dict[str, Any]] = []

        for row in rows:

            message_id = int(
                row["id"]
            )

            correction = (
                self.get_latest_correction_for_expert_message(
                    message_id
                )
            )

            out.append(
                {
                    "id": message_id,
                    "expert_id": (
                        row["expert_id"]
                    ),
                    "created_at": (
                        row["created_at"]
                    ),
                    "question": (
                        row["question"]
                    ),

                    # Original Research Expert answer.
                    # We deliberately preserve this.
                    "answer": (
                        row["answer"]
                    ),

                    "citations": (
                        json.loads(
                            row["citations_json"]
                        )
                        if row["citations_json"]
                        else []
                    ),

                    # Human-in-the-loop information
                    "corrected": (
                        correction is not None
                    ),
                    "correction": (
                        correction
                    ),
                }
            )

        return out


    def get_expert_message(
        self,
        expert_message_id: int,
    ) -> Optional[Dict[str, Any]]:
        """
        Retrieve one exact Research Expert conversation message.
        Useful when saving or reverting a human correction.
        """

        with self._connect() as conn:

            cur = conn.cursor()

            cur.execute(
                """
                SELECT
                    id,
                    expert_id,
                    created_at,
                    question,
                    answer,
                    citations_json
                FROM expert_messages
                WHERE id = ?
                LIMIT 1
                """,
                (
                    expert_message_id,
                ),
            )

            row = cur.fetchone()

        if not row:
            return None

        return {
            "id": row["id"],
            "expert_id": (
                row["expert_id"]
            ),
            "created_at": (
                row["created_at"]
            ),
            "question": (
                row["question"]
            ),
            "answer": (
                row["answer"]
            ),
            "citations": (
                json.loads(
                    row["citations_json"]
                )
                if row["citations_json"]
                else []
            ),
        }


    def delete_expert_messages(
        self,
        expert_id: int,
    ) -> int:

        with self._connect() as conn:

            cur = conn.cursor()

            cur.execute(
                """
                DELETE FROM expert_messages
                WHERE expert_id = ?
                """,
                (
                    expert_id,
                ),
            )

            conn.commit()

            return int(
                cur.rowcount
            )
'''

'''
# backend/app/db/sqlite_store.py

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional


def _backend_dir() -> Path:
    # .../backend
    return Path(__file__).resolve().parents[2]


def default_db_path() -> str:
    # backend/app_data/localai.sqlite
    p = _backend_dir() / "app_data" / "localai.sqlite"
    p.parent.mkdir(parents=True, exist_ok=True)
    return str(p)


def normalize_question(q: str) -> str:
    """
    Case-insensitive + whitespace-normalized key.
    - lowercases
    - strips leading/trailing whitespace
    - collapses internal whitespace runs to single spaces
    """
    return " ".join((q or "").strip().lower().split())


class SQLiteStore:
    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or default_db_path()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            cur = conn.cursor()

            # Chat history table
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS chat_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    question TEXT NOT NULL,
                    answer TEXT NOT NULL,
                    citations_json TEXT NOT NULL
                )
                """
            )

            # Corrections table
            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS corrections (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    question TEXT NOT NULL,
                    original_answer TEXT NOT NULL,
                    corrected_answer TEXT NOT NULL,
                    note TEXT
                )
                """
            )

            conn.commit()

            # ---- Simple migration: add question_key if missing ----
            cur.execute("PRAGMA table_info(corrections)")
            cols = [row[1] for row in cur.fetchall()]
            if "question_key" not in cols:
                cur.execute("ALTER TABLE corrections ADD COLUMN question_key TEXT")
                conn.commit()

    # -------------------------
    # Chat history
    # -------------------------
    def save_chat(
        self,
        question: str,
        answer: str,
        citations: List[Dict[str, Any]],
    ) -> int:
        created_at = datetime.utcnow().isoformat()
        citations_json = json.dumps(citations, ensure_ascii=False)

        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO chat_messages (created_at, question, answer, citations_json)
                VALUES (?, ?, ?, ?)
                """,
                (created_at, question, answer, citations_json),
            )
            conn.commit()
            return int(cur.lastrowid)

    def list_chat(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT id, created_at, question, answer, citations_json
                FROM chat_messages
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            )
            rows = cur.fetchall()

        out: List[Dict[str, Any]] = []
        for r in rows:
            out.append(
                {
                    "id": r["id"],
                    "created_at": r["created_at"],
                    "question": r["question"],
                    "answer": r["answer"],
                    "citations": json.loads(r["citations_json"]) if r["citations_json"] else [],
                }
            )
        return out

    # -------------------------
    # Corrections
    # -------------------------
    def save_correction(
        self,
        question: str,
        original_answer: str,
        corrected_answer: str,
        note: Optional[str] = None,
    ) -> int:
        created_at = datetime.utcnow().isoformat()
        qkey = normalize_question(question)

        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                INSERT INTO corrections (created_at, question, question_key, original_answer, corrected_answer, note)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (created_at, question, qkey, original_answer, corrected_answer, note),
            )
            conn.commit()
            return int(cur.lastrowid)

    def list_corrections(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT id, created_at, question, original_answer, corrected_answer, note
                FROM corrections
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            )
            rows = cur.fetchall()

        out: List[Dict[str, Any]] = []
        for r in rows:
            out.append(
                {
                    "id": r["id"],
                    "created_at": r["created_at"],
                    "question": r["question"],
                    "original_answer": r["original_answer"],
                    "corrected_answer": r["corrected_answer"],
                    "note": r["note"],
                }
            )
        return out

    def get_latest_correction(self, question: str) -> Optional[Dict[str, Any]]:
        qkey = normalize_question(question)

        with self._connect() as conn:
            cur = conn.cursor()
            cur.execute(
                """
                SELECT id, created_at, question, original_answer, corrected_answer, note
                FROM corrections
                WHERE question_key = ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (qkey,),
            )
            row = cur.fetchone()

        if not row:
            return None

        return {
            "id": row["id"],
            "created_at": row["created_at"],
            "question": row["question"],
            "original_answer": row["original_answer"],
            "corrected_answer": row["corrected_answer"],
            "note": row["note"],
        }
'''


# backend/app/db/sqlite_store.py

import json
import re
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional


# =========================================================
# Database path helpers
# =========================================================

def _backend_dir() -> Path:
    # .../backend
    return Path(__file__).resolve().parents[2]


def default_db_path() -> str:
    # backend/app_data/localai.sqlite
    p = _backend_dir() / "app_data" / "localai.sqlite"
    p.parent.mkdir(parents=True, exist_ok=True)
    return str(p)


def normalize_question(q: str) -> str:
    """
    Case-insensitive + whitespace-normalized question key.

    - lowercases
    - strips leading/trailing whitespace
    - collapses internal whitespace runs to single spaces
    """
    return " ".join((q or "").strip().lower().split())


# =========================================================
# SQLite Store
# =========================================================

class SQLiteStore:

    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or default_db_path()
        self._init_db()


    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn


    # =====================================================
    # Database initialization + migrations
    # =====================================================

    def _init_db(self) -> None:

        with self._connect() as conn:

            cur = conn.cursor()

            # -------------------------------------------------
            # General chat history
            # -------------------------------------------------

            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS chat_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    question TEXT NOT NULL,
                    answer TEXT NOT NULL,
                    citations_json TEXT NOT NULL
                )
                """
            )

            # -------------------------------------------------
            # Human corrections
            # -------------------------------------------------

            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS corrections (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    question TEXT NOT NULL,
                    original_answer TEXT NOT NULL,
                    corrected_answer TEXT NOT NULL,
                    note TEXT
                )
                """
            )

            # -------------------------------------------------
            # Persistent Research Experts
            # -------------------------------------------------

            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS research_experts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    name TEXT NOT NULL,
                    research_focus TEXT,
                    sources_json TEXT NOT NULL,
                    profile_json TEXT
                )
                """
            )

            # -------------------------------------------------
            # Research Expert conversation history
            # -------------------------------------------------

            cur.execute(
                """
                CREATE TABLE IF NOT EXISTS expert_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    expert_id INTEGER NOT NULL,
                    created_at TEXT NOT NULL,
                    question TEXT NOT NULL,
                    answer TEXT NOT NULL,
                    citations_json TEXT NOT NULL
                )
                """
            )

            conn.commit()

            # =================================================
            # Corrections migrations
            # =================================================

            cur.execute(
                "PRAGMA table_info(corrections)"
            )

            correction_cols = [
                row[1]
                for row in cur.fetchall()
            ]

            # Question normalization key
            if "question_key" not in correction_cols:
                cur.execute(
                    """
                    ALTER TABLE corrections
                    ADD COLUMN question_key TEXT
                    """
                )
                conn.commit()

            # Trust layer
            if "is_supported" not in correction_cols:
                cur.execute(
                    """
                    ALTER TABLE corrections
                    ADD COLUMN is_supported INTEGER DEFAULT 1
                    """
                )
                conn.commit()

            if "support_note" not in correction_cols:
                cur.execute(
                    """
                    ALTER TABLE corrections
                    ADD COLUMN support_note TEXT
                    """
                )
                conn.commit()

            # Numeric support score for programmatic use
            if "support_score" not in correction_cols:
                cur.execute(
                    """
                    ALTER TABLE corrections
                    ADD COLUMN support_score REAL DEFAULT 1.0
                    """
                )
                conn.commit()

            # Link a correction to an exact Research Expert
            # conversation message.
            if "expert_message_id" not in correction_cols:
                cur.execute(
                    """
                    ALTER TABLE corrections
                    ADD COLUMN expert_message_id INTEGER
                    """
                )
                conn.commit()

            # -------------------------------------------------
            # Repair legacy support scores so score + badge agree
            # -------------------------------------------------
            cur.execute(
                """
                SELECT id, is_supported, support_note, support_score
                FROM corrections
                """
            )
            legacy_rows = cur.fetchall()

            score_re = re.compile(r"support score\s+([0-9]*\.?[0-9]+)", re.I)

            for row in legacy_rows:
                note = row["support_note"] or ""
                match = score_re.search(note)

                if match:
                    score = float(match.group(1))
                elif row["support_score"] is None:
                    score = 1.0 if bool(row["is_supported"]) else 0.0
                elif float(row["support_score"]) == 1.0 and not bool(row["is_supported"]):
                    # Old rows received the migration default 1.0 even when unsupported.
                    score = 0.0
                else:
                    score = float(row["support_score"])

                supported = 1 if score >= 0.40 else 0

                cur.execute(
                    """
                    UPDATE corrections
                    SET support_score = ?, is_supported = ?
                    WHERE id = ?
                    """,
                    (score, supported, row["id"]),
                )

            conn.commit()


    # =====================================================
    # General chat history
    # =====================================================

    def save_chat(
        self,
        question: str,
        answer: str,
        citations: List[Dict[str, Any]],
    ) -> int:

        created_at = datetime.utcnow().isoformat()

        citations_json = json.dumps(
            citations or [],
            ensure_ascii=False,
        )

        with self._connect() as conn:

            cur = conn.cursor()

            cur.execute(
                """
                INSERT INTO chat_messages (
                    created_at,
                    question,
                    answer,
                    citations_json
                )
                VALUES (?, ?, ?, ?)
                """,
                (
                    created_at,
                    question,
                    answer,
                    citations_json,
                ),
            )

            conn.commit()

            return int(
                cur.lastrowid
            )


    def list_chat(
        self,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:

        with self._connect() as conn:

            cur = conn.cursor()

            cur.execute(
                """
                SELECT
                    id,
                    created_at,
                    question,
                    answer,
                    citations_json
                FROM chat_messages
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            )

            rows = cur.fetchall()

        out: List[Dict[str, Any]] = []

        for row in rows:

            out.append(
                {
                    "id": row["id"],
                    "created_at": row["created_at"],
                    "question": row["question"],
                    "answer": row["answer"],
                    "citations": (
                        json.loads(
                            row["citations_json"]
                        )
                        if row["citations_json"]
                        else []
                    ),
                }
            )

        return out


    # =====================================================
    # Corrections
    # =====================================================

    def save_correction(
        self,
        question: str,
        original_answer: str,
        corrected_answer: str,
        note: Optional[str] = None,
        is_supported: int = 1,
        support_note: Optional[str] = None,
        support_score: float = 1.0,
        expert_message_id: Optional[int] = None,
    ) -> int:

        created_at = datetime.utcnow().isoformat()

        qkey = normalize_question(
            question
        )

        with self._connect() as conn:

            cur = conn.cursor()

            cur.execute(
                """
                INSERT INTO corrections (
                    created_at,
                    question,
                    question_key,
                    original_answer,
                    corrected_answer,
                    note,
                    is_supported,
                    support_note,
                    support_score,
                    expert_message_id
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    created_at,
                    question,
                    qkey,
                    original_answer,
                    corrected_answer,
                    note,
                    int(is_supported),
                    support_note,
                    float(support_score),
                    expert_message_id,
                ),
            )

            conn.commit()

            return int(
                cur.lastrowid
            )


    def list_corrections(
        self,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:

        with self._connect() as conn:

            cur = conn.cursor()

            cur.execute(
                """
                SELECT
                    id,
                    created_at,
                    question,
                    original_answer,
                    corrected_answer,
                    note,
                    is_supported,
                    support_note,
                    support_score,
                    expert_message_id
                FROM corrections
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            )

            rows = cur.fetchall()

        out: List[Dict[str, Any]] = []

        for row in rows:

            out.append(
                {
                    "id": row["id"],
                    "created_at": row["created_at"],
                    "question": row["question"],
                    "original_answer": row["original_answer"],
                    "corrected_answer": row["corrected_answer"],
                    "note": row["note"],
                    "is_supported": (
                        bool(
                            row["is_supported"]
                        )
                        if row["is_supported"] is not None
                        else True
                    ),
                    "support_note": (
                        row["support_note"]
                    ),
                "support_score": (
                    float(row["support_score"]) if row["support_score"] is not None else 1.0
                    ),
                "expert_message_id": (
                    row["expert_message_id"]
                ),
            }
        )

        return out


    def get_latest_correction(
        self,
        question: str,
    ) -> Optional[Dict[str, Any]]:
        """
        Return the latest NORMAL ASSISTANT correction only.

        Research Expert corrections are deliberately excluded.
        """

        qkey = normalize_question(
            question
        )

        with self._connect() as conn:

            cur = conn.cursor()

            cur.execute(
                """
                SELECT
                    id,
                    created_at,
                    question,
                    original_answer,
                    corrected_answer,
                    note,
                    is_supported,
                    support_note,
                    support_score,
                    expert_message_id
                FROM corrections
                WHERE question_key = ?
                AND expert_message_id IS NULL
                ORDER BY id DESC
                LIMIT 1
                """,
                (
                    qkey,
                ),
            )

            row = cur.fetchone()

        if not row:
            return None

        return {
            "id": row["id"],
            "created_at": row["created_at"],
            "question": row["question"],
            "original_answer": row["original_answer"],
            "corrected_answer": row["corrected_answer"],
            "note": row["note"],
            "is_supported": (
                bool(row["is_supported"])
                if row["is_supported"] is not None
                else True
            ),
            "support_note": row["support_note"],
            "support_score": (
                float(row["support_score"]) if row["support_score"] is not None else None
            ),
            "expert_message_id": row["expert_message_id"],
        }
        
    def get_latest_correction_for_expert(
        self,
        expert_id: int,
        question: str,
    ) -> Optional[Dict[str, Any]]:
        """
        Find the latest correction for this question
        specifically inside one Research Expert.

        This allows a corrected answer to be reused when the
        same question is asked again inside the SAME Expert,
        without leaking into other Experts or normal Assistant.
        """

        qkey = normalize_question(
            question
        )

        with self._connect() as conn:

            cur = conn.cursor()

            cur.execute(
                """
                SELECT
                    c.id,
                    c.created_at,
                    c.question,
                    c.original_answer,
                    c.corrected_answer,
                    c.note,
                    c.is_supported,
                    c.support_note,
                    c.expert_message_id
                FROM corrections AS c
                INNER JOIN expert_messages AS em
                    ON em.id = c.expert_message_id
                WHERE em.expert_id = ?
                AND c.question_key = ?
                AND c.expert_message_id IS NOT NULL
                ORDER BY c.id DESC
                LIMIT 1
                """,
                (
                    expert_id,
                    qkey,
                ),
            )

            row = cur.fetchone()

        if not row:
            return None

        return {
            "id": row["id"],
            "created_at": row["created_at"],
            "question": row["question"],
            "original_answer": row["original_answer"],
            "corrected_answer": row["corrected_answer"],
            "note": row["note"],
            "is_supported": (
                bool(row["is_supported"])
                if row["is_supported"] is not None
                else True
            ),
            "support_note": row["support_note"],
            "support_score": (
                float(row["support_score"]) if row["support_score"] is not None else None
            ),
            "expert_message_id": row["expert_message_id"],
        }


    def get_latest_correction_for_expert_message(
        self,
        expert_message_id: int,
    ) -> Optional[Dict[str, Any]]:

        with self._connect() as conn:

            cur = conn.cursor()

            cur.execute(
                """
                SELECT
                    id,
                    created_at,
                    question,
                    original_answer,
                    corrected_answer,
                    note,
                    is_supported,
                    support_note,
                    support_score,
                    expert_message_id
                FROM corrections
                WHERE expert_message_id = ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (
                    expert_message_id,
                ),
            )

            row = cur.fetchone()

        if not row:
            return None

        return {
            "id": row["id"],
            "created_at": row["created_at"],
            "question": row["question"],
            "original_answer": row["original_answer"],
            "corrected_answer": row["corrected_answer"],
            "note": row["note"],
            "is_supported": (
                bool(
                    row["is_supported"]
                )
                if row["is_supported"] is not None
                else True
            ),
            "support_note": (
                row["support_note"]
            ),
            "support_score": (
                float(row["support_score"]) if row["support_score"] is not None else None
            ),
            "expert_message_id": (
                row["expert_message_id"]
            ),
        }


    def delete_correction_by_id(
        self,
        correction_id: int,
    ) -> int:

        with self._connect() as conn:

            cur = conn.cursor()

            cur.execute(
                """
                DELETE FROM corrections
                WHERE id = ?
                """,
                (
                    correction_id,
                ),
            )

            conn.commit()

            return int(
                cur.rowcount
            )


    def revert_latest_correction(
        self,
        question: str,
    ) -> Optional[int]:
        """
        Revert the latest NORMAL ASSISTANT correction only.
        """

        qkey = normalize_question(
            question
        )

        with self._connect() as conn:

            cur = conn.cursor()

            cur.execute(
                """
                SELECT id
                FROM corrections
                WHERE question_key = ?
                AND expert_message_id IS NULL
                ORDER BY id DESC
                LIMIT 1
                """,
                (
                    qkey,
                ),
            )

            row = cur.fetchone()

            if not row:
                return None

            correction_id = int(
                row["id"]
            )

            cur.execute(
                """
                DELETE FROM corrections
                WHERE id = ?
                """,
                (
                    correction_id,
                ),
            )

            conn.commit()

            return correction_id


    def revert_latest_expert_correction(
        self,
        expert_message_id: int,
    ) -> Optional[int]:

        with self._connect() as conn:

            cur = conn.cursor()

            cur.execute(
                """
                SELECT id
                FROM corrections
                WHERE expert_message_id = ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (
                    expert_message_id,
                ),
            )

            row = cur.fetchone()

            if not row:
                return None

            correction_id = int(
                row["id"]
            )

            cur.execute(
                """
                DELETE FROM corrections
                WHERE id = ?
                """,
                (
                    correction_id,
                ),
            )

            conn.commit()

            return correction_id


    # =====================================================
    # Research Experts
    # =====================================================

    def save_research_expert(
        self,
        name: str,
        research_focus: Optional[str],
        sources: List[str],
        profile: Optional[Dict[str, Any]] = None,
    ) -> int:

        created_at = datetime.utcnow().isoformat()

        sources_json = json.dumps(
            sources or [],
            ensure_ascii=False,
        )

        profile_json = (
            json.dumps(
                profile,
                ensure_ascii=False,
            )
            if profile is not None
            else None
        )

        with self._connect() as conn:

            cur = conn.cursor()

            cur.execute(
                """
                INSERT INTO research_experts (
                    created_at,
                    name,
                    research_focus,
                    sources_json,
                    profile_json
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    created_at,
                    name,
                    research_focus,
                    sources_json,
                    profile_json,
                ),
            )

            conn.commit()

            return int(
                cur.lastrowid
            )


    def list_research_experts(
        self,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:

        with self._connect() as conn:

            cur = conn.cursor()

            cur.execute(
                """
                SELECT
                    id,
                    created_at,
                    name,
                    research_focus,
                    sources_json,
                    profile_json
                FROM research_experts
                ORDER BY id DESC
                LIMIT ?
                """,
                (
                    limit,
                ),
            )

            rows = cur.fetchall()

        out: List[Dict[str, Any]] = []

        for row in rows:

            out.append(
                {
                    "id": row["id"],
                    "created_at": row["created_at"],
                    "name": row["name"],
                    "research_focus": (
                        row["research_focus"]
                    ),
                    "sources": (
                        json.loads(
                            row["sources_json"]
                        )
                        if row["sources_json"]
                        else []
                    ),
                    "profile": (
                        json.loads(
                            row["profile_json"]
                        )
                        if row["profile_json"]
                        else None
                    ),
                }
            )

        return out


    def get_research_expert(
        self,
        expert_id: int,
    ) -> Optional[Dict[str, Any]]:

        with self._connect() as conn:

            cur = conn.cursor()

            cur.execute(
                """
                SELECT
                    id,
                    created_at,
                    name,
                    research_focus,
                    sources_json,
                    profile_json
                FROM research_experts
                WHERE id = ?
                LIMIT 1
                """,
                (
                    expert_id,
                ),
            )

            row = cur.fetchone()

        if not row:
            return None

        return {
            "id": row["id"],
            "created_at": row["created_at"],
            "name": row["name"],
            "research_focus": (
                row["research_focus"]
            ),
            "sources": (
                json.loads(
                    row["sources_json"]
                )
                if row["sources_json"]
                else []
            ),
            "profile": (
                json.loads(
                    row["profile_json"]
                )
                if row["profile_json"]
                else None
            ),
        }


    def delete_research_expert(
        self,
        expert_id: int,
    ) -> int:

        with self._connect() as conn:

            cur = conn.cursor()

            cur.execute(
                """
                DELETE FROM research_experts
                WHERE id = ?
                """,
                (
                    expert_id,
                ),
            )

            conn.commit()

            return int(
                cur.rowcount
            )


    def update_research_expert_profile(
        self,
        expert_id: int,
        profile: Dict[str, Any],
    ) -> int:

        profile_json = json.dumps(
            profile or {},
            ensure_ascii=False,
        )

        with self._connect() as conn:

            cur = conn.cursor()

            cur.execute(
                """
                UPDATE research_experts
                SET profile_json = ?
                WHERE id = ?
                """,
                (
                    profile_json,
                    expert_id,
                ),
            )

            conn.commit()

            return int(
                cur.rowcount
            )


    # =====================================================
    # Research Expert conversation history
    # =====================================================

    def save_expert_message(
        self,
        expert_id: int,
        question: str,
        answer: str,
        citations: List[Dict[str, Any]],
    ) -> int:

        created_at = datetime.utcnow().isoformat()

        citations_json = json.dumps(
            citations or [],
            ensure_ascii=False,
        )

        with self._connect() as conn:

            cur = conn.cursor()

            cur.execute(
                """
                INSERT INTO expert_messages (
                    expert_id,
                    created_at,
                    question,
                    answer,
                    citations_json
                )
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    expert_id,
                    created_at,
                    question,
                    answer,
                    citations_json,
                ),
            )

            conn.commit()

            return int(
                cur.lastrowid
            )


    def list_expert_messages(
        self,
        expert_id: int,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:

        with self._connect() as conn:

            cur = conn.cursor()

            cur.execute(
                """
                SELECT
                    id,
                    expert_id,
                    created_at,
                    question,
                    answer,
                    citations_json
                FROM expert_messages
                WHERE expert_id = ?
                ORDER BY id ASC
                LIMIT ?
                """,
                (
                    expert_id,
                    limit,
                ),
            )

            rows = cur.fetchall()

        out: List[Dict[str, Any]] = []

        for row in rows:

            message_id = int(
                row["id"]
            )

            correction = (
                self.get_latest_correction_for_expert_message(
                    message_id
                )
            )

            out.append(
                {
                    "id": message_id,
                    "expert_id": (
                        row["expert_id"]
                    ),
                    "created_at": (
                        row["created_at"]
                    ),
                    "question": (
                        row["question"]
                    ),

                    # Original Research Expert answer.
                    # We deliberately preserve this.
                    "answer": (
                        row["answer"]
                    ),

                    "citations": (
                        json.loads(
                            row["citations_json"]
                        )
                        if row["citations_json"]
                        else []
                    ),

                    # Human-in-the-loop information
                    "corrected": (
                        correction is not None
                    ),
                    "correction": (
                        correction
                    ),
                }
            )

        return out


    def get_expert_message(
        self,
        expert_message_id: int,
    ) -> Optional[Dict[str, Any]]:
        """
        Retrieve one exact Research Expert conversation message.
        Useful when saving or reverting a human correction.
        """

        with self._connect() as conn:

            cur = conn.cursor()

            cur.execute(
                """
                SELECT
                    id,
                    expert_id,
                    created_at,
                    question,
                    answer,
                    citations_json
                FROM expert_messages
                WHERE id = ?
                LIMIT 1
                """,
                (
                    expert_message_id,
                ),
            )

            row = cur.fetchone()

        if not row:
            return None

        return {
            "id": row["id"],
            "expert_id": (
                row["expert_id"]
            ),
            "created_at": (
                row["created_at"]
            ),
            "question": (
                row["question"]
            ),
            "answer": (
                row["answer"]
            ),
            "citations": (
                json.loads(
                    row["citations_json"]
                )
                if row["citations_json"]
                else []
            ),
        }


    def delete_expert_messages(
        self,
        expert_id: int,
    ) -> int:

        with self._connect() as conn:

            cur = conn.cursor()

            cur.execute(
                """
                DELETE FROM expert_messages
                WHERE expert_id = ?
                """,
                (
                    expert_id,
                ),
            )

            conn.commit()

            return int(
                cur.rowcount
            )