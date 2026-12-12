# What is RAG?

RAG means Retrieval-Augmented Generation. It combines two jobs:

1. Retrieval finds relevant passages in a document collection.
2. Generation writes an answer using those passages.

Without retrieval, a language model may answer from general training knowledge or guess. RAG gives it a smaller, inspectable context from the user's documents.

## Simple flow

```text
Question -> search documents -> select passages -> generate answer with sources
```

The important design principle is that an answer should be supported by retrieved evidence. If evidence is missing, the system should say that it does not know.
