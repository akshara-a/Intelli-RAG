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
                    name TEXT PRIMARY KEY, owner_id TEXT NOT NULL DEFAULT '', content TEXT NOT NULL,
                    ingestion_version INTEGER NOT NULL DEFAULT 1, created_at TEXT DEFAULT CURRENT_TIMESTAMP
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
            columns = {row[1] for row in db.execute("PRAGMA table_info(documents)")}
            if "owner_id" not in columns:
                db.execute("ALTER TABLE documents ADD COLUMN owner_id TEXT NOT NULL DEFAULT ''")
            if "ingestion_version" not in columns:
                db.execute("ALTER TABLE documents ADD COLUMN ingestion_version INTEGER NOT NULL DEFAULT 1")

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

    def add_document(self, owner_id: str, name: str, text: str) -> int:
        """Upsert a document and atomically replace all of its searchable chunks."""
        storage_name = f"{owner_id}::{name}"
        chunks = chunk_text(name, text)
        with self._connect() as db:
            db.execute("PRAGMA foreign_keys=ON")
            previous = db.execute("SELECT ingestion_version FROM documents WHERE name=?", (storage_name,)).fetchone()
            version = (previous[0] + 1) if previous else 1
            db.execute("DELETE FROM documents WHERE name=?", (storage_name,))
            db.execute("INSERT OR REPLACE INTO documents(name,owner_id,content,ingestion_version) VALUES(?,?,?,?)", (storage_name, owner_id, text, version))
            for index, chunk in enumerate(chunks):
                db.execute("INSERT INTO chunks(document,chunk_index,content,start_offset,end_offset,vector) VALUES(?,?,?,?,?,?)", (storage_name,index,chunk.text,chunk.start,chunk.end,json.dumps(self._embed(chunk.text))))
        return len(chunks)

    def documents(self, owner_id: str) -> list[dict]:
        """Return persisted document previews and indexed chunk counts."""
        with self._connect() as db:
            rows = db.execute("SELECT d.name, substr(d.content,1,900) preview, count(c.id) chunks FROM documents d LEFT JOIN chunks c ON c.document=d.name WHERE d.owner_id=? GROUP BY d.name ORDER BY d.name", (owner_id,)).fetchall()
            return [{**dict(row), "name": row["name"].split("::", 1)[-1]} for row in rows]

    def preview(self, owner_id: str, name: str) -> str:
        """Return the complete extracted text for a selected document."""
        with self._connect() as db:
            row = db.execute("SELECT content FROM documents WHERE name=? AND owner_id=?", (f"{owner_id}::{name}", owner_id)).fetchone()
            return row["content"] if row else ""

    def retrieve(self, query: str, owner_id: str = '', limit: int = 8) -> list[Evidence]:
        """Fuse calibrated lexical and dense rankings without stale chunks."""
        query_vector = self._embed(query)
        terms = " OR ".join(re.findall(r"[A-Za-z0-9]+", query))
        with self._connect() as db:
            lexical_rows = db.execute("SELECT c.*, bm25(chunks_fts) AS lexical FROM chunks_fts JOIN chunks c ON c.id=chunks_fts.rowid JOIN documents d ON d.name=c.document WHERE d.owner_id=? AND chunks_fts MATCH ? ORDER BY lexical LIMIT 40", (owner_id, terms)).fetchall() if terms else []
            dense_rows = db.execute("SELECT c.* FROM chunks c JOIN documents d ON d.name=c.document WHERE d.owner_id=?", (owner_id,)).fetchall()
        dense_rows = sorted(dense_rows, key=lambda row: self._cosine(query_vector, json.loads(row["vector"])), reverse=True)[:40]
        lexical_weight = float(os.getenv("LEXICAL_RRF_WEIGHT", "0.35"))
        dense_weight = float(os.getenv("DENSE_RRF_WEIGHT", "0.65"))
        fused = {}
        for rank, row in enumerate(lexical_rows, start=1):
            fused[row["id"]] = [row, lexical_weight / (60 + rank)]
        for rank, row in enumerate(dense_rows, start=1):
            entry = fused.setdefault(row["id"], [row, 0.0])
            entry[1] += dense_weight / (60 + rank)
        scored = []
        max_score = max((entry[1] for entry in fused.values()), default=1.0)
        for row, raw_score in sorted(fused.values(), key=lambda entry: entry[1], reverse=True)[:limit]:
            score = raw_score / max_score
            display_name = row["document"].split("::", 1)[-1]
            chunk = Chunk(f"{row['document']}:{row['chunk_index']}", display_name, row["content"], row["start_offset"], row["end_offset"])
            scored.append(Evidence(chunk, round(score, 4), tuple(normalize(query))))
        return scored
