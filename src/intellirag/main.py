"""HTTP composition root for the Intelli-RAG service."""

from pathlib import Path
from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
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

@app.post("/api/auth/logout")
def logout(authorization: str | None = Header(default=None)):
    """Revoke the current bearer session."""
    auth.revoke(authorization.removeprefix("Bearer ") if authorization else None)
    return {"ok": True}

def current_user(authorization: str | None = Header(default=None)):
    """Require a valid bearer session for private workspace operations."""
    token = authorization.removeprefix("Bearer ") if authorization else None
    user = auth.user_for_token(token)
    if not user: raise HTTPException(status_code=401, detail="Sign in is required")
    return user

@app.get("/")
def home(): return FileResponse(ROOT / "index.html")

@app.get("/api/documents")
def documents(user=Depends(current_user)):
    """Return document names, previews, and indexed chunk counts."""
    return {"documents": store.documents(user["id"])}

@app.get("/api/documents/{name}")
def document(name: str, user=Depends(current_user)):
    """Return the extracted text preview for a selected source."""
    return {"name": name, "text": store.preview(user["id"], name)}

@app.post("/api/documents")
async def upload(file: UploadFile = File(...), user=Depends(current_user)):
    """Extract text from supported files and index it in the owner's workspace."""
    raw = await file.read(); name = file.filename or "document"
    if name.lower().endswith(".pdf"):
        from io import BytesIO
        from pypdf import PdfReader
        text = "\n\n".join(page.extract_text() or "" for page in PdfReader(BytesIO(raw)).pages)
    elif name.lower().endswith(".docx"):
        from io import BytesIO
        from docx import Document
        document = Document(BytesIO(raw))
        table_text = "\n".join(" | ".join(cell.text.strip() for cell in row.cells) for table in document.tables for row in table.rows)
        text = "\n".join(paragraph.text for paragraph in document.paragraphs)
        text = f"{text}\n\n{table_text}" if table_text else text
    else: text = raw.decode("utf-8", errors="ignore")
    chunks = store.add_document(user["id"], name, text)
    memory.ingest(user["id"], text, name)
    return {"name": name, "chunks": chunks}

@app.post("/api/chat")
def ask(q: Question, user=Depends(current_user)):
    """Answer a question through the application service and return citations."""
    result = chat.ask(q.query, q.style, f"{user['id']}:{q.session_id}", user["id"])
    return {"answer": result.text, "mode": result.mode, "confidence": result.confidence, "sources":[{"document":e.chunk.document,"start":e.chunk.start,"end":e.chunk.end,"score":e.score,"text":e.chunk.text} for e in result.evidence]}
