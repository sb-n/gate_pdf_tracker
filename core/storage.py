"""
Local persistence layer.

The original SRS uses IndexedDB (2.1, 2.4) to store PDF blobs and tracking
state inside the browser. In this desktop port the PDF stays on disk (no
need to duplicate the binary) and SQLite plays the role of IndexedDB for
question metadata + tracking state. The db lives at ~/.gate_pdf_tracker/.
"""

import datetime
import json
import sqlite3
from pathlib import Path
from typing import List, Optional

from .models import Question, QuestionState, Status

DB_DIR = Path.home() / ".gate_pdf_tracker"
DB_PATH = DB_DIR / "tracker.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    filename TEXT,
    filepath TEXT,
    total_pages INTEGER,
    precalculated INTEGER DEFAULT 0,
    last_opened_at TEXT
);

CREATE TABLE IF NOT EXISTS questions (
    id TEXT PRIMARY KEY,
    doc_id TEXT,
    subject TEXT,
    topic TEXT,
    qnum TEXT,
    index_label TEXT,
    page INTEGER,
    x REAL,
    y REAL,
    answer TEXT,
    subject_index INTEGER DEFAULT 0,
    source TEXT,
    url TEXT,
    FOREIGN KEY(doc_id) REFERENCES documents(id)
);

CREATE TABLE IF NOT EXISTS states (
    question_id TEXT PRIMARY KEY,
    status TEXT DEFAULT 'none',
    mistake_categories TEXT DEFAULT '[]',
    attempts INTEGER DEFAULT 0,
    notes TEXT DEFAULT '',
    bookmarked INTEGER DEFAULT 0,
    updated_at TEXT,
    priority_level INTEGER,
    FOREIGN KEY(question_id) REFERENCES questions(id)
);

