# Agentic RAG

Agentic RAG adds decision-making around retrieval. The system can use conversation history, resolve a follow-up question, search more than once, merge evidence, and then ask the model to synthesize the result.

In Intelli-RAG, the agentic path can:

1. Read recent conversation context and extracted facts.
2. Expand a short follow-up with the previous topic.
3. Retrieve using both the rewritten question and the literal question.
4. Fuse the result rankings.
5. Generate a grounded answer with Gemma through Ollama.

## Trade-off

Agentic RAG can answer more naturally, but it is more complex and can be slower. Traditional RAG is often the better default when predictability matters more than conversational flexibility.
