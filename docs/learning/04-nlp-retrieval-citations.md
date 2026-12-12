# NLP, Retrieval, and Citations

Natural language processing (NLP) prepares text so a computer can work with it. Common steps include normalization, sentence splitting, chunking, and extracting entities or facts.

## Why chunk documents?

Large documents are split into smaller passages. Smaller passages improve search precision and make it easier to show the exact supporting text.

## Hybrid retrieval

Intelli-RAG combines:

- Lexical retrieval: matches important words using SQLite FTS5.
- Vector similarity: compares deterministic hashed text representations.

Combining both helps exact terms and related wording contribute to the ranking.

## Why citations matter

The system returns the document name and character offsets for each selected passage. This lets a user inspect the evidence instead of trusting an unsupported answer.
