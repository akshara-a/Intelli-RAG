"""SQLite-backed hybrid retrieval store.

SQLite provides durable document storage and FTS5 lexical search. Vectors are
stored as JSON arrays so cosine similarity can be computed without requiring a
separate database service; the embedding strategy can later be replaced by a
model-backed adapter without changing the application layer.
"""

import hashlib
import json
import math
import re
import sqlite3
import os
from pathlib import Path
from intellirag.core.models import Chunk, Evidence
from intellirag.core.nlp import chunk_text, normalize

class SQLiteVectorStore:
    """Durable document repository with hybrid FTS and vector retrieval."""

    def __init__(self, path: str | None = None, dimensions: int = 256):
        path = path or os.getenv("INTELLI_RAG_DATABASE_PATH", "data/intellirag.db")
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.dimensions = dimensions
        self._initialize()

    def _connect(self):
        """Open a short-lived connection so requests remain process-safe."""
        connection = sqlite3.connect(self.path)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialize(self):
        """Create the normalized document, chunk, vector, and FTS tables."""
        with self._connect() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS documents(
                    name TEXT PRIMARY KEY, content TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS chunks(
                    id INTEGER PRIMARY KEY AUTOINCREMENT, document TEXT NOT NULL REFERENCES documents(name) ON DELETE CASCADE,
                    chunk_index INTEGER NOT NULL, content TEXT NOT NULL, start_offset INTEGER NOT NULL, end_offset INTEGER NOT NULL,
                    vector TEXT NOT NULL
                );
                CREATE VIRTUAL TABLE IF NOT EXISTS chunks_fts USING fts5(content, document, content='chunks', content_rowid='id');
                CREATE TRIGGER IF NOT EXISTS chunks_ai AFTER INSERT ON chunks BEGIN
                    INSERT INTO chunks_fts(rowid,content,document) VALUES(new.id,new.content,new.document);
                END;
                CREATE TRIGGER IF NOT EXISTS chunks_ad AFTER DELETE ON chunks BEGIN
                    INSERT INTO chunks_fts(chunks_fts,rowid,content,document) VALUES('delete',old.id,old.content,old.document);
                END;
            """)

    def _embed(self, text: str) -> list[float]:
        """Create a deterministic hashed n-gram vector with no network dependency."""
        vector = [0.0] * self.dimensions
        terms = normalize(text)
        for term in terms + [f"{a}_{b}" for a, b in zip(terms, terms[1:])]:
            index = int(hashlib.blake2b(term.encode(), digest_size=4).hexdigest(), 16) % self.dimensions
            vector[index] += 1.0
        norm = math.sqrt(sum(value * value for value in vector)) or 1.0
        return [value / norm for value in vector]

    def _cosine(self, left: list[float], right: list[float]) -> float:
        """Return cosine similarity for normalized vectors."""
        return sum(a * b for a, b in zip(left, right))

    def add_document(self, name: str, text: str) -> int:
        """Upsert a document and atomically replace all of its searchable chunks."""
        chunks = chunk_text(name, text)
        with self._connect() as db:
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("DELETE FROM documents WHERE name=?", (name,))
            db.execute("INSERT INTO documents(name,content) VALUES(?,?)", (name, text))
            for index, chunk in enumerate(chunks):
                db.execute("INSERT INTO chunks(document,chunk_index,content,start_offset,end_offset,vector) VALUES(?,?,?,?,?,?)", (name,index,chunk.text,chunk.start,chunk.end,json.dumps(self._embed(chunk.text))))
        return len(chunks)

    def documents(self) -> list[dict]:
        """Return persisted document previews and indexed chunk counts."""
        with self._connect() as db:
            rows = db.execute("SELECT d.name, substr(d.content,1,900) preview, count(c.id) chunks FROM documents d LEFT JOIN chunks c ON c.document=d.name GROUP BY d.name ORDER BY d.name").fetchall()
            return [dict(row) for row in rows]

    def preview(self, name: str) -> str:
        """Return the complete extracted text for a selected document."""
        with self._connect() as db:
            row = db.execute("SELECT content FROM documents WHERE name=?", (name,)).fetchone()
            return row["content"] if row else ""

    def retrieve(self, query: str, limit: int = 8) -> list[Evidence]:
        """Combine FTS5 rank and vector similarity into a relevance score."""
        query_vector = self._embed(query)
        with self._connect() as db:
            rows = db.execute("SELECT c.*, bm25(chunks_fts) AS lexical FROM chunks_fts JOIN chunks c ON c.id=chunks_fts.rowid WHERE chunks_fts MATCH ? ORDER BY lexical LIMIT 40", (" OR ".join(re.findall(r"[A-Za-z0-9]+", query)),)).fetchall()
            if not rows:
                rows = db.execute("SELECT * FROM chunks ORDER BY id DESC LIMIT 40").fetchall()
        scored = []
        for row in rows:
            lexical = 1 / (1 + abs(float(row["lexical"]))) if "lexical" in row.keys() else 0
            semantic = max(0.0, self._cosine(query_vector, json.loads(row["vector"])))
            score = 0.65 * semantic + 0.35 * lexical
            chunk = Chunk(f"{row['document']}:{row['chunk_index']}", row["document"], row["content"], row["start_offset"], row["end_offset"])
            scored.append(Evidence(chunk, round(score, 4), tuple(normalize(query))))
        return sorted(scored, key=lambda item: item.score, reverse=True)[:limit]
