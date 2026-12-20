# Financial document retrieval

25 synthetic and IRS queries, document-level labels. Recall counts distinct expected documents in the first five passages. MRR rewards the first correct rank.

| Split | Rerank | Chunks | Recall@5 | MRR@5 |
|---|---|---|---|---|
| fixed | False | 38 | 98.0% | 0.948 |
| fixed | True | 38 | 98.0% | 0.973 |
| semantic | False | 54 | 96.0% | 0.900 |
| semantic | True | 54 | 100.0% | 0.980 |

## Missed sources

- fixed, rerank False, Investment sales proceeds missed ['s6']
- fixed, rerank True, Investment sales proceeds missed ['s7']
- semantic, rerank False, Investment sales proceeds missed ['s6', 's7']