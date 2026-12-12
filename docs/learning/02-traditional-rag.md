# Traditional RAG

Traditional RAG follows a mostly fixed pipeline:

```text
Question -> retrieve top passages -> send passages to the model -> answer
```

It is predictable and easy to test. Intelli-RAG's deterministic layer normalizes text, chunks documents, combines lexical search with hashed-vector similarity, and returns citations before the model is called.

## Strengths

- Simple execution path
- Fast and predictable
- Easier to debug
- Good fit for direct factual questions

## Limitations

- It does not plan multiple search steps.
- It may struggle with short follow-up questions.
- It usually treats every question independently.
