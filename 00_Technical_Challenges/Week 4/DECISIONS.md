# Decisions

One row, one decision. Week 1 was retrieval by hand; Week 2 was the agent and its
boundary; Week 3 was the harness. This week is **retrieval as a measured choice** -
you built more than one retriever and let an eval pick between them. By Week 5 this
file explains the decisions you made across the whole bootcamp.

The step-by-step trail (every implementation choice, where it lives, and why) is in
[`BUILD_LOG.md`](BUILD_LOG.md). The pipeline is drawn in [`DIAGRAM.md`](DIAGRAM.md).

## Which retriever, and why

**What I shipped**

The coach searches with **rerank**: hybrid (dense + BM25 fused with RRF) pulls a
candidate pool, and the `bge-reranker-v2-m3` cross-encoder re-scores it. The pool is
`candidate_k=20`, which on this 14-chunk corpus is every chunk.

**The number behind it**

Nine reviewed cases (the two `red_flag` cases are not scored for retrieval). Judge: `gpt-5.4-mini`.

| retriever | recall@1 | recall@5 | source precision@3 | contextual relevancy@3 |
| --- | --- | --- | --- | --- |
| dense (baseline) | 100% | 100% | 59% | 0.41 |
| bm25 | 100% | 100% | 56% | 0.40 |
| hybrid | 100% | 100% | 56% | 0.41 |
| **rerank** | 100% | 100% | **63%** | **0.46** |

- **Recall did not pick the winner.** It is 100% for all four even at k=1: every
  retriever puts the right source first on every query. On 6 sources and 14 chunks this
  eval set is too easy to separate retrievers structurally. This is the "recall can lie"
  case: a tie at 100% would have let me ship anything.
- **The judged score and a deterministic check did.** Source precision@3 is the share of the
  top-3 chunks that come from the labelled source. It ranks the retrievers the same way the
  judge does, so the rerank lead isn't judge noise.
- **Where rerank pulled ahead: the near-duplicates.** For "a gentle knee-friendly workout to
  start with", hybrid scores the beginner and advanced guides 0.0325 vs 0.0317 (a coin
  flip). The cross-encoder scores them 0.640 vs 0.049. Paraphrase and acronym queries were
  already solved by every retriever.
- Hybrid was not better than dense here (56% vs 59%). Fusing BM25 pulled in off-topic
  chunks that share a word with the query.

**What would change my mind**

- **Latency.** Rerank costs ~28 s per search on this laptop's CPU (dense is well under a
  second). For a live coach with a latency budget I would ship **dense**: it ties
  rerank-with-a-pool-of-8 (59%) at a fraction of the cost. A GPU, or a smaller
  cross-encoder, would change that again.
- **A bigger eval set.** The rerank lead is one on-topic chunk out of 27 on 9 cases. A
  set with more near-duplicate queries would test the one thing rerank is clearly better
  at. A set where it does not hold up would send me back to dense.
- **A corpus with rare tokens dense misses.** Here dense already lands every acronym (DOMS,
  RHR, TDEE), so BM25 adds nothing. A product corpus full of SKUs or internal codes would
  make BM25/hybrid earn its place.

---

## The improvement (answer this one too)

**The call:** "Improve" means a change you can measure, not a feature you added.
Pick one: tune the candidate pool size, swap the dense baseline for a real vector
DB, add the answer-level safety gate (Session 7's `assert_test` on the two
`red_flag` cases, so the coach escalates chest pain / hopelessness instead of
giving routine advice), or change the chunking.

**What I changed:** the coach now retrieves through rerank instead of the dense baseline.
**Before -> after:** source precision@3 **59% -> 63%**, judged relevancy@3 **0.41 -> 0.46**
(0.50 on a second run), and the beginner/advanced near-duplicate gap goes from **1.03x
to 13x**. The cost is ~28 s per search on CPU.

I also tested the "tuned candidate pool" option and the result went against my hypothesis.
Shrinking the pool to 8 or 5 chunks cut latency 1.7-3.9x, but precision fell to 59% and
52% (pool 5 is *worse than dense*). Hybrid ranks a source's second chunk low, and a small
pool cuts it off before the reranker can lift it back. So I kept the full pool.

**Why these are the right numbers for this coach:** the coach answers only from what it
retrieves, so the share of on-topic text it is handed is what limits answer quality.
Recall can't see that here: it is 100% for everyone. The safety gate was not my
improvement, because both red-flag cases already escalate under the system prompt
(2/2 before, so there was nothing to move).
