# Evaluation

## Dataset
`datasets/benchmark/benchmark-v1.jsonl`: 106 hand-written questions over 12 fictional help articles. Each has an id, question,
expected answer, source article(s), **expected facts** (literal substrings of the source: a test fails if one is not found),
category, whether it is answerable, and a split. A SHA-256 of the file is stored with every run.

| Category | Cases | What it checks |
|---|---|---|
| direct_factual | 40 | one fact stated plainly in one article |
| paraphrased | 16 | same, with different wording / typos / informal phrasing |
| multi_step | 10 | a procedure or two facts from one article |
| multi_document | 10 | facts from two articles |
| misleading_premise | 10 | the question assumes something false; the answer must correct it |
| ambiguous | 8 | under-specified question |
| unsupported | 12 | not in the documentation; the right behaviour is to refuse |

**Splits.** 31 cases are `dev`, 75 are `test`. The refusal threshold and the generator's scoring were adjusted looking at dev
only. The test split was run to report results. It is small, so differences of a few points between modes are noise
(one case is 1.3 points). The benchmark was written by the same author as the articles and the code, so it is probably easier than real traffic.

## Metrics
Retrieval (is the right article found?): hit rate@5, precision@5, recall@5, F1, MRR, nDCG@5, context precision, context fact recall.
Answer (is what was written right?): **accuracy** = answerable question: every expected fact appears in the answer; unsupported: the assistant refused;
fact coverage; faithfulness (share of answer sentences supported by the passages, invented numbers); answer relevance (embedding similarity);
hallucination flag. Abstention: precision, recall, F1 of refusing unsupported questions. Every failure gets one cause:
`retrieval_miss`, `fact_not_in_retrieved_context`, `answer_missing_fact`, `wrongly_refused`, `retrieval_miss_refused`, `answered_unsupported`.

Accuracy is a strict substring check on facts, so a correct answer worded differently counts as wrong; it can under-state quality for an LLM generator.
For the extractive default, faithfulness is 100% by construction and says nothing about quality.

## Results (test split, 75 cases, local embedder, extractive generator)

| Mode | Accuracy | Acc. answerable | Hit@5 | MRR | nDCG | Recall | Precision | Faithful | Halluc. | Refusal F1 |
|---|---|---|---|---|---|---|---|---|---|---|
| bm25 | 57.3% | 57.4% | 97.1% | 0.939 | 0.926 | 0.934 | 0.403 | 100.0% | 0.0% | 0.42 |
| dense | 56.0% | 55.9% | 97.1% | 0.939 | 0.925 | 0.944 | 0.396 | 99.4% | 1.7% | 0.40 |
| hybrid | 57.3% | 57.4% | 97.1% | 0.931 | 0.924 | 0.944 | 0.392 | 100.0% | 0.0% | 0.42 |
| hybrid_rerank | 56.0% | 55.9% | 97.1% | 0.946 | 0.925 | 0.944 | 0.395 | 100.0% | 0.0% | 0.42 |

Whole benchmark (dev + test), hybrid_rerank: 64 of 106 correct (60.4%); dev split 71.0%.
By category (all splits): direct_factual 87.5%, misleading_premise 70%, unsupported 66.7%, ambiguous 50%, multi_document 30%, multi_step 30%, paraphrased 25%.
Failure causes (all splits, 42 failures): answer_missing_fact 20, fact_not_in_retrieved_context 8, wrongly_refused 8, answered_unsupported 4, retrieval_miss_refused 2.

## What the numbers say
- **Retrieval is not the bottleneck.** All four modes find the right article for 97.1% of answerable test questions. On a 12-article corpus
  BM25 alone is nearly enough, so this benchmark cannot show the benefit of hybrid search or reranking; the modes are indistinguishable within noise.
- **Answer selection is.** 20 of 42 failures are `answer_missing_fact`: the right article was retrieved but the chosen sentences lack the fact.
  Extractive quoting cannot join two sentences or infer from a paraphrase.
- **Refusal is poorly calibrated.** One confidence threshold cannot separate unsupported questions (dev scores 0.0-0.46) from short paraphrased answerable ones (0.30-0.91). 8 correct questions were refused.
- To raise answer accuracy: an LLM generator with the grounding check, a neural embedder, and a larger benchmark. None was measured here.

Reproduce: `make eval` (writes `benchmarks/results-v1.json`), or the Evaluation page. Runs are stored with config, embedder, dataset hash and per-case results.
