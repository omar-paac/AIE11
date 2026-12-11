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

---

## Step 3 - `compare`, `eval`, and picking the winner

Raw output: `results/baseline_candidate_k20.txt` (CLI runs, one after another, nothing else running).

| retriever | recall@1 | recall@5 | contextual relevancy @3 (judge gpt-5.4-mini) | `eval` wall time |
| --- | --- | --- | --- | --- |
| dense (baseline) | 100% | 100% | 0.41 | 158 s |
| bm25 | 100% | 100% | 0.40 | 91 s |
| hybrid | 100% | 100% | 0.41 | 98 s |
| **rerank** | 100% | 100% | **0.46** | **854 s** |

| Decision | Where | Why |
| --- | --- | --- |
| Ran `compare` at k=1 as well as the default k=5 | `results/baseline_candidate_k20.txt` | k=5 over 14 chunks returns a third of the corpus, so recall is trivially 100%. k=1 is the strictest structural test. It is *still* 100% for all four, so recall cannot rank these retrievers on this eval set (comprehension Q4, live). |
| Judged relevancy at **k=3**, not the default 5 | `eval --k 3` | k=3 is what the coach actually retrieves (`SEARCH_K`). Scoring the context the coach really sees is the honest number. |
| **Winner: rerank** | DECISIONS.md | The only metric that separates the retrievers says so: relevancy 0.46 vs 0.41 for dense (+0.05, about +12%). It is also the only retriever that pulls the beginner/advanced near-duplicates apart (0.640 vs 0.049; hybrid 0.0325 vs 0.0317). |
| Caveat kept on the record | DECISIONS.md | +0.05 is one run of an LLM judge on 9 cases. dense/bm25/hybrid at 0.40-0.41 are a tie. The rerank lead is the largest gap in the table but not proven beyond noise. |
| Cost problem found | Step 4 | `eval --retriever rerank` took 854 s vs 158 s for dense. Rerank costs ~70-80 s per query on this laptop's CPU, because `candidate_k=20` exceeds the 14-chunk corpus: the reranker reads every chunk. |

---

## Step 4 - the measured improvement

Raw output: `results/rerank_pool_measure.txt` (`measure_rerank_pool.py`) and
`results/source_precision_at3.txt` (`source_precision.py`).

| retriever | source precision@3 (deterministic) | relevancy@3 (judge, one run) | rerank latency |
| --- | --- | --- | --- |
| dense (baseline) | 16/27 = 59% | 0.41 | - |
| bm25 | 15/27 = 56% | 0.40 | - |
| hybrid | 15/27 = 56% | 0.41 | - |
| **rerank, pool 20 (= all 14 chunks)** | **17/27 = 63%** | **0.46** (CLI) / **0.50** (measure run) | 27.8 s/query |
| rerank, pool 8 | 16/27 = 59% | 0.45 | 15.9 s/query |
| rerank, pool 5 | 14/27 = 52% | 0.40 | 7.2 s/query |

| Decision | Where | Why |
| --- | --- | --- |
| Added **source precision@k** as a measurement script, not a change to `evaluate.py` | `source_precision.py` | Recall is saturated (100% everywhere) and the judge is noisy, so neither alone can defend a +0.05. Share of top-k chunks from the labelled source is free, deterministic, and measures the same thing the judge does (how much retrieved text is on topic). It agreed with the judge's ranking on every row. Kept outside the graded app so the six stubs stay as specified. |
| Tested shrinking the rerank pool (the "tuned candidate pool" option) | `measure_rerank_pool.py` | `candidate_k=20` reads the whole corpus, against the docstring rule. Hypothesis: a pool of 5-8 keeps quality and cuts latency. **Result: rejected.** Latency fell 3.9x at pool 5, but top-3 changed on 5 of 9 queries (e.g. sleep lost `sleep#1`, DOMS lost `glossary#0`). Precision fell to 52%, below dense. Hybrid ranks same-source siblings low, and a small pool cuts them off before the reranker can lift them back. |
| Checked the relevancy drop was not judge noise before believing it | inline top-3 id diff, this log | If top-3 had been identical across pools, the 0.50 -> 0.40 drop would have been pure judge noise. It was not identical (4/9 same), and the deterministic precision moved the same way. |
| **Kept `candidate_k=20`** | `build_rerank_retriever` default (unchanged) | On a 14-chunk corpus the reranker *is* stage one and two; every smaller pool measured gave quality back. The cost is ~28 s per search on this laptop's CPU. |
| **The improvement = shipping rerank over the dense baseline** | DECISIONS.md, `ask` default (`__main__.py`, already `rerank`) | Before (dense) -> after (rerank, pool 20): source precision@3 59% -> 63%, relevancy@3 0.41 -> 0.46-0.50, near-duplicate margin 1.03x (hybrid) -> 13x. The README lists "a better retriever" as a valid improvement. |
| Did not pick the safety gate | - | Both `red_flag` cases already escalate under the given system prompt (Stub 6 test), so a gate would show 2/2 -> 2/2: no before/after to report. |

**Honest size of the win:** +1 on-topic chunk out of 27, and about +0.05-0.09 judged relevancy, on 9 cases.
Directionally consistent across two independent measures, but small. The near-duplicate margin is the strongest evidence.

---

## Step 5 - clean-terminal run

Fresh `pwsh -NoProfile` process, `PYTHONUTF8` removed, from the Week 4 folder:

```
uv run python -m coach_retrieval ask "a knee-friendly workout to start with" --retriever rerank
```

Exit code 0. The answer (3 sessions/week, 5-10 min warm-up, 20-30 min low-impact cardio,
sit-to-stands / wall push-ups / glute bridges, no deep squats, jumping or running) matches
`data/corpus/exercise_beginner.md` line for line. The advanced guide did not leak in, and
Sam's knee constraint is respected. Non-ASCII output (’, –) printed fine without `PYTHONUTF8`.

## Still Omar's (not done here)

- Loom (<= 5 min): the `compare` table, why rerank, the before/after.
- One real question from someone else, run through the coach, and what they said.
- Repo link on Maven + the social post.
- Nothing pushed. All commits are local on `main`.
