# Architecture

Intelli-RAG follows clean architecture:

```text
Web UI → FastAPI → ChatService
                    ├── RetrievalPort → SQLiteVectorStore
                    ├── MemoryStore → turns, facts, entities
                    └── OllamaAgent → local Gemma
```

## Domain

`src/intellirag/core` contains document chunks, evidence, answers, normalization, chunking, citation offsets, and deterministic fallback behavior. It must not import FastAPI, SQLite, Ollama, or network clients.

## Application

`src/intellirag/application` coordinates traditional RAG and agentic RAG, follow-up context, memory context, retrieval, and grounded synthesis.

## Infrastructure

`src/intellirag/infrastructure` owns SQLite FTS5, persisted vectors, document storage, conversation memory, fact extraction, entity resolution, and the Ollama HTTP adapter.

## Configuration

Ollama is the only model provider. Configuration is loaded from `.env` using `OLLAMA_URL`, `OLLAMA_MODEL`, `RAG_MODE`, and `INTELLI_RAG_DATABASE_PATH`. No API key is used.
