# RAG pipeline

1. **Extract** (`services/extraction.py`): PDF (pypdf), DOCX (python-docx), TXT, Markdown with optional YAML front matter.
2. **Clean** (`cleaning.py`): normalise whitespace and line breaks. The cleaned text is the document users read.
3. **Chunk** (`chunking.py`): split on headings, keep the heading path ("Refund policy > Monthly renewals") with every chunk,
   pack paragraphs up to ~110 words, never split mid-sentence, keep tables whole.
4. **Screen** (`guard.py`): regexes for instruction override, prompt extraction, role override, fake role tags and exfiltration;
   matching chunks are stored but excluded from retrieval and shown as quarantined.
5. **Index** (`retrieval.py`): BM25 (`rank_bm25`) over stemmed tokens with the title and heading included; dense vectors in FAISS `IndexFlatIP`.
   The default embedder is a **local TF-IDF (1-2 grams) + truncated SVD (LSA, 128 dims)** model fitted on the corpus: offline, deterministic,
   but not a neural model. `BEACON_EMBEDDING_PROVIDER=sentence-transformers` selects a real model (not run here).
6. **Search**: rewrite follow-ups using the conversation, take top 20 from BM25 and from dense, fuse by reciprocal rank fusion (k=60),
   then rerank with a weighted score: 0.25 term coverage, 0.25 idf-weighted coverage, 0.15 BM25, 0.15 dense, 0.10 heading match, 0.10 bigram overlap.
7. **Gate**: if the best passage's rerank score is below `min_confidence` (0.42), refuse. The value was chosen on the dev split
   (20 of 31 correct at 0.30-0.40, 22 at 0.42-0.45, 20 at 0.50).
8. **Generate**: the extractive provider scores every sentence of the top passages (idf-weighted overlap, embedding similarity, a bonus
   for numbers on "how long / how many" questions, passage score) and quotes up to four, with `[n]` citations. A small, general
   help-centre vocabulary (`RELATED` in `providers/extractive.py`, e.g. "last" ~ "valid") widens matching at reduced weight; it was
   written while looking at dev failures, which is a mild form of tuning to this corpus and is called out here for that reason.
9. **Verify**: for LLM providers, every sentence and number in the answer must be supported by the passages (`grounding.py`);
   below `faithfulness_floor` the extractive answer replaces it. A provider error also falls back to extractive and sets `degraded`.
10. **Cite**: each source carries the passage, its heading path and the supporting sentence(s), shown in the UI.
