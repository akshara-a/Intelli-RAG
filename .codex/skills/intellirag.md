# Intelli-RAG Skill Rules

When changing Intelli-RAG:

- Prefer SQLite-backed repositories over in-memory state.
- Prefer explicit ports and adapters over direct infrastructure calls in use cases.
- Use deterministic NLP for normalization, chunking, and fallback answers.
- Use Gemma through Ollama for synthesis only after retrieval.
- Never invent facts that are absent from document evidence or stored memory.
- Treat extracted facts as lower-confidence than direct document passages.
- Preserve clickable citations with document names and character offsets.
- Use `RAG_MODE=traditional` for one-pass retrieval and `RAG_MODE=agentic` for memory-aware orchestration.
- Add docstrings and comments where they explain architectural intent.
- Keep secrets out of source, logs, prompts, examples, and commits.
