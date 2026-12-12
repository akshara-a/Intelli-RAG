"""HTTP composition root for the Intelli-RAG service."""

from pathlib import Path
from fastapi import FastAPI, File, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from intellirag.application.chat import ChatService
from intellirag.infrastructure.sqlite_store import SQLiteVectorStore
from intellirag.infrastructure.memory import MemoryStore
from intellirag.infrastructure.auth import AuthStore

# Keep state local to this process; a repository adapter can replace it later.
app = FastAPI(title="Intelli-RAG")
# The service is initialized at startup so HTTP handlers remain thin.
store, memory, auth, chat = SQLiteVectorStore(), MemoryStore(), None, None
ROOT = Path(__file__).parent / "web"

class Question(BaseModel):
    """Validated request body for the chat endpoint."""
    query: str
    style: str = "friendly"
    session_id: str = "default"

class Credentials(BaseModel):
    """Signup or login credentials received over HTTPS."""
    email: str
    password: str

@app.on_event("startup")
def initialize_auth():
    """Initialize PostgreSQL auth tables when the API starts."""
    global auth
    auth = AuthStore()

@app.on_event("startup")
def boot():
    """Create application services after the web process starts."""
    global chat; chat = ChatService(store, memory)

@app.post("/api/auth/signup")
def signup(credentials: Credentials):
    """Create a PostgreSQL user account."""
    try: return auth.signup(credentials.email, credentials.password)
    except ValueError as error: return {"error": str(error)}

@app.post("/api/auth/login")
def login(credentials: Credentials):
    """Authenticate a user and return an opaque session token."""
    try: return auth.login(credentials.email, credentials.password)
    except ValueError as error: return {"error": str(error)}

@app.get("/")
def home(): return FileResponse(ROOT / "index.html")

@app.get("/api/documents")
def documents():
    """Return document names, previews, and indexed chunk counts."""
    return {"documents": store.documents()}

@app.get("/api/documents/{name}")
def document(name: str):
    """Return the extracted text preview for a selected source."""
    return {"name": name, "text": store.preview(name)}

@app.post("/api/documents")
async def upload(file: UploadFile = File(...)):
    """Decode an uploaded text document and index it in the deterministic core."""
    raw = await file.read(); text = raw.decode("utf-8", errors="ignore")
    name = file.filename or "document"
    chunks = store.add_document(name, text)
    memory.ingest("default", text, name)
    return {"name": name, "chunks": chunks}

@app.post("/api/chat")
def ask(q: Question):
    """Answer a question through the application service and return citations."""
    result = chat.ask(q.query, q.style, q.session_id)
    return {"answer": result.text, "mode": result.mode, "confidence": result.confidence, "sources":[{"document":e.chunk.document,"start":e.chunk.start,"end":e.chunk.end,"score":e.score,"text":e.chunk.text} for e in result.evidence]}
