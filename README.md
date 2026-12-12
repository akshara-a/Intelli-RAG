# Intelli-RAG - Chat With Your Documents

## Start in one command

On Windows, double-click `start.bat` or run this from PowerShell:

```powershell
.\start.bat
```

On macOS or Linux, run:

```bash
chmod +x start.sh
./start.sh
```

The launcher creates the virtual environment, installs dependencies, creates `.env` from `.env.example` when needed, and starts the server at http://127.0.0.1:8000. Ollama must already be running locally with the configured Gemma model.

## What Intelli-RAG is

Intelli-RAG is a private document research assistant. It indexes documents into SQLite, retrieves relevant passages and remembered facts, and uses local Gemma through Ollama to produce grounded answers with citations.

The default configuration is:

- Local Ollama runtime
- Gemma model (`gemma4:e2b` by default)
- SQLite document, vector, memory, and fact storage
- Pure deterministic NLP for normalization, chunking, citations, and fallback answers
- Agentic RAG mode for query context, memory, retrieval, and synthesis

No hosted model or API key is required. PostgreSQL is used for user accounts and authentication sessions; SQLite remains the local RAG store.

### Demo video

[Watch the Intelli-RAG demo](assets/demo-video/Demo.mp4)

### PostgreSQL setup

Create a PostgreSQL database and set `POSTGRES_DSN` in `.env`:

```env
POSTGRES_DSN=postgresql://intellirag:intellirag@localhost:5432/intellirag
```

The API creates the `users` and `auth_sessions` tables automatically at startup.

Signup and login endpoints:

```text
POST /api/auth/signup
POST /api/auth/login
```

Both accept `{ "email": "...", "password": "..." }`. Passwords are PBKDF2-hashed and never stored as plaintext.

## Architecture

The system uses clean architecture with the model and transport details kept at the edges:

```text
Web UI
  ↓
FastAPI composition root
  ↓
ChatService application use case
  ├── RetrievalPort → SQLiteVectorStore
  ├── MemoryStore → turns, facts, and entities
  └── OllamaAgent → local Gemma synthesis
  ↓
Domain NLP → normalization, chunking, citations, deterministic fallback
```

The deterministic core does not call Ollama or the network. The application layer coordinates retrieval, memory, and synthesis. Infrastructure owns SQLite and the Ollama HTTP adapter.

## Key decisions

### Local-first inference

Gemma runs through Ollama on the user's machine. This keeps document content local, avoids API keys, removes hosted-provider dependency, and makes the product reproducible for development.

### SQLite as the RAG store

SQLite stores documents, chunks, FTS5 indexes, vectors, conversation turns, extracted facts, and entities in one portable database. This keeps setup simple while still providing durable retrieval and inspectable data.

### Hybrid retrieval

Retrieval combines SQLite FTS5 lexical matching with cosine similarity over stored hashed n-gram vectors. Lexical search handles exact names and terms well; the vector component provides tolerance for related wording without adding another service.

### Grounded answers by default

Gemma receives retrieved passages and memory context, not the entire database. Answers include source offsets and the UI makes supporting passages clickable. If Ollama is unavailable, the deterministic fallback still returns a grounded extractive response.

### Explicit RAG modes

`RAG_MODE=agentic` is the default. It uses follow-up resolution, conversation memory, fact memory, entity normalization, retrieval broadening, and synthesis. `RAG_MODE=traditional` performs a simpler one-pass retrieval followed by Gemma synthesis.

## Trade-offs

- SQLite is easy to run and inspect, but it is not the best choice for very large multi-tenant workloads.
- Local Gemma improves privacy and cost, but a larger hosted model may produce stronger reasoning.
- Hashed local vectors require no embedding service, but they are less semantically capable than learned embedding models.
- Persistent memory improves follow-up questions, but it requires explicit session management and retention policies in a production deployment.
- The deterministic fact extractor favors precision over recall and intentionally recognizes a limited set of explicit sentence patterns.

## Intentionally omitted

The first version does not include the following production features:

- User signup, login, and account-level authorization
- PDF/DOCX layout-aware parsing and table extraction
- Background ingestion jobs for very large files
- Multi-process database locking and horizontal scaling
- Automatic deletion and retention policies exposed in the UI
- Learned embedding generation and cross-encoder reranking
- Full entity knowledge graphs and human-reviewed fact corrections

These are omitted to keep the first version local, inspectable, and runnable with one command. They should be added before handling sensitive multi-user production traffic.

## Biggest risks

