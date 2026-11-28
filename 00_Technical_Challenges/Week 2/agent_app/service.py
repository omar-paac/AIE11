"""Stage 4: run the agent and shape its messages into the AskResponse contract.

`build_agent` is written for you (it just composes your three stubs). `answer_question`
is YOURS — and it is the real lesson of the week: an agent emits a sprawling list of
messages; an API promises one clean, validated object. You close that gap here.
"""

import re
from pathlib import Path

from langchain_core.messages import HumanMessage
from langchain_core.runnables import Runnable

from .graph import build_agent_graph
from .index import build_retriever
from .schemas import AskRequest, AskResponse, Source, TraceStep
from .tools import WELLNESS_SEARCH_TOOL_NAME, build_web_search_tool, make_search_tool

# The header line the search tool writes above each chunk: tools.SOURCE_LINE, as a regex.
# If you change SOURCE_LINE, change this too: it is the other half of the contract.
SOURCE_PATTERN = re.compile(r"\[source chunk_id=(\d+) score=(-?[\d.]+)\]\n")


def build_agent(corpus_path: Path, k: int = 3) -> Runnable:
    """Compose the three stubs into one ready agent. Called ONCE at startup by api.py.

    This is the plumbing that shows how your pieces fit: an index -> a tool over it ->
    a graph that can call the tools. It will raise NotImplementedError until the three
    stubs it calls are filled in.

    The agent gets a second source for free: `build_web_search_tool()` (written for you)
    returns a Tavily tool when `TAVILY_API_KEY` is set, and `None` otherwise. We append it to
    the tool list, so the agent can reach the live web the moment you add a key — and the graph
    needs no change, because `build_agent_graph` takes the whole list.
    """
    retriever = build_retriever(corpus_path, k=k)
    search_tool = make_search_tool(retriever)
    tools = [search_tool]
    web_search = build_web_search_tool()  # None unless TAVILY_API_KEY is set
    if web_search is not None:
        tools.append(web_search)
    return build_agent_graph(tools)


def answer_question(request: AskRequest, agent: Runnable) -> AskResponse:
    """Run the agent for one question and build the AskResponse.

    Args:
        request: the validated AskRequest (question + k).
        agent: the compiled graph from build_agent().

    Returns:
        An AskResponse: the final answer, whether retrieval was used, the cited sources,
        and the trace.

    Walk the message list the agent returns and pull four things out of it:

      result = agent.invoke({"messages": [HumanMessage(content=request.question)]})
      messages = result["messages"]

      1. answer         -> the last message's `.content`.
      2. trace          -> one TraceStep per interesting message: an AI message with
                           `.tool_calls` is a "agent" step whose detail names the tool and
                           args; a ToolMessage is a "tools" step whose detail is its result.
      3. used_retrieval -> True if the wellness search tool appears anywhere in the trace.
                           Match it by name: `tools.WELLNESS_SEARCH_TOOL_NAME`.
      4. sources        -> parse the ToolMessages. Each block the tool emitted starts with
                           `[source chunk_id=<n> score=<x>]` (see tools.SOURCE_LINE), followed
                           by the chunk text. Turn each block into a Source(chunk_id, score,
                           preview=<first ~160 chars>). This is exactly the structured-output
                           seam from the notebook: messy text in, typed objects out.

    If web search is enabled (a `TAVILY_API_KEY` is set), its ToolMessages show up in the trace
    too — but they don't match `SOURCE_LINE`, so a parser that keys off that prefix naturally
    skips them. That's correct: `sources` cite the guide; the web step is visible in `trace`.

    Hint: message role is `getattr(msg, "type", None)` -> "human" | "ai" | "tool". Tool calls
    live on `getattr(msg, "tool_calls", None)`. A ToolMessage carries `.name` and `.content`.
    Keep this function pure data-shaping — no model or retriever calls happen here.
    """
    result = agent.invoke({"messages": [HumanMessage(content=request.question)]})
    messages = result["messages"]

    trace = []
    sources = []
    used_retrieval = False

    for msg in messages:
        # The model asked for a tool: one "agent" step per call, naming the tool and its args.
        if msg.type == "ai" and msg.tool_calls:
            for call in msg.tool_calls:
                trace.append(TraceStep(node="agent", detail=f"called {call['name']}({call['args']})"))

        # A tool answered: one "tools" step with its result. Only the guide search has sources.
        elif msg.type == "tool":
            trace.append(TraceStep(node="tools", detail=msg.text))
            if msg.name == WELLNESS_SEARCH_TOOL_NAME:
                used_retrieval = True
                sources.extend(parse_sources(msg.text))

    # Step 4: the respond node said which chunks the answer uses. Keep only those
    # (none at all when it declined), so sources match the answer.
    grounded = result.get("grounded")
    if grounded is not None:
        used = set(grounded.used_chunk_ids) if grounded.in_guide else set()
        sources = [s for s in sources if s.chunk_id in used]
        trace.append(TraceStep(node="respond", detail=f"in_guide={grounded.in_guide}, used chunks {sorted(used)}"))

    # .text, not .content: content can be a list of blocks, and AskResponse.answer is a str.
    answer = messages[-1].text
    # Name the node that wrote the final answer: respond after a guide search, else the agent.
    trace.append(TraceStep(node="respond" if grounded else "agent", detail=f"answered: {answer[:160]}"))

    return AskResponse(answer=answer, used_retrieval=used_retrieval, sources=sources, trace=trace)


def parse_sources(tool_output: str) -> list[Source]:
    """Turn the search tool's text back into Source objects.

    Splitting on SOURCE_PATTERN gives:
        [text before the first header, id, score, chunk text, id, score, chunk text, ...]
    so every group of three after the first item is one chunk.
    """
    parts = SOURCE_PATTERN.split(tool_output)
    sources = []
    for i in range(1, len(parts), 3):
        chunk_id, score, text = parts[i], parts[i + 1], parts[i + 2]
        sources.append(Source(chunk_id=int(chunk_id), score=float(score), preview=text.strip()[:160]))
    return sources
