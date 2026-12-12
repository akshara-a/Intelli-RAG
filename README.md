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
- Gemma model (`gemma3:4b` by default)
- SQLite document, vector, memory, and fact storage
- Pure deterministic NLP for normalization, chunking, citations, and fallback answers
- Agentic RAG mode for query context, memory, retrieval, and synthesis

No hosted model or API key is required.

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
ollama pull gemma3:4b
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