1. Retrieval quality may be insufficient for long, highly technical, or table-heavy documents.
2. Local model quality depends on the installed Gemma variant and available hardware.
3. Memory can retain sensitive facts unless session deletion and retention controls are added.
4. SQLite is not sufficient by itself for strict tenant isolation or large-scale concurrent workloads.

## Decision I would defend most strongly

I would defend the local-first, evidence-first design: every answer is constrained by retrieved document context and exposes its sources, while Gemma runs locally through Ollama. For document decisions, a slightly less fluent answer with inspectable evidence is safer and more useful than a polished answer that cannot show where it came from. This choice also makes privacy, cost, and reproducibility explicit product properties rather than afterthoughts.

## AI development notes

AI tools were used for implementation assistance, but the product architecture, retrieval boundaries, prompt rules, and fallback behavior were reviewed in the repository. A key failure caught during development was treating the first retrieved sentence as the answer; this produced poor responses when the relevant detail appeared later in a chunk. The fallback was changed to rank query-relevant sentences across multiple evidence chunks and preserve citations.

## Process flow

```text
Document upload
    ↓
Text extraction and normalization
    ↓
Chunking with source offsets
    ↓
SQLite storage: documents + FTS5 index + vectors
    ↓
Fact extraction and entity resolution
    ↓
User question + conversation memory
    ↓
Hybrid retrieval: lexical search + vector similarity
    ↓
RAG mode selection
    ├── traditional: retrieve once → Gemma answers from retrieved context
    └── agentic: resolve follow-up → retrieve documents and facts → Gemma synthesizes
    ↓
Answer, confidence, and clickable citations
```

## Traditional RAG vs agentic RAG

Traditional RAG performs one retrieval step and gives the resulting context to Gemma. Agentic RAG additionally uses conversation memory, extracted facts, entity resolution, follow-up context, and retrieval broadening before synthesis.

Switch modes in `.env`:

```env
RAG_MODE=agentic
```

Use `RAG_MODE=traditional` for the simpler one-pass retrieval flow.

Two-layer clean architecture:

1. **Pure NLP / deterministic core** (`src/intellirag/core`) - parsing, normalization, chunking, retrieval, citations, and a grounded fallback answer. It has no framework, network, or LLM dependency.
2. **Agentic / LLM application layer** (`src/intellirag/application`) - intent routing, retrieval tools, conversation memory, and grounded synthesis. The API layer wires adapters and keeps HTTP concerns outside the domain.

## Run

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
uvicorn intellirag.main:app --reload
```

Copy `.env.example` to `.env` and set the local Gemma model name. Intelli-RAG uses Ollama exclusively through its local OpenAI-compatible endpoint; no API key or hosted provider is supported. Open http://127.0.0.1:8000.

## Test locally

### 1. Prepare Ollama and Gemma

Make sure Ollama is running and confirm the installed model name:

```powershell
ollama list
```

If needed, download Gemma:

```powershell
ollama pull gemma4:e2b
```

Copy the environment template:

```powershell
Copy-Item .env.example .env
```

If your model has a different tag, update `OLLAMA_MODEL` in `.env`.

### 2. Start Intelli-RAG

```powershell
$env:PYTHONPATH="src"
uvicorn intellirag.main:app --reload
```

Open http://127.0.0.1:8000.

### 3. Test the user flow

1. Upload a `.txt`, `.md`, `.csv`, or `.json` document.
2. Click the document name to inspect its extracted preview.
3. Ask a question answered by the document.
4. Check the answer mode, confidence, and citations.
5. Click a citation to inspect the exact supporting passage.
6. Ask a short follow-up such as `explain that further` to test conversation memory.
7. Change the response style between Friendly, Concise, Analytical, and Executive.

### 4. Test the API

Check indexed documents:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/documents
```

Ask a question:

```powershell
$body = @{
  query = "What is this document about?"
  style = "analytical"
  session_id = "test-session"
} | ConvertTo-Json

Invoke-RestMethod `
  -Uri http://127.0.0.1:8000/api/chat `
  -Method Post `
  -ContentType "application/json" `
  -Body $body
```

The response should include `answer`, `mode`, `confidence`, and `sources`.

### 5. Test memory and fact extraction

Upload text containing explicit facts, for example:

```text
Alice works at Acme. Alice uses SQLite. The Atlas project is from London.
```

Ask questions about Alice or Atlas, then ask a follow-up in the same browser session. The system stores conversation turns and extracted facts in `data/intellirag.db`.

### 6. Run a code validation check

```powershell
$env:PYTHONPATH="src"
python -m compileall -q src
```

No API key is required. If Ollama is unavailable, Intelli-RAG uses its deterministic grounded fallback.
