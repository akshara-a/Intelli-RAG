"""Pure deterministic text processing and retrieval algorithms."""

import re
from .models import Answer, Chunk, Evidence

STOP = set("a an and are as at be by for from has have how i in is it of on or that the their this to was what when where which who why with you your".split())

def normalize(text: str) -> list[str]:
    """Lowercase text, keep simple word tokens, and remove stop words."""
    # Normalization makes matching resilient to capitalization and punctuation.
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP and len(w) > 1]

def chunk_text(document: str, text: str, size: int = 900, overlap: int = 120) -> list[Chunk]:
    """Split text into overlapping windows while preserving source offsets."""
    # Compact whitespace before chunking so offsets remain predictable.
    clean = re.sub(r"\s+", " ", text).strip()
    if not clean: return []
    result, start, i = [], 0, 0
    while start < len(clean):
        end = min(len(clean), start + size)
        # Prefer a word boundary so citations never cut through a word.
        if end < len(clean):
            boundary = clean.rfind(" ", start, end)
            if boundary > start + size // 2: end = boundary
        result.append(Chunk(f"{document}:{i}", document, clean[start:end], start, end))
        if end == len(clean): break
        start = max(end - overlap, start + 1); i += 1
    return result

def deterministic_answer(query: str, evidence: list[Evidence]) -> Answer:
    """Produce a grounded fallback answer without network or model calls."""
    if not evidence:
        return Answer("## I couldn't find a grounded answer\n\nTry using a more specific question or upload another source.", (), confidence=0.0)
    # Keep the response bounded while retaining several supporting passages.
    # Rank individual sentences so the answer reflects the question, not chunk order.
    sentences = []
    query_terms = set(normalize(query))
    for item in evidence[:5]:
        for sentence in re.split(r"(?<=[.!?])\s+", item.chunk.text):
            terms = set(normalize(sentence))
            overlap = len(query_terms & terms)
            if overlap:
                sentences.append((overlap + item.score, sentence.strip()))
    sentences.sort(reverse=True)
    selected = []
    for _, sentence in sentences:
        if sentence and sentence not in selected:
            selected.append(sentence)
        if len(selected) == 3:
            break
    answer = " ".join(selected)[:900] or evidence[0].chunk.text[:900]
    citations = ", ".join(f"[{e.chunk.document} · {e.chunk.start}-{e.chunk.end}]" for e in evidence[:3])
    confidence = min(0.98, round(sum(e.score for e in evidence[:3]) / max(1, len(evidence[:3]) * 2), 2))
    return Answer(f"## Answer\n\n{answer}\n\n### Key takeaway\n- Supported by {len(evidence)} retrieved passage(s).\n\n### Sources\n{citations}", tuple(evidence), confidence=confidence)
