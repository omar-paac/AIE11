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

---

## Stub 2 - `recall_at_k` (`coach_retrieval/evaluate.py`)

Written second (before hybrid), so every later retriever is scored the moment it exists.

| Decision | Where | Why |
| --- | --- | --- |
| Drop `red_flag` cases before scoring; denominator = scored cases (9), not all cases (11) | `recall_at_k` | Red-flag cases have no relevant source, so they can never be hit; counting them would cap recall at 9/11 = 82% for every retriever. The docstring says skip them. |
| A hit = any of the top-k hits' `.source` is in `relevant_sources` (set intersection) | `recall_at_k` | Recall is judged at the source level, as the eval set labels sources, not chunks. Same as S8 Task 5 (`parent_id` there). |
| No guard for zero scored cases | `recall_at_k` | The shipped eval set always has scored cases; an empty set is a broken eval and should fail loudly. |

**Test (no API):** a fake retriever that always returns `glossary` scores 3/9 = 0.333 (the 3 acronym cases), as expected.
BM25 scores 100% at k = 1, 2, 3, 5.

**Finding:** source-level recall on 14 chunks / 6 sources is easy - BM25 already hits 100% at k=1.
The `compare` table at the default k=5 will not separate the retrievers; see the compare step.

**Known quirk in given code (not changed):** `cmd_compare` in `__main__.py` prints
"on 11 reviewed cases", but recall is computed over the 9 non-red-flag cases.

---

## Stub 3 - `build_hybrid_retriever` (`coach_retrieval/retrievers.py`)

| Decision | Where | Why |
| --- | --- | --- |
| Candidate pool per list = `k * 2` | inner `retrieve`, `pool = k * 2` | The docstring hint. Keeps the given signature (no extra arg). It is also the obvious Step-4 tuning knob if the pool turns out too small at k=1 (pool of 2). |
| RRF weight `1 / (rrf_k + rank)`, rank from 1, summed across lists; `rrf_k=60` default kept | inner `retrieve` | Cormack et al. / S8 Task 3. Uses rank only, so dense cosine (~0-1) and BM25 (0-6+) never need reconciling. |
| Key fusion by chunk `id`, keep the first-seen `RetrievedDocument` for text/source | `fused` / `best` dicts | Same doc can appear in both lists; it must accumulate, not duplicate. Same as the notebook's `reciprocal_rank_fusion`. |
| Returned `score` = the fused RRF weight, not either raw score | return line | The docstring contract. |
| Fusion inlined, no separate `reciprocal_rank_fusion` helper | `build_hybrid_retriever` | Used in one place only; a helper adds nothing yet. |

**Test (API):** `what does DOMS mean?` -> glossary#1 with score 0.03279 = 2/61, the maximum
(rank 1 in both lists), so the fusion math is right.

**Finding - the eval set is saturated:** dense, BM25 and hybrid all score recall 100% at
k = 1, 2, 3 and 5, and all three put the correct source at rank 1 for all 9 queries.
Recall@k cannot pick a winner on this eval set. Addressed at the compare step.
