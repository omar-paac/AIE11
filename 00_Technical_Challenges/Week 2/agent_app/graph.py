"""Stage 3: the agent loop, built from scratch with LangGraph.

YOUR CODE GOES HERE. `should_continue` and `build_agent_graph` raise NotImplementedError.

This is the Session 4 notebook, Task 2 and Task 5 — the ReAct loop as an explicit graph.
`AgentState`, the system prompt, and the model name are given. The two things you write are
the router (the one real decision in any agent) and the graph that wires it together.
"""

from typing import Annotated, Literal, TypedDict

from langchain_core.messages import AIMessage, BaseMessage, SystemMessage
from langchain_core.runnables import Runnable
from langchain_core.tools import BaseTool
from langchain_openai import ChatOpenAI
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from pydantic import BaseModel, Field

from .index import CHAT_MODEL
from .tools import WELLNESS_SEARCH_TOOL_NAME

SYSTEM_PROMPT = (
    "You are a supportive wellness assistant with a health & wellness knowledge base.\n"
    "- For questions about health, fitness, nutrition, sleep, or stress, ALWAYS call the "
    "search_wellness_knowledge tool first and answer from what it returns.\n"
    "- If the knowledge base doesn't cover it, say so honestly rather than guessing. For current "
    "information it can't contain (recent research, today's conditions), use the web search tool "
    "if one is available.\n"
    "- For anything else, just answer directly.\n"
    "- Be encouraging, and remind users to consult a professional for medical concerns."
)

# Step 4 (structured output): after a guide search, a "respond" node rewrites the answer
# from the search results only, and says which chunks it used.
RESPOND_PROMPT = (
    "Answer the user's question using ONLY facts stated in the search results below.\n"
    "- Do not add numbers, doses, timings, or advice from your own knowledge.\n"
    "- If the results cover only part of the question, say what they say and that the guide "
    "doesn't cover the rest.\n"
    "- in_guide: true only if the search results contain the facts your answer states.\n"
    "- used_chunk_ids: the chunk_id of every search result your answer uses.\n"
    "- Keep a supportive tone."
)

DECLINE = (
    "I couldn't find that in the wellness guide, so I won't guess. "
    "A doctor or pharmacist is the right person to ask."
)


class GroundedAnswer(BaseModel):
    """The final answer, checked against the search results."""

    answer: str = Field(description="The answer, using only facts from the search results.")
    in_guide: bool = Field(description="True only if the search results contain the facts the answer states.")
    used_chunk_ids: list[int] = Field(description="The chunk_id of each search result the answer uses.")


class AgentState(TypedDict):
    """The agent's whole memory: a list of messages, appended to as it loops."""

    messages: Annotated[list[BaseMessage], add_messages]
    grounded: GroundedAnswer  # set by the respond node; missing when the guide wasn't searched


def should_continue(state: AgentState) -> Literal["tools", "respond", "end"]:
    """Route to the tools node if the model requested a tool; otherwise finish.

    Returns:
        "tools" if the last message has tool calls, "end" otherwise.

    This function is the decision `create_agent` made for you in Session 3. Look at the last
    message in `state["messages"]` and check its `.tool_calls`.
    """
    last_message = state["messages"][-1]
    if getattr(last_message, "tool_calls", None):
        return "tools"
    # The agent is done. If it searched the guide, check the answer against the results first.
    searched = any(m.type == "tool" and m.name == WELLNESS_SEARCH_TOOL_NAME for m in state["messages"])
    if searched:
        return "respond"
    return "end"


def build_agent_graph(tools: list[BaseTool]) -> Runnable:
    """Wire the ReAct loop and compile it.

    Args:
        tools: the tools the agent may call. `service.build_agent` passes the wellness search
            tool from tools.make_search_tool(), plus the optional web search tool when a
            `TAVILY_API_KEY` is set. You don't special-case them — bind and route the whole list.

    Returns:
        A compiled LangGraph you can `.invoke({"messages": [...]})`.

    The recipe, straight from Session 4 Task 2 (steps 1-4) — note it binds a *list* of tools,
    exactly like the notebook's `rag_tools`:
      1. Build the model and bind the tools:
             llm = ChatOpenAI(model=CHAT_MODEL, temperature=0)
             llm_with_tools = llm.bind_tools(tools)
      2. Define the agent node — a function that prepends SystemMessage(SYSTEM_PROMPT) to
         state["messages"], calls llm_with_tools, and returns {"messages": [response]}.
      3. Make the tools node with `ToolNode(tools)`.
      4. Build a StateGraph(AgentState): add "agent" and "tools" nodes, edge START->agent,
         a conditional edge from "agent" using should_continue ({"tools": "tools", "end": END}),
         and an edge "tools"->"agent" (the loop). `.compile()` and return it.

    Hint: define the agent node as a closure *inside* this function so it can see
    `llm_with_tools`. That mirrors the notebook, where the node read a module-level binding.

    Guardrail worth knowing: a compiled graph takes a `recursion_limit` at invoke time, so a
    confused loop stops instead of running forever. Bounding it cleanly is a Step 4 option.
    """
    # 1. The model, told which tools exist.
    llm = ChatOpenAI(model=CHAT_MODEL, temperature=0)
    llm_with_tools = llm.bind_tools(tools)

    # 2. The agent node: system prompt + history in, one new reply out.
    #    Only the reply is returned; add_messages appends it to the history.
    def agent(state: AgentState) -> dict:
        messages = [SystemMessage(SYSTEM_PROMPT)] + state["messages"]
        response = llm_with_tools.invoke(messages)
        return {"messages": [response]}

    # Step 4. The respond node: the same model, but it must reply with a GroundedAnswer object.
    #    It sees the question and the search results, not the agent's draft answer
    #    (state["messages"][:-1]), so the draft's outside facts can't leak back in.
    grounded_llm = llm.with_structured_output(GroundedAnswer)

    def respond(state: AgentState) -> dict:
        messages = [SystemMessage(RESPOND_PROMPT)] + state["messages"][:-1]
        grounded = grounded_llm.invoke(messages)
        # The code decides to decline, not the model: nothing in the guide -> fixed reply.
        answer = grounded.answer if grounded.in_guide else DECLINE
        return {"messages": [AIMessage(answer)], "grounded": grounded}

    # 3 + 4. The tools node, and the loop: START -> agent -> (tools -> agent)* -> respond -> END.
    graph = StateGraph(AgentState)
    graph.add_node("agent", agent)
    graph.add_node("tools", ToolNode(tools))
    graph.add_node("respond", respond)
    graph.add_edge(START, "agent")
    graph.add_conditional_edges("agent", should_continue, {"tools": "tools", "respond": "respond", "end": END})
    graph.add_edge("tools", "agent")
    graph.add_edge("respond", END)
    return graph.compile()
