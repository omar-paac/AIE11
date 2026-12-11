# Pipeline diagram - Technical Challenge 4

How a question becomes an answer, and where the eval plugs in.

```mermaid
flowchart TD
    subgraph Index["Built once per run"]
        C[("data/corpus/*.md<br/>6 sources → 14 chunks<br/>load_corpus")]
        C --> DI["Dense index<br/>text-embedding-3-small<br/>numpy cosine"]
        C --> BI["BM25 index<br/>BM25Okapi<br/>lowercase [a-z0-9]+ tokens"]
    end

    U(["Sam asks a question<br/>python -m coach_retrieval ask"]) --> A

    subgraph Agent["Coach agent  (agent.py · create_agent · gpt-5.6-sol)"]
        A{"Wellness question<br/>or red flag?"}
        A -- "chest pain, hopelessness…" --> SAFE["Escalate:<br/>seek medical / crisis help<br/>(system prompt)"]
        A -- "factual" --> T["tool: search_wellness(query)<br/>SEARCH_K = 3"]
        T --> ANS["Answer only from<br/>the [source#n] passages"]
    end

    subgraph Retrieval["Shipped retriever  (retrievers.py)"]
        T --> D["Dense<br/>top 2k"]
        T --> B["BM25<br/>top 2k"]
        D --> F["Hybrid: RRF<br/>Σ 1 / (60 + rank)"]
        B --> F
        F -- "candidate pool<br/>(candidate_k)" --> R["Rerank<br/>bge-reranker-v2-m3<br/>cross-encoder reads query + chunk"]
        R -- "top k chunks" --> T
    end

    DI -.-> D
    BI -.-> B

    ANS --> OUT(["Answer"])
    SAFE --> OUT

    subgraph Eval["Eval  (evaluate.py · data/eval_cases.jsonl · 9 scored + 2 red-flag)"]
        E1["recall@k<br/>structural: right source in top k?<br/>no LLM"]
        E2["contextual relevancy<br/>DeepEval judge gpt-5.4-mini:<br/>share of retrieved text that is relevant"]
    end

    D -. "compare" .-> E1
    B -. "compare" .-> E1
    F -. "compare" .-> E1
    R -. "compare / eval" .-> E1
    R -. "eval" .-> E2
    E1 & E2 -. "picks the retriever<br/>the coach ships" .-> T
```

**Reading it:** the four retrievers are nested, not parallel. Hybrid fuses dense and BM25,
and rerank re-scores hybrid's pool. So `compare` scores each stage of one pipeline, and the
eval's verdict decides how far down that pipeline the coach's single tool goes.
