# Implementation Workflow

1. Inspect the repository and identify the affected layer.
2. Preserve dependency direction: domain → application contracts → infrastructure adapters.
3. Add or update a focused method rather than duplicating a parallel path.
4. Keep answers grounded in retrieved evidence and retain source offsets.
5. Keep session memory separate from global document facts.
6. Update README and `.env.example` when behavior or startup changes.
7. Run `python -m compileall -q src`.
8. Run a focused SQLite or API smoke test.
9. Search for stale names, unused providers, exposed credentials, and dead code.
