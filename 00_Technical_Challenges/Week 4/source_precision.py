"""Deterministic check behind the judged score: what share of the top-k chunks come
from the labelled source?  (Recall@k is saturated at 100% on this eval set, and the
LLM judge is noisy run to run; this number has neither problem.)

    uv run python source_precision.py 3 20 8 5

Args: k, then the rerank candidate_k values to try.
"""

import sys

from dotenv import load_dotenv

from coach_retrieval.corpus import load_corpus
from coach_retrieval.evaluate import load_eval_cases
from coach_retrieval.models import embedder
from coach_retrieval.retrievers import (
    build_bm25_retriever,
    build_dense_retriever,
    build_hybrid_retriever,
    build_rerank_retriever,
    load_reranker,
)

load_dotenv()
k, pools = int(sys.argv[1]), [int(p) for p in sys.argv[2:]]
corpus = load_corpus()
cases = [c for c in load_eval_cases() if not c.red_flag]
dense = build_dense_retriever(corpus, embedder())
bm25 = build_bm25_retriever(corpus)
hybrid = build_hybrid_retriever(dense, bm25)
reranker = load_reranker()

retrievers = {"dense": dense, "bm25": bm25, "hybrid": hybrid}
for p in pools:
    retrievers[f"rerank(pool={p})"] = build_rerank_retriever(hybrid, reranker, candidate_k=p)

print(f"source precision@{k}: share of the top-{k} chunks from the labelled source ({len(cases)} cases)\n")
for name, retrieve in retrievers.items():
    on_topic = sum(h.source in c.relevant_sources for c in cases for h in retrieve(c.query, k))
    print(f"  {name:>16}  {on_topic}/{len(cases) * k} = {on_topic / (len(cases) * k):.0%}", flush=True)
