"""Agentic RAG use case and Ollama adapter."""

import os, json, urllib.request, logging
from dotenv import load_dotenv
from intellirag.core.models import Answer, Evidence
from intellirag.core.nlp import deterministic_answer

load_dotenv()
logger = logging.getLogger(__name__)

class OllamaAgent:
    """Adapter for a local Ollama chat-completions endpoint."""
    def __init__(self, url: str | None = None):
        self.url = url or os.getenv("OLLAMA_URL", "http://localhost:11434/v1/chat/completions")
        self.model = os.getenv("OLLAMA_MODEL", "gemma4:e2b")
    def synthesize(self, query: str, evidence: list[Evidence], history: list[str], style: str, rag_mode: str) -> Answer | None:
        """Run the final grounded synthesis step after the agent has gathered context."""
        if not self.url or not evidence:
            return None
        context = "\n\n".join(f"SOURCE {i+1} [{e.chunk.document}:{e.chunk.start}-{e.chunk.end}]\n{e.chunk.text}" for i, e in enumerate(evidence))
        voice = {"friendly":"warm and clear", "concise":"brief and direct", "analytical":"structured and evidence-focused", "executive":"decision-oriented"}.get(style, "clear and helpful")
        process = "Use the retrieved sources directly." if rag_mode == "traditional" else "Reason over the retrieved sources and memory, but do not reveal private chain-of-thought."
        prompt = f"""You are the answer synthesizer in an Intelli-RAG system.
Answer only from the sources. If the sources do not support the answer, say so.
Use a {voice} tone. Format with Markdown headings or bullets when useful.
Cite claims inline using [document:start-end]. Do not invent citations.
{process}
Previous conversation: {history[-4:]}
Question: {query}

{context}"""
        body = json.dumps({"model":self.model,"temperature":0.2,"messages":[{"role":"system","content":"You are a grounded document research assistant."},{"role":"user","content":prompt}]}).encode()
        try:
            req = urllib.request.Request(self.url, body, {"Content-Type":"application/json"})
            data = json.load(urllib.request.urlopen(req, timeout=30))
            return Answer(data["choices"][0]["message"]["content"], tuple(evidence), "agentic-rag", min(0.99, round(sum(e.score for e in evidence[:3]) / 2, 2)))
        except Exception as error:
            logger.warning("Ollama/Gemma synthesis failed; using deterministic fallback: %s", error)
            return None

class ChatService:
    """Application use case coordinating retrieval and optional generation."""
    def __init__(self, repository, memory):
        self.repository, self.memory, self.agent = repository, memory, OllamaAgent()
        self.history: list[str] = []
        self.rag_mode = os.getenv("RAG_MODE", "agentic").lower()
    def ask(self, query: str, style: str = "friendly", session_id: str = "default", owner_id: str = "") -> Answer:
        """Retrieve context first, then use the model adapter or safe fallback."""
        # Both response paths share retrieval, so citations are always available.
        # Retrieval is always performed first so every response has inspectable evidence.
        # Short follow-ups inherit the most recent topic without changing the visible question.
        # Agent step 1: rewrite short follow-ups against the active conversation topic.
        turns, facts = self.memory.context(session_id, query) if self.rag_mode == "agentic" else ([], [])
        context_query = f"{self.history[-1]} {query}" if self.rag_mode == "agentic" and self.history and len(query.split()) < 5 else query
        # Agent step 2: call the retrieval tool exposed by the repository.
        evidence = self.repository.retrieve(context_query, owner_id, limit=8)
        if self.rag_mode == "agentic" and context_query != query:
            # Merge the rewritten follow-up search with the literal question so
            # retrieval keeps both conversational context and exact user terms.
            literal = self.repository.retrieve(query, owner_id, limit=8)
            # Reciprocal-rank fusion reduces dependence on either query rewrite
            # and keeps both exact matches and contextual matches in the pool.
            fused = {}
            for ranking in (evidence, literal):
                for rank, item in enumerate(ranking, start=1):
                    fused[item.chunk.id] = (item, fused.get(item.chunk.id, (item, 0))[1] + 1 / (60 + rank))
            evidence = [item for item, _ in sorted(fused.values(), key=lambda pair: pair[1], reverse=True)[:8]]
        # Agent step 3: if retrieval is weak, broaden the search with the raw question.
        if len(evidence) < 2 and context_query != query:
            evidence = self.repository.retrieve(query, owner_id, limit=8)
        # Agent step 4: synthesize only after tools have supplied grounded context.
        result = self.agent.synthesize(query, evidence, turns + [f"fact: {fact}" for fact in facts], style, self.rag_mode)
        if result is None:
            logger.info("Using deterministic answer fallback for query: %s", query[:120])
            result = deterministic_answer(query, evidence)
        self.history.append(query)
        self.memory.remember_turn(session_id, "user", query)
        self.memory.remember_turn(session_id, "assistant", result.text)
        return result
