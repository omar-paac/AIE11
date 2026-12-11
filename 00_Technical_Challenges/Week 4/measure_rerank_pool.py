"""Step 4 measurement: does a smaller rerank candidate pool keep quality and cut latency?

    uv run python measure_rerank_pool.py 20 8 5

For each candidate_k: rerank latency per query, recall@1 and @3, judged contextual
relevancy @3, and the beginner-vs-advanced score margin on the near-duplicate query.
Each query is retrieved once per pool size and cached, so the judge reuses the same hits.
"""

import sys
import time

from dotenv import load_dotenv

from coach_retrieval.corpus import load_corpus
from coach_retrieval.evaluate import contextual_relevancy, load_eval_cases, recall_at_k
from coach_retrieval.models import embedder, judge_model
from coach_retrieval.retrievers import (
    build_bm25_retriever,
    build_dense_retriever,
    build_hybrid_retriever,
    build_rerank_retriever,
    load_reranker,
)

load_dotenv()
corpus = load_corpus()
cases = [c for c in load_eval_cases() if not c.red_flag]
hybrid = build_hybrid_retriever(build_dense_retriever(corpus, embedder()), build_bm25_retriever(corpus))
reranker = load_reranker()
NEAR_DUP = "a gentle knee-friendly workout to start with"

print(f"{len(corpus)} chunks, {len(cases)} scored cases, judge {judge_model()}\n")
for candidate_k in map(int, sys.argv[1:]):
    rerank = build_rerank_retriever(hybrid, reranker, candidate_k=candidate_k)
    cache, seconds = {}, []
    for q in [c.query for c in cases] + [NEAR_DUP]:
        t = time.perf_counter()
        cache[q] = rerank(q, 3)
        seconds.append(time.perf_counter() - t)

    def cached(query, k):
        return cache[query][:k]

    top = cache[NEAR_DUP]
    beginner = max(h.score for h in top if h.source == "exercise_beginner")
    advanced = max((h.score for h in top if h.source == "exercise_advanced"), default=0.0)
    print(
        f"candidate_k={candidate_k:>2}  pool={min(candidate_k, len(corpus)):>2} chunks"
        f"  latency={sum(seconds) / len(seconds):5.1f} s/query"
        f"  recall@1={recall_at_k(cached, cases, 1):.0%}  recall@3={recall_at_k(cached, cases, 3):.0%}"
        f"  relevancy@3={contextual_relevancy(cached, cases, judge_model(), k=3):.2f}"
        f"  near-dup beginner {beginner:.3f} vs advanced {advanced:.3f}",
        flush=True,
    )
