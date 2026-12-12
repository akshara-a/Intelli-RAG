"""Ports that keep application use cases independent from infrastructure."""

from typing import Protocol
from intellirag.core.models import Evidence

class RetrievalPort(Protocol):
    """Contract required by the agentic chat use case."""

    def retrieve(self, query: str, limit: int = 8) -> list[Evidence]: ...
