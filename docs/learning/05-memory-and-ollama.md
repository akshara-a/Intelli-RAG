# Memory and Local Gemma

Conversation memory helps the system understand follow-ups such as “explain that further.” Intelli-RAG stores recent turns and extracts simple facts with an entity resolver. Memory is scoped to the authenticated user and session.

Gemma runs locally through Ollama. This keeps document content and prompts on the local machine and avoids a hosted API key.

## Troubleshooting

Check installed models with:

```powershell
ollama list
```

The configured model must match an installed tag, such as `gemma4:e2b`. If Ollama fails, Intelli-RAG logs the failure and uses its deterministic answer path when evidence is available.

## What to learn next

- Compare retrieval precision and recall on a question set.
- Try a dedicated embedding model.
- Add OCR evaluation for scanned PDFs.
- Measure answer faithfulness against citations.