CREATE INDEX IF NOT EXISTS idx_questions_doc ON questions(doc_id);
"""


class Storage:
    def __init__(self, db_path: Optional[Path] = None):
        self.path = db_path or DB_PATH
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.path))
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)
        self.conn.commit()
        self._migrate()

    # Bump this and add a new `if version < N:` block in _migrate() when
    # the schema changes -- don't edit the CREATE TABLE statements above
    # for existing columns, since that only affects brand-new databases.
    # _add_column_if_missing() makes each step idempotent, so it's always
    # safe to run the full migration chain on a fresh DB too.
    CURRENT_SCHEMA_VERSION = 2

    def _migrate(self):
        version = self.conn.execute("PRAGMA user_version").fetchone()[0]

        if version < 1:
            self._add_column_if_missing("questions", "subject_index", "INTEGER DEFAULT 0")
            self._add_column_if_missing("questions", "source", "TEXT")
            self._add_column_if_missing("questions", "url", "TEXT")
            self._add_column_if_missing("documents", "last_opened_at", "TEXT")
            version = 1

        if version < 2:
            self._add_column_if_missing("states", "priority_level", "INTEGER")
            version = 2

        self.conn.execute(f"PRAGMA user_version = {version}")
        self.conn.commit()

    def _add_column_if_missing(self, table: str, column: str, coltype: str):
        cols = {row["name"] for row in self.conn.execute(f"PRAGMA table_info({table})")}
        if column not in cols:
            self.conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {coltype}")

    # -- documents ---------------------------------------------------
    def upsert_document(self, doc_id, filename, filepath, total_pages, precalculated=False):
        self.conn.execute(
            "INSERT INTO documents (id, filename, filepath, total_pages, precalculated, last_opened_at) "
            "VALUES (?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(id) DO UPDATE SET filename=excluded.filename, "
            "filepath=excluded.filepath, total_pages=excluded.total_pages, "
            "precalculated=excluded.precalculated, last_opened_at=excluded.last_opened_at",
            (doc_id, filename, filepath, total_pages, int(precalculated),
             datetime.datetime.now(datetime.timezone.utc).isoformat()),
        )
        self.conn.commit()

    def touch_document(self, doc_id):
        """Update last_opened_at without touching anything else (cached reopen)."""
        self.conn.execute(
            "UPDATE documents SET last_opened_at=? WHERE id=?",
            (datetime.datetime.now(datetime.timezone.utc).isoformat(), doc_id),
        )
        self.conn.commit()

    def get_document(self, doc_id):
        cur = self.conn.execute("SELECT * FROM documents WHERE id=?", (doc_id,))
        return cur.fetchone()

    def list_documents(self):
        cur = self.conn.execute("SELECT * FROM documents ORDER BY filename")
        return cur.fetchall()

    def list_documents_with_progress(self):
        """Recent-files / library view: one row per document with question
        count and how many have been attempted, sorted most-recent-first."""
        query = """
            SELECT d.id, d.filename, d.filepath, d.total_pages, d.last_opened_at,
                   COUNT(q.id) AS question_count,
                   SUM(CASE WHEN s.status IS NOT NULL AND s.status != 'none' THEN 1 ELSE 0 END) AS attempted_count,
                   SUM(CASE WHEN s.status = 'done' THEN 1 ELSE 0 END) AS done_count
            FROM documents d
            LEFT JOIN questions q ON q.doc_id = d.id
            LEFT JOIN states s ON s.question_id = q.id
            GROUP BY d.id
            ORDER BY d.last_opened_at DESC
        """
        return self.conn.execute(query).fetchall()

    def remove_document(self, doc_id):
        """Forget a document (e.g. its file no longer exists) and all its data."""
        self.conn.execute(
            "DELETE FROM states WHERE question_id IN (SELECT id FROM questions WHERE doc_id=?)",
            (doc_id,),
        )
        self.conn.execute("DELETE FROM questions WHERE doc_id=?", (doc_id,))
        self.conn.execute("DELETE FROM documents WHERE id=?", (doc_id,))
        self.conn.commit()

    # -- questions -----------------------------------------------------
    def bulk_insert_questions(self, questions: List[Question]):
        self.conn.executemany(
            "INSERT OR REPLACE INTO questions "
            "(id, doc_id, subject, topic, qnum, index_label, page, x, y, answer, "
            "subject_index, source, url) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (q.id, q.doc_id, q.subject, q.topic, q.qnum, q.index_label,
                 q.page, q.x, q.y, q.answer, q.subject_index, q.source, q.url)
                for q in questions
            ],
        )
        self.conn.commit()

    @staticmethod
    def _row_to_question(r) -> Question:
        keys = r.keys()
        return Question(
            id=r["id"], doc_id=r["doc_id"], subject=r["subject"],
            topic=r["topic"], qnum=r["qnum"], index_label=r["index_label"],
            page=r["page"], x=r["x"], y=r["y"], answer=r["answer"],
            subject_index=r["subject_index"] if "subject_index" in keys else 0,
            source=r["source"] if "source" in keys else None,
            url=r["url"] if "url" in keys else None,
        )

    def get_questions_for_doc(self, doc_id) -> List[Question]:
        cur = self.conn.execute("SELECT * FROM questions WHERE doc_id=?", (doc_id,))
        return [self._row_to_question(r) for r in cur.fetchall()]

    def questions_on_page(self, doc_id, page) -> List[Question]:
        cur = self.conn.execute(
            "SELECT * FROM questions WHERE doc_id=? AND page=?", (doc_id, page)
        )
        return [self._row_to_question(r) for r in cur.fetchall()]

    # -- states ----------------------------------------------------------
    def get_state(self, question_id) -> QuestionState:
        cur = self.conn.execute("SELECT * FROM states WHERE question_id=?", (question_id,))
        r = cur.fetchone()
        if not r:
            return QuestionState(question_id=question_id)
        return QuestionState(
            question_id=question_id,
            status=Status(r["status"]),
            mistake_categories=json.loads(r["mistake_categories"]),
            attempts=r["attempts"],
            notes=r["notes"],
            bookmarked=bool(r["bookmarked"]),
            priority_level=r["priority_level"] if "priority_level" in r.keys() else None,
        )

    def save_state(self, state: QuestionState):
        self.conn.execute(
            "INSERT INTO states (question_id, status, mistake_categories, attempts, "
            "notes, bookmarked, updated_at, priority_level) VALUES (?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(question_id) DO UPDATE SET status=excluded.status, "
            "mistake_categories=excluded.mistake_categories, attempts=excluded.attempts, "
            "notes=excluded.notes, bookmarked=excluded.bookmarked, updated_at=excluded.updated_at, "
            "priority_level=excluded.priority_level",
            (
                state.question_id, state.status.value,
                json.dumps(state.mistake_categories), state.attempts,
                state.notes, int(state.bookmarked),
                datetime.datetime.now(datetime.timezone.utc).isoformat(),
                state.priority_level,
            ),
        )
        self.conn.commit()

    def close(self):
        self.conn.close()

    # -- review queue ----------------------------------------------------
    def get_flagged_questions(self, statuses: List[str], doc_id: Optional[str] = None):
        """Questions currently in one of `statuses` (e.g. wrong/stuck/revise/
        hard), joined with their owning document's filename/filepath so the
        review queue can jump across volumes. Most-recently-flagged first."""
        placeholders = ",".join("?" for _ in statuses)
        query = f"""
            SELECT q.*, s.status AS state_status, s.attempts, s.notes,
                   s.bookmarked, s.updated_at,
                   d.filename AS doc_filename, d.filepath AS doc_filepath
            FROM questions q
            JOIN states s ON s.question_id = q.id
            JOIN documents d ON d.id = q.doc_id
            WHERE s.status IN ({placeholders})
        """
        params: list = list(statuses)
        if doc_id is not None:
            query += " AND q.doc_id = ?"
            params.append(doc_id)
        query += " ORDER BY s.updated_at DESC"
        return self.conn.execute(query, params).fetchall()

    def get_topic_stats(self, doc_id: Optional[str] = None):
        """Per-topic breakdown of question status counts, for a 'weakest
        topics' summary. Ranked by the caller using wrong+stuck+revise+hard."""
        query = """
            SELECT q.doc_id, d.filename AS doc_filename, q.subject, q.topic,
                   COUNT(*) AS total,
                   SUM(CASE WHEN s.status = 'wrong' THEN 1 ELSE 0 END) AS wrong,
                   SUM(CASE WHEN s.status = 'stuck' THEN 1 ELSE 0 END) AS stuck,
                   SUM(CASE WHEN s.status = 'revise' THEN 1 ELSE 0 END) AS revise,
                   SUM(CASE WHEN s.status = 'hard' THEN 1 ELSE 0 END) AS hard,
                   SUM(CASE WHEN s.status = 'done' THEN 1 ELSE 0 END) AS done,
                   SUM(CASE WHEN s.status IS NOT NULL AND s.status != 'none' THEN 1 ELSE 0 END) AS attempted
            FROM questions q
            JOIN documents d ON d.id = q.doc_id
            LEFT JOIN states s ON s.question_id = q.id
        """
        params: list = []
        if doc_id is not None:
            query += " WHERE q.doc_id = ?"
            params.append(doc_id)
        query += " GROUP BY q.doc_id, q.subject, q.topic"
        return self.conn.execute(query, params).fetchall()

    # -- dashboard: filter by subject / topic / level / status --------------
    def list_subjects(self, doc_id: Optional[str] = None):
        """Distinct (subject, subject_index) pairs, in original volume order."""
        query = "SELECT DISTINCT subject, subject_index FROM questions"
        params: list = []
        if doc_id is not None:
            query += " WHERE doc_id = ?"
            params.append(doc_id)
        query += " ORDER BY subject_index, subject"
        return self.conn.execute(query, params).fetchall()

    def list_topics(self, doc_id: Optional[str] = None, subject: Optional[str] = None):
        """Distinct topic strings, optionally narrowed to one subject."""
        query = "SELECT DISTINCT topic FROM questions WHERE 1=1"
        params: list = []
        if doc_id is not None:
            query += " AND doc_id = ?"
            params.append(doc_id)
        if subject is not None:
            query += " AND subject = ?"
            params.append(subject)
        rows = self.conn.execute(query, params).fetchall()
        from .sorting import topic_sort_key
        return sorted((r["topic"] for r in rows), key=topic_sort_key)

    def get_questions_filtered(self, doc_id: Optional[str] = None, subject: Optional[str] = None,
                                topic: Optional[str] = None, levels: Optional[list] = None,
                                statuses: Optional[list] = None):
        """
        Flexible filter used by the Dashboard: any combination of subject,
        topic, priority level (list of 1/2/3/None), and status. Unlike
        get_flagged_questions, this includes never-attempted questions too
        (a question can be "Level 3" with no status at all), so it's a
        LEFT JOIN against states rather than an inner join.
        """
        query = """
            SELECT q.*, s.status AS state_status, s.attempts, s.notes,
                   s.bookmarked, s.updated_at, s.priority_level,
                   d.filename AS doc_filename, d.filepath AS doc_filepath
            FROM questions q
            LEFT JOIN states s ON s.question_id = q.id
            JOIN documents d ON d.id = q.doc_id
            WHERE 1=1
        """
        params: list = []
        if doc_id is not None:
            query += " AND q.doc_id = ?"
            params.append(doc_id)
        if subject:
            query += " AND q.subject = ?"
            params.append(subject)
        if topic:
            query += " AND q.topic = ?"
            params.append(topic)
        if levels:
            clauses = []
            for lvl in levels:
                if lvl is None:
                    clauses.append("s.priority_level IS NULL")
                else:
                    clauses.append("s.priority_level = ?")
                    params.append(lvl)
            query += " AND (" + " OR ".join(clauses) + ")"
        if statuses:
            status_ph = ",".join("?" for _ in statuses)
            query += f" AND COALESCE(s.status, 'none') IN ({status_ph})"
            params.extend(statuses)

        rows = self.conn.execute(query, params).fetchall()
        from .sorting import question_sort_key, topic_sort_key
        return sorted(rows, key=lambda r: (r["subject_index"], topic_sort_key(r["topic"]), question_sort_key(r["qnum"])))
