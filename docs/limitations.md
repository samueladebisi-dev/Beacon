# Known limitations

- **Answer accuracy is 56% on the held-out test split** with the default generator; paraphrased, multi-step and multi-document questions are weak (25-30%).
- The default "embeddings" are LSA fitted on 12 short articles, not a neural model: little semantic generalisation. The optional sentence-transformers path is untested.
- The extractive generator quotes sentences; it cannot combine or rephrase. LLM providers exist but were never run against a real API, so no accuracy claim is made for them.
- One refusal threshold is a blunt tool (refusal F1 0.42); 8 answerable test questions were wrongly refused.
- The benchmark is small (75 test cases), written by the project author, over a small fictional corpus; hybrid search and reranking cannot be told apart from BM25 on it.
- The `RELATED` vocabulary in the extractive generator was written while reading dev failures.
- The grounding check is lexical (term and number support), not entailment; the injection guard is pattern-based and can be evaded.
- In-memory rate limiting and index: single process only. No refresh tokens, password reset, user management UI, or per-document permissions.
- Not exercised: Docker/Compose, Postgres, Windows/macOS, scanned (image-only) PDFs (no OCR), non-English text, load.
- Demo traffic (`seed_demo_traffic`) has synthetic timestamps and ratings and is flagged `is_demo`.
