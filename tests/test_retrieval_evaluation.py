"""Representative retrieval checks for the deterministic RAG layer."""

from pathlib import Path
from intellirag.infrastructure.sqlite_store import SQLiteVectorStore


def test_retrieval_evaluation_covers_exact_and_semantic_queries():
    """Verify owner isolation and useful evidence for representative questions."""
    database = Path("data/evaluation-test.db")
    store = SQLiteVectorStore(str(database))
    owner = "evaluation-user"
    store.add_document(owner, "product.md", "The Atlas plan costs $20 monthly. It includes email support.")
    store.add_document("other-user", "private.md", "The Atlas plan costs $999 monthly.")

    cases = [
        ("What does the Atlas plan cost?", "product.md"),
        ("Which plan includes email support?", "product.md"),
    ]
    for query, expected_document in cases:
        evidence = store.retrieve(query, owner, limit=3)
        assert evidence, f"No evidence returned for: {query}"
        assert evidence[0].chunk.document == expected_document
        assert all(item.chunk.document != "private.md" for item in evidence)
