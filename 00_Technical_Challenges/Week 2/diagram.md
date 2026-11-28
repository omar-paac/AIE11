# How a question becomes an answer

Two pictures: what happens once when the server starts, and what happens on every `POST /ask`.

**Legend**

- **$** in a box: a paid OpenAI call.
- Green boxes: my Step 4 change (structured output).
- Arrow labels: the data that moves along the arrow.

## 1. On startup (once)

`api.py` builds the agent when the server starts, so the first question doesn't wait for it.

```mermaid
flowchart LR
    txt[("data/HealthWellnessGuide.txt")]
    split["TextLoader + RecursiveCharacterTextSplitter<br/>500 characters, 100 overlap"]
    embed["$ OpenAI embeddings<br/>text-embedding-3-small<br/>first boot only"]
    qdrant[("Qdrant on disk<br/>qdrant_storage/")]
    agent["service.build_agent<br/>retriever, search tool, graph"]

    txt -->|"1 Document, 16,206 characters"| split
    split -->|"45 chunks, each with a chunk_id"| embed
    embed -->|"45 vectors of 1,536 numbers"| qdrant
    qdrant -->|"retriever, k=3"| agent

    classDef paid fill:#FFC145,color:#073B4C,stroke:#073B4C
    class embed paid
```

On later starts the collection already has 45 points, so nothing is embedded again.

## 2. On every question

```mermaid
flowchart TD
    browser(["Browser<br/>frontend/index.html"])

    subgraph api["api.py: the HTTP boundary"]
        post["POST /ask"]
        check{"Pydantic:<br/>a valid AskRequest?"}
        reject["422 error<br/>the agent never runs"]
        reply["JSON response"]
    end

    subgraph svc["service.py: answer_question"]
        wrap["Wrap the question<br/>in a HumanMessage"]
        shape["Build the trace<br/>keep only sources in used_chunk_ids<br/>build the AskResponse"]
    end

    subgraph lg["graph.py: the LangGraph loop"]
        start((START))
        agentnode["agent node<br/>$ chat call, gpt-5.4-mini with tools"]
        router{"should_continue"}
        tools["tools node<br/>search_wellness_knowledge"]
        respond["respond node<br/>$ chat call, structured output<br/>GroundedAnswer"]
        decline{"in_guide?"}
        finish((END))
    end

    subgraph idx["index.py: the retriever"]
        embedq["$ embed the query<br/>text-embedding-3-small"]
        search[("Qdrant similarity search<br/>local, free")]
    end

    browser -->|"JSON: question, k"| post
    post --> check
    check -->|"no"| reject
    check -->|"yes: AskRequest"| wrap
    wrap -->|"messages: HumanMessage"| start
    start --> agentnode
    agentnode -->|"AIMessage"| router
    router -->|"tool_calls: go to tools"| tools
    tools -->|"query text"| embedq
    embedq -->|"vector of 1,536 numbers"| search
    search -->|"top 3 chunks"| tools
    tools -->|"ToolMessage: 3 chunks, each under a source line"| agentnode
    router -->|"no tool_calls, guide searched"| respond
    router -->|"no tool_calls, no search, e.g. 125 x 8"| finish
    respond -->|"GroundedAnswer: answer, in_guide, used_chunk_ids"| decline
    decline -->|"true: the model's answer"| finish
    decline -->|"false: the fixed decline"| finish
    finish -->|"messages + grounded"| shape
    shape -->|"AskResponse"| reply
    reply -->|"JSON: answer, used_retrieval, sources, trace"| browser

    classDef paid fill:#FFC145,color:#073B4C,stroke:#073B4C
    classDef step4 fill:#06D6A0,color:#073B4C,stroke:#073B4C
    class agentnode,embedq paid
    class respond,decline,shape step4
```

## Paid calls per question

| Question type | Chat calls | Embedding calls |
|---|---|---|
| Wellness question (searches the guide) | 3: agent asks for the search, agent drafts, respond rewrites | 1: the query |
| Anything else (e.g. 125 x 8) | 1: the agent answers directly | 0 |

Before Step 4, a wellness question took 2 chat calls. The respond node adds the third.

## Two things the picture shows that the code hides

- `k` in the request is checked by Pydantic (1 to 10) but not used: the retriever's k=3 is set once at startup.
- The respond node never sees the agent's draft answer, only the question and the search results, so facts the model added from its own knowledge can't leak into the final answer.
