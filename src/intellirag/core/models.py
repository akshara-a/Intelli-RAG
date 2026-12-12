"""Domain entities shared by every application adapter."""

from dataclasses import dataclass

@dataclass(frozen=True)
class Chunk:
    """A searchable slice of a source document with stable character offsets."""
    id: str
    document: str
    text: str
    start: int
    end: int

@dataclass(frozen=True)
class Evidence:
    """A retrieved chunk plus the score and query terms that supported it."""
    chunk: Chunk
    score: float
    highlights: tuple[str, ...] = ()

@dataclass(frozen=True)
class Answer:
    """A grounded response and the evidence used to produce it."""
    text: str
    evidence: tuple[Evidence, ...]
    mode: str = "deterministic"
    confidence: float = 0.0
