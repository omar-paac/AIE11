# Build log - Technical Challenge 4

Every implementation decision, where it lives, and why. One entry per decision,
added as each stub was written and tested. (`DECISIONS.md` is the graded
write-up; this file is the trail behind it.)

Corpus fact used below: `load_corpus()` yields **14 chunks** across 6 sources
(exercise_advanced 3, exercise_beginner 2, glossary 2, nutrition 3, sleep 2, stress 2).

---

## Stub 1 - `build_bm25_retriever` (`coach_retrieval/retrievers.py`)

| Decision | Where | Why |
| --- | --- | --- |
| Tokenizer = lowercase `[a-z0-9]+` regex, shared by chunks and queries | `_tokenize` in `retrievers.py` | Same tokenizer as S8 Task 2 cell. Punctuation is dropped, so `DOMS?` matches `DOMS`. The query must be split exactly like the chunks or BM25 scores silently go to zero. |
| Build the `BM25Okapi` index once, in the builder; score per query in the inner `retrieve` | `build_bm25_retriever` | Same closure shape as the given `build_dense_retriever`: indexing is a one-time cost, scoring is per query. |
| Import `rank_bm25` inside the builder | `build_bm25_retriever` | Matches the given `load_reranker` style; keeps module import light. |
| Always return k hits, even zero-score ones | inner `retrieve` | Matches the notebook. `define RHR` returns glossary#1 at 2.38 then two 0.0 padding hits; dropping zeros would make BM25 return fewer than k and skew the comparison with dense. |

**Test (no API):** acronym queries `DOMS`, `RHR`, `TDEE` all rank `glossary#1` first;
`a gentle knee-friendly workout` ranks `exercise_beginner#1` first.
