# Intelli-RAG Agent Instructions

These are the repository instructions automatically discovered by Codex.

Detailed project guidance is organized under `.codex/`:

- `.codex/architecture/` - layers, boundaries, and data flow
- `.codex/workflows/` - implementation and review procedures
- `.codex/skills/` - Intelli-RAG-specific engineering rules

## Product

Intelli-RAG is a private document research assistant using SQLite-backed hybrid retrieval and local Gemma through Ollama.

## Required architecture

- Keep `src/intellirag/core` pure and deterministic.
- Keep orchestration in `src/intellirag/application`.
- Keep SQLite, memory, fact extraction, entity resolution, and Ollama adapters in `src/intellirag/infrastructure`.
- Keep FastAPI and browser code at the delivery edge.
- Use `RAG_MODE=agentic` by default; preserve `traditional` as a supported mode.

## Rules

- Ollama is the only model provider; do not add API-key or hosted-provider code.
- Keep secrets in `.env`; never expose or commit them.
- Ground generated answers in retrieved context and preserve source offsets.
- Keep memory session-scoped and document facts inspectable.
- Prefer a deterministic “insufficient evidence” response over unsupported claims.
- Add docstrings and architectural comments for new behavior.
- Run `python -m compileall -q src` and a focused smoke test after changes.
- Update the README when setup, architecture, or behavior changes.
