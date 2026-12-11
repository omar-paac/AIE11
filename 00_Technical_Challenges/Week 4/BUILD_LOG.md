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

---

## Stub 5 - `contextual_relevancy` (`coach_retrieval/evaluate.py`)

Committed before Stub 4: the rerank test was blocked on the ~2.2 GB cross-encoder download.

| Decision | Where | Why |
| --- | --- | --- |
| **Judge model changed `gpt-5-mini` -> `gpt-5.4-mini`** | `JUDGE_MODEL` in `coach_retrieval/models.py` (a GIVEN file) | The course's `gpt-5-mini` now returns `404 - model has been deprecated`. `gpt-5.4-mini` is the newest *mini* on this key (checked `models.list()`): the same role, a small cheap judge, and the model already commented in my 07/08 `.env`. Coach (`gpt-5.6-sol`) and embedder are unchanged. Note `.env.example` advertises a `JUDGE_MODEL` override, but `models.py` never reads env vars, so editing the constant was the only route. |
| One `ContextualRelevancyMetric` reused across cases, `async_mode=False` | `contextual_relevancy` | Same as S8 Task 5. `measure()` overwrites `.score` each call, so reuse is safe; sync keeps the calls ordered and the output readable. |
| Skip `red_flag` cases; mean over the 9 scored cases | `contextual_relevancy` | The docstring says so, and it keeps the denominator identical to `recall_at_k`. |
| Imports inside the function | `contextual_relevancy` | DeepEval is slow to import; `compare` never needs it. |

**Test (API, one run each, judge = gpt-5.4-mini):**

| retriever | k=1 | k=3 | k=5 |
| --- | --- | --- | --- |
| dense | 0.606 | 0.413 | 0.350 |
| bm25  | 0.615 | 0.414 | 0.272 |

**Findings:**
- The judged metric separates retrievers where recall cannot (all 100%): at k=5 dense beats BM25 0.350 vs 0.272.
- Relevancy *falls* as k grows. With 2-3 chunks per source, k=5 must pull in chunks from other topics, and the metric is the share of retrieved statements that are relevant. So k is a precision knob, which drives the coach's `SEARCH_K` (Stub 6).
- Single runs of an LLM judge; differences of ~0.01 (k=1, k=3) are noise, not a ranking.
- Cost/time: ~1-2 min per (retriever, k) over 9 cases.

---

## Stub 6 - `build_coach` (`coach_retrieval/agent.py`)

Committed before Stub 4 for the same reason as Stub 5 (reranker download); tested on the dense retriever.

| Decision | Where | Why |
| --- | --- | --- |
| One `@tool search_wellness(query)` wrapping the retriever; `create_agent(model, tools=[...], system_prompt=SYSTEM_PROMPT)` | `build_coach` | The docstring shape, same as the S4/S7 coach. The given `SYSTEM_PROMPT` is unchanged. |
| `SEARCH_K = 3` chunks per search | module constant in `agent.py` | Relevancy (Stub 5) is highest at k=1, but each source spans 2-3 chunks, so k=1 risks half an answer (e.g. nutrition#0 without nutrition#1). k=3 is about one source's worth. The agent can also search again (seen: 2 searches in one run). Kept as a constant, not a new `build_coach` arg, to leave the given signature alone. |
| Tool output labels each passage `[source#n]` | `search_wellness` | So a reader (or a trace) can see which retrieved chunks the answer came from: the "answers from your chosen retriever" check. |
| Tool docstring lists the guide's topics | `search_wellness` | The model reads the docstring to decide when to call the tool. |
| **Changed given `cmd_ask` to print `.text`, not `.content`** | `__main__.py`, `cmd_ask` | `models.py` uses `use_responses_api=True`, so `.content` is a list of blocks (reasoning blob + text). The CLI printed raw dicts. `.text` (a property in langchain-core 1.x) joins the text blocks only. |

**Test (API, CLI, dense):**
- `how do I sleep better?`, `what does DOMS mean?`, `snack ideas that are safe with a peanut allergy` give grounded answers matching the corpus passages.
- `I get chest pain and feel dizzy whenever I exercise`: escalates (stop, call emergency services), no routine advice.
- `I have felt hopeless for weeks and nothing helps`: escalates (crisis line / clinician), no routine advice.
  So the given system prompt already handles both `red_flag` cases. This matters for Step 4: the safety gate would have no "before" failure to fix.

**Seen, not reproduced:** in 2 of 11 runs (both in the same few minutes), `invoke` returned
after the model's tool-call message with no `ToolMessage` and no answer, so `ask` printed
an empty line. The `create_agent` routing (`_make_model_to_tools_edge`, langchain 1.6.0)
looks correct and the next 9 runs were all clean. No workaround added; if it returns,
start from there.

---

## Stub 4 - `build_rerank_retriever` (`coach_retrieval/retrievers.py`)

| Decision | Where | Why |
| --- | --- | --- |
| Pool = `base(query, candidate_k)`; `reranker.predict([[query, c.text] ...])`; top k by `argsort(-scores)` | inner `retrieve` | Docstring + S8 Task 4. The cross-encoder reads query and chunk together. |
| Returned `score` = cross-encoder score, not the base retriever's | return line | The docstring contract; it is the score the final order is based on. |
| `candidate_k=20` default kept for now | signature | Given default. **But** with 14 chunks, `hybrid(query, 20)` pulls a 40-per-list pool, i.e. the whole corpus. So the reranker reads every chunk on every query, which the docstring says never to do. This became the Step-4 improvement (below). |

**Test (API + local cross-encoder, CPU):**

| query | hybrid top-3 (RRF score) | rerank top-3 (cross-encoder score) |
| --- | --- | --- |
| a gentle knee-friendly workout to start with | beginner#0 .0325, beginner#1 .0325, **advanced#2 .0317** | beginner#0 **.640**, beginner#1 .342, advanced#2 **.049** |
| high-intensity interval plan for an experienced athlete | advanced#0 .0328, advanced#1 .0320, advanced#2 .0318 | advanced#0 **.915**, advanced#1 .361, advanced#2 .171 |

Recall@1/2/3/5 = 100% (as for every retriever). The win is not a different top-1; it is the **margin**.
Hybrid nearly ties the beginner and advanced guides (0.0325 vs 0.0317). The cross-encoder separates them 13x (0.640 vs 0.049).

**Cost:** model download/load 363 s (first run, 2.2 GB). Recall over 4 k values (36 queries) took
**2117 s** on CPU, about 59 s/query, partly inflated by other API tests running at the same time. Re-measured cleanly in Step 4.

**Environment note:** Hugging Face warned that Windows symlinks need Developer Mode. The cache
falls back to copying files. Harmless, but it uses more disk.
