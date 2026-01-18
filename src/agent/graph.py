"""LangGraph workflow definition for the Blossom Banking RAG agent."""

from __future__ import annotations

import logging
from typing import Any, Optional

from langchain_core.messages import HumanMessage
from langgraph.graph import END, StateGraph

from src.agent.nodes import (
    check_holidays,
    classify_intent,
    generate_answer,
    handle_out_of_scope,
    retrieve_documents,
    should_check_holidays,
    should_retrieve,
    stream_answer_tokens,
)
from src.agent.state import AgentState

logger = logging.getLogger(__name__)


def create_agent_graph() -> StateGraph:
    """Create and compile the LangGraph workflow.

    The workflow follows this pattern:
    1. Classify intent to determine if query is in scope
    2. If in scope, retrieve relevant documents
    3. Optionally check holidays if timing is relevant
    4. Generate final answer with citations
    5. If out of scope, provide redirect response

    Returns:
        Compiled LangGraph StateGraph
    """
    workflow = StateGraph(AgentState)

    workflow.add_node("classify_intent", classify_intent)
    workflow.add_node("retrieve", retrieve_documents)
    workflow.add_node("check_holidays", check_holidays)
    workflow.add_node("generate_answer", generate_answer)
    workflow.add_node("handle_out_of_scope", handle_out_of_scope)

    workflow.set_entry_point("classify_intent")

    workflow.add_conditional_edges(
        "classify_intent",
        should_retrieve,
        {
            "retrieve": "retrieve",
            "out_of_scope": "handle_out_of_scope",
        },
    )

    workflow.add_conditional_edges(
        "retrieve",
        should_check_holidays,
        {
            "check_holidays": "check_holidays",
            "generate": "generate_answer",
        },
    )

    workflow.add_edge("check_holidays", "generate_answer")

    workflow.add_edge("generate_answer", END)
    workflow.add_edge("handle_out_of_scope", END)

    return workflow.compile()


_agent_graph = None


def get_agent_graph() -> StateGraph:
    """Get or create the singleton agent graph."""
    global _agent_graph
    if _agent_graph is None:
        _agent_graph = create_agent_graph()
    return _agent_graph


async def run_agent(
    user_query: str,
    session_id: str | None = None,
    conversation_history: list | None = None,
) -> dict[str, Any]:
    """Run the agent with a user query.

    Args:
        user_query: The user's question
        session_id: Optional session ID for conversation tracking
        conversation_history: Previous messages for context

    Returns:
        Dictionary containing:
        - answer: The generated response
        - citations: List of source citations
        - tool_calls: List of tool calls made
        - intent: The classified intent
        - is_in_scope: Whether the query was in scope
    """
    logger.info(f"Running agent for query: {user_query[:50]}...")

    graph = get_agent_graph()

    initial_state: AgentState = {
        "messages": [HumanMessage(content=user_query)],
        "user_query": user_query,
        "conversation_history": conversation_history or [],
        "intent": None,
        "is_in_scope": True,
        "retrieved_docs": [],
        "citations": [],
        "tool_calls": [],
        "final_answer": None,
        "error": None,
    }

    try:
        final_state = await graph.ainvoke(initial_state)

        return {
            "answer": final_state.get("final_answer", ""),
            "citations": final_state.get("citations", []),
            "tool_calls": final_state.get("tool_calls", []),
            "intent": final_state.get("intent"),
            "is_in_scope": final_state.get("is_in_scope", True),
            "error": final_state.get("error"),
        }

    except Exception as e:
        logger.error(f"Error running agent: {e}")
        return {
            "answer": (
                "I apologize, but I encountered an error processing your request. "
                "Please try again or contact us at 1-800-555-BANK for assistance."
            ),
            "citations": [],
            "tool_calls": [],
            "intent": None,
            "is_in_scope": True,
            "error": str(e),
        }


async def stream_agent(
    user_query: str,
    session_id: str | None = None,
):
    """Stream the agent's response for real-time updates.

    Yields:
        Dictionary events with updates from each node
    """
    logger.info(f"Streaming agent for query: {user_query[:50]}...")

    graph = get_agent_graph()

    initial_state: AgentState = {
        "messages": [HumanMessage(content=user_query)],
        "user_query": user_query,
        "intent": None,
        "is_in_scope": True,
        "retrieved_docs": [],
        "citations": [],
        "tool_calls": [],
        "final_answer": None,
        "error": None,
    }

    try:
        async for event in graph.astream(initial_state):
            for node_name, node_output in event.items():
                yield {
                    "node": node_name,
                    "output": node_output,
                }

    except Exception as e:
        logger.error(f"Error streaming agent: {e}")
        yield {
            "node": "error",
            "output": {"error": str(e)},
        }


async def stream_agent_with_tokens(
    user_query: str,
    session_id: str | None = None,
    conversation_history: list | None = None,
):
    """Stream the agent's response with real token-level streaming.

    First runs classification and retrieval, then streams answer tokens.

    Yields:
        Dictionary events with:
        - type: "node" | "token" | "citation" | "end"
        - content: The content of the event
    """
    logger.info(f"Streaming agent with tokens for: {user_query[:50]}...")

    initial_state: AgentState = {
        "messages": [HumanMessage(content=user_query)],
        "user_query": user_query,
        "conversation_history": conversation_history or [],
        "intent": None,
        "is_in_scope": True,
        "retrieved_docs": [],
        "citations": [],
        "tool_calls": [],
        "final_answer": None,
        "error": None,
    }

    try:
        # Step 1: Classify intent
        intent_result = await classify_intent(initial_state)
        initial_state.update(intent_result)
        yield {"type": "node", "node": "classify_intent", "data": {"intent": intent_result.get("intent")}}

        # Step 2: Check if in scope
        if not initial_state.get("is_in_scope", True):
            yield {"type": "node", "node": "out_of_scope", "data": {}}
            # Stream out of scope response
            async for token_event in stream_answer_tokens(initial_state):
                yield {"type": "token", "content": token_event.get("content", "")}
            yield {"type": "end", "data": {}}
            return

        # Step 3: Retrieve documents
        retrieval_result = await retrieve_documents(initial_state)
        initial_state.update(retrieval_result)
        yield {
            "type": "node",
            "node": "retrieve",
            "data": {"doc_count": len(retrieval_result.get("retrieved_docs", []))}
        }

        # Step 4: Check holidays if needed
        holidays_result = await check_holidays(initial_state)
        initial_state.update(holidays_result)
        if holidays_result.get("tool_calls"):
            yield {
                "type": "node",
                "node": "check_holidays",
                "data": {"tool_called": True}
            }

        # Step 5: Stream the answer tokens
        yield {"type": "node", "node": "generate_answer", "data": {"streaming": True}}

        full_answer = ""
        async for token_event in stream_answer_tokens(initial_state):
            if token_event.get("type") == "token":
                full_answer += token_event.get("content", "")
                yield {"type": "token", "content": token_event.get("content", "")}
            elif token_event.get("type") == "error":
                yield {"type": "error", "content": token_event.get("content", "")}

        # Step 6: Extract and send citations
        from src.agent.nodes import _extract_citations
        citations = _extract_citations(full_answer, initial_state.get("retrieved_docs", []))

        for citation in citations:
            yield {"type": "citation", "data": citation}

        yield {"type": "end", "data": {"answer_length": len(full_answer)}}

    except Exception as e:
        logger.error(f"Error streaming agent with tokens: {e}")
        yield {"type": "error", "content": str(e)}
