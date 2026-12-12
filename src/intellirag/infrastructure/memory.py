"""Persistent memory, fact extraction, and entity resolution for chat sessions."""

import os
import re
import sqlite3
from pathlib import Path

class EntityResolver:
    """Resolves spelling and alias variations to stable canonical entity names."""

    def canonical(self, value: str) -> str:
        """Normalize an entity while preserving readable capitalization."""
        value = re.sub(r"\s+", " ", value.strip(" .,!?:;\"'"))
        return value.lower().title()

class MemoryStore:
    """SQLite-backed conversation memory and durable fact store."""

    def __init__(self, path: str | None = None):
        database = path or os.getenv("INTELLI_RAG_DATABASE_PATH", "data/intellirag.db")
        self.path = Path(database)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.resolver = EntityResolver()
        self._initialize()

    def _connect(self):
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self):
        """Create independent tables so memory can evolve without touching chunks."""
        with self._connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS memory_turns(
                    id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL,
                    role TEXT NOT NULL, content TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS entities(
                    id INTEGER PRIMARY KEY AUTOINCREMENT, canonical TEXT UNIQUE NOT NULL
                );
                CREATE TABLE IF NOT EXISTS entity_aliases(
                    alias TEXT PRIMARY KEY, entity_id INTEGER NOT NULL REFERENCES entities(id)
                );
                CREATE TABLE IF NOT EXISTS facts(
                    id INTEGER PRIMARY KEY AUTOINCREMENT, session_id TEXT NOT NULL, subject_id INTEGER,
                    predicate TEXT NOT NULL, object TEXT NOT NULL, source TEXT NOT NULL,
                    confidence REAL NOT NULL DEFAULT 0.5, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(session_id, subject_id, predicate, object)
                );
            """)

    def _entity_id(self, value: str) -> int:
        """Get or create a canonical entity and remember its normalized alias."""
        canonical = self.resolver.canonical(value)
        with self._connect() as db:
            row = db.execute("SELECT entity_id FROM entity_aliases WHERE alias=?", (canonical.lower(),)).fetchone()
            if row: return row["entity_id"]
            db.execute("INSERT OR IGNORE INTO entities(canonical) VALUES(?)", (canonical,))
            entity_id = db.execute("SELECT id FROM entities WHERE canonical=?", (canonical,)).fetchone()["id"]
            db.execute("INSERT OR IGNORE INTO entity_aliases(alias,entity_id) VALUES(?,?)", (canonical.lower(), entity_id))
            return entity_id

    def extract_facts(self, text: str) -> list[tuple[str, str, str, float]]:
        """Extract high-precision subject-predicate-object facts from simple statements."""
        facts = []
        for sentence in re.split(r"(?<=[.!?])\s+", text):
            match = re.match(r"^([A-Z][\w -]{1,50}?)\s+(is|works at|works for|lives in|is from|uses|owns)\s+(.+?)[.!?]?$", sentence.strip())
            if match:
                subject, predicate, object_value = match.groups()
                facts.append((self.resolver.canonical(subject), predicate.lower(), object_value.strip(), 0.82))
        return facts

    def ingest(self, session_id: str, text: str, source: str):
        """Extract and persist facts from a document or conversation turn."""
        for subject, predicate, object_value, confidence in self.extract_facts(text):
            subject_id = self._entity_id(subject)
            with self._connect() as db:
                db.execute("INSERT OR IGNORE INTO facts(session_id,subject_id,predicate,object,source,confidence) VALUES(?,?,?,?,?,?)", (session_id, subject_id, predicate, object_value, source, confidence))

    def remember_turn(self, session_id: str, role: str, content: str):
        """Persist a turn and extract any explicit facts stated in it."""
        with self._connect() as db:
            db.execute("INSERT INTO memory_turns(session_id,role,content) VALUES(?,?,?)", (session_id, role, content))
        self.ingest(session_id, content, "conversation")

    def context(self, session_id: str, query: str, limit: int = 8) -> tuple[list[str], list[str]]:
        """Return recent turns and facts whose terms overlap the current query."""
        terms = {word.lower() for word in re.findall(r"[A-Za-z0-9]+", query) if len(word) > 2}
        with self._connect() as db:
            turns = db.execute("SELECT role,content FROM memory_turns WHERE session_id=? ORDER BY id DESC LIMIT 8", (session_id,)).fetchall()
            # Document facts use the shared default scope; conversation facts use the active session.
            owner_scope = session_id.split(":", 1)[0]
            facts = db.execute("SELECT e.canonical,f.predicate,f.object FROM facts f JOIN entities e ON e.id=f.subject_id WHERE f.session_id IN (?, ?) ORDER BY f.id DESC LIMIT 50", (session_id, owner_scope)).fetchall()
        fact_lines = [f"{row['canonical']} {row['predicate']} {row['object']}" for row in facts]
        relevant = [fact for fact in fact_lines if not terms or terms & set(re.findall(r"[a-z0-9]+", fact.lower()))][:limit]
        return [f"{row['role']}: {row['content']}" for row in reversed(turns)], relevant
