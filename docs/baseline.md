# Financial document retrieval

25 synthetic and IRS queries, document-level labels. Recall counts distinct expected documents in the first five passages. MRR rewards the first correct rank.

| Split | Rerank | Chunks | Recall@5 | MRR@5 |
|---|---|---|---|---|
| fixed | False | 38 | 94.0% | 0.908 |
| fixed | True | 38 | 94.0% | 0.933 |
| semantic | False | 54 | 92.0% | 0.860 |
| semantic | True | 54 | 96.0% | 0.940 |

## Missed sources

- fixed, rerank False, Interest earned on deposits missed ['s2', 's3']
- fixed, rerank False, Investment sales proceeds missed ['s6']
- fixed, rerank True, Interest earned on deposits missed ['s2', 's3']
- fixed, rerank True, Investment sales proceeds missed ['s7']
- semantic, rerank False, Interest earned on deposits missed ['s2', 's3']
- semantic, rerank False, Investment sales proceeds missed ['s6', 's7']
- semantic, rerank True, Interest earned on deposits missed ['s2', 's3']