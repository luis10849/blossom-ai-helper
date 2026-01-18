"""Node implementations for the LangGraph workflow."""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, List, Optional

from langchain_core.messages import AIMessage, HumanMessage
from langchain_openai import ChatOpenAI

from src.agent.cache import cached_intent, cached_response
from src.agent.prompts import (
    ANSWER_GENERATION_PROMPT,
    INTENT_CLASSIFICATION_PROMPT,
    OUT_OF_SCOPE_RESPONSE,
    SYSTEM_PROMPT,
)
from src.agent.state import AgentState, Citation, IntentClassification, ToolCallInfo
from src.config import get_settings
from src.retrieval.vectorstore import VectorStoreManager
from src.tools.holidays import HolidaysTool

logger = logging.getLogger(__name__)


def get_llm() -> ChatOpenAI:
    """Get the configured LLM instance with determinism knobs."""
    settings = get_settings()
    return ChatOpenAI(
        model=settings.llm_model,
        api_key=settings.openai_api_key,
        temperature=settings.llm_temperature,
        top_p=settings.llm_top_p,
    )


@cached_intent
async def classify_intent(state: AgentState) -> dict[str, Any]:
    """Classify the user's intent from their query.

    Determines:
    - What category the question falls into
    - Whether it's in scope for the banking assistant
    - If holiday/business day information might be needed
    """
    user_query = state["user_query"]
    conversation_history = state.get("conversation_history", [])
    logger.info(f"Classifying intent for: {user_query[:50]}...")

    llm = get_llm()

    # Build context from conversation history for follow-up questions
    history_context = ""
    if conversation_history:
        history_parts = []
        for msg in conversation_history[-4:]:  # Last 2 exchanges
            role = "User" if msg.type == "human" else "Assistant"
            # Truncate long messages
            content = msg.content[:300] + "..." if len(msg.content) > 300 else msg.content
            history_parts.append(f"{role}: {content}")
        history_context = "\n".join(history_parts)

    # Include history in the prompt if available
    if history_context:
        prompt = f"Previous conversation:\n{history_context}\n\nCurrent message: {user_query}\n\n" + INTENT_CLASSIFICATION_PROMPT.format(user_query=user_query)
    else:
        prompt = INTENT_CLASSIFICATION_PROMPT.format(user_query=user_query)

    try:
        response = await llm.ainvoke(prompt)
        content = response.content

        json_match = re.search(r"\{.*\}", content, re.DOTALL)
        if json_match:
            classification = json.loads(json_match.group())
        else:
            classification = {
                "intent": "general_security",
                "confidence": 0.5,
                "needs_holiday_check": False,
                "reasoning": "Could not parse classification",
            }

        intent = classification.get("intent", "general_security")
        is_in_scope = intent != "out_of_scope"

        logger.info(
            f"Intent: {intent}, in_scope: {is_in_scope}, "
            f"holiday_check: {classification.get('needs_holiday_check', False)}"
        )

        return {
            "intent": intent,
            "is_in_scope": is_in_scope,
            "tool_calls": [],
            "citations": [],
            "retrieved_docs": [],
        }

    except Exception as e:
        logger.error(f"Error classifying intent: {e}")
        return {
            "intent": "general_security",
            "is_in_scope": True,
            "error": str(e),
        }


async def retrieve_documents(state: AgentState) -> dict[str, Any]:
    """Retrieve relevant documents from the vector store.

    Optimized: Uses direct query instead of LLM-optimized query to reduce latency.
    """
    user_query = state["user_query"]
    intent = state.get("intent", "general_security")
    settings = get_settings()

    logger.info(f"Retrieving documents for query: {user_query[:50]}...")

    try:
        # Direct search without LLM query optimization (saves ~2s latency)
        search_query = f"{intent} {user_query}"

        manager = VectorStoreManager()
        docs = manager.similarity_search(search_query, k=settings.retrieval_top_k)

        logger.info(f"Retrieved {len(docs)} documents")

        return {"retrieved_docs": docs}

    except Exception as e:
        logger.error(f"Error retrieving documents: {e}")
        return {"retrieved_docs": [], "error": str(e)}


async def check_holidays(state: AgentState) -> dict[str, Any]:
    """Check for holidays if the query involves timing/business days."""
    user_query = state["user_query"].lower()

    timing_keywords = [
        "holiday",
        "business day",
        "when will",
        "how long",
        "next day",
        "weekend",
        "process",
        "expect",
    ]

    needs_holiday = any(kw in user_query for kw in timing_keywords)

    if not needs_holiday:
        logger.debug("No holiday check needed")
        return {"tool_calls": state.get("tool_calls", [])}

    logger.info("Checking holidays for timing-related query")

    try:
        result = await HolidaysTool.ainvoke(
            {"year": None, "check_next_business_day": True}
        )

        tool_call = ToolCallInfo(
            tool_name="HolidaysTool",
            tool_input={"check_next_business_day": True},
            tool_output=result,
        )

        existing_calls = state.get("tool_calls", [])
        return {"tool_calls": existing_calls + [tool_call]}

    except Exception as e:
        logger.error(f"Error checking holidays: {e}")
        return {"tool_calls": state.get("tool_calls", [])}


@cached_response
async def generate_answer(state: AgentState) -> dict[str, Any]:
    """Generate the final answer using retrieved context and tool results."""
    user_query = state["user_query"]
    retrieved_docs = state.get("retrieved_docs", [])
    tool_calls = state.get("tool_calls", [])
    is_in_scope = state.get("is_in_scope", True)
    conversation_history = state.get("conversation_history", [])

    logger.info("Generating answer...")

    if not is_in_scope:
        topic = _extract_topic(user_query)
        answer = OUT_OF_SCOPE_RESPONSE.format(topic=topic)
        return {
            "final_answer": answer,
            "citations": [],
            "messages": [AIMessage(content=answer)],
        }

    context_parts = []
    for i, doc in enumerate(retrieved_docs, 1):
        source = doc.metadata.get("source", "unknown")
        section = doc.metadata.get("section_heading", "")
        content = doc.page_content
        context_parts.append(f"[Source {i}: {source}]\n{section}\n{content}\n")

    context = "\n---\n".join(context_parts) if context_parts else "No relevant documentation found."

    tool_results = ""
    if tool_calls:
        tool_results = "\n".join(
            f"[{tc['tool_name']}]: {tc['tool_output']}" for tc in tool_calls
        )
    else:
        tool_results = "No tools were called."

    llm = get_llm()

    # Build messages with conversation history
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]

    # Add conversation history for context
    for msg in conversation_history[-6:]:  # Last 3 exchanges (6 messages)
        role = "user" if msg.type == "human" else "assistant"
        messages.append({"role": role, "content": msg.content})

    # Add current query with context
    messages.append({
        "role": "user",
        "content": ANSWER_GENERATION_PROMPT.format(
            context=context,
            tool_results=tool_results,
            user_query=user_query,
        ),
    })

    try:
        response = await llm.ainvoke(messages)
        answer = response.content

        citations = _extract_citations(answer, retrieved_docs)

        logger.info(f"Generated answer with {len(citations)} citations")

        return {
            "final_answer": answer,
            "citations": citations,
            "messages": [AIMessage(content=answer)],
        }

    except Exception as e:
        logger.error(f"Error generating answer: {e}")
        error_response = (
            "I apologize, but I'm having trouble processing your request right now. "
            "Please try again in a moment, or contact us at 1-800-555-BANK for immediate assistance."
        )
        return {
            "final_answer": error_response,
            "citations": [],
            "error": str(e),
            "messages": [AIMessage(content=error_response)],
        }


async def handle_out_of_scope(state: AgentState) -> dict[str, Any]:
    """Handle queries that are out of scope."""
    user_query = state["user_query"]
    topic = _extract_topic(user_query)

    answer = OUT_OF_SCOPE_RESPONSE.format(topic=topic)

    return {
        "final_answer": answer,
        "citations": [],
        "messages": [AIMessage(content=answer)],
    }


def _extract_topic(query: str) -> str:
    """Extract a simple topic description from an out-of-scope query."""
    query_lower = query.lower()

    topic_mappings = {
        "balance": "account balances",
        "transaction": "transactions",
        "transfer": "money transfers",
        "loan": "loans",
        "credit card": "credit cards",
        "mortgage": "mortgages",
        "interest": "interest rates",
        "statement": "account statements",
        "check": "checks",
        "deposit": "deposits",
        "withdraw": "withdrawals",
        "atm": "ATM services",
        "branch": "branch information",
    }

    for keyword, topic in topic_mappings.items():
        if keyword in query_lower:
            return topic

    return "your inquiry"


def _extract_citations(answer: str, docs: list) -> list[Citation]:
    """Extract citations from the answer based on source documents."""
    citations = []
    seen_sources = set()

    for doc in docs:
        source = doc.metadata.get("source", "unknown")
        if source in seen_sources:
            continue

        content_preview = doc.page_content[:200] + "..." if len(doc.page_content) > 200 else doc.page_content

        keywords = _get_keywords_from_doc(doc)
        if any(kw.lower() in answer.lower() for kw in keywords):
            citations.append(
                Citation(
                    source=source,
                    content=content_preview,
                    page_number=doc.metadata.get("page_number"),
                    section=doc.metadata.get("section_heading"),
                )
            )
            seen_sources.add(source)

    return citations


def _get_keywords_from_doc(doc) -> list[str]:
    """Extract keywords from a document for citation matching."""
    content = doc.page_content.lower()
    keywords = []

    important_terms = [
        "password", "lockout", "locked", "unlock", "mfa", "verification",
        "code", "device", "remember", "enroll", "sign up", "username",
        "pin", "phone banking", "security", "reset", "expire", "timeout",
    ]

    for term in important_terms:
        if term in content:
            keywords.append(term)

    return keywords


async def stream_answer_tokens(state: AgentState):
    """Stream answer tokens for real-time response.

    Yields individual tokens as they are generated by the LLM.
    """
    user_query = state["user_query"]
    retrieved_docs = state.get("retrieved_docs", [])
    tool_calls = state.get("tool_calls", [])
    is_in_scope = state.get("is_in_scope", True)
    conversation_history = state.get("conversation_history", [])

    if not is_in_scope:
        topic = _extract_topic(user_query)
        answer = OUT_OF_SCOPE_RESPONSE.format(topic=topic)
        for char in answer:
            yield {"type": "token", "content": char}
        return

    # Build context
    context_parts = []
    for i, doc in enumerate(retrieved_docs, 1):
        source = doc.metadata.get("source", "unknown")
        section = doc.metadata.get("section_heading", "")
        content = doc.page_content
        context_parts.append(f"[Source {i}: {source}]\n{section}\n{content}\n")

    context = "\n---\n".join(context_parts) if context_parts else "No relevant documentation found."

    tool_results = ""
    if tool_calls:
        tool_results = "\n".join(
            f"[{tc['tool_name']}]: {tc['tool_output']}" for tc in tool_calls
        )
    else:
        tool_results = "No tools were called."

    llm = get_llm()

    # Build messages with conversation history
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]

    # Add conversation history for context
    for msg in conversation_history[-6:]:  # Last 3 exchanges
        role = "user" if msg.type == "human" else "assistant"
        messages.append({"role": role, "content": msg.content})

    messages.append({
        "role": "user",
        "content": ANSWER_GENERATION_PROMPT.format(
            context=context,
            tool_results=tool_results,
            user_query=user_query,
        ),
    })

    try:
        async for chunk in llm.astream(messages):
            if chunk.content:
                yield {"type": "token", "content": chunk.content}
    except Exception as e:
        logger.error(f"Error streaming answer: {e}")
        yield {"type": "error", "content": str(e)}


def should_retrieve(state: AgentState) -> str:
    """Determine if we should retrieve documents."""
    if not state.get("is_in_scope", True):
        return "out_of_scope"
    return "retrieve"


def should_check_holidays(state: AgentState) -> str:
    """Determine if we should check holidays."""
    user_query = state.get("user_query", "").lower()

    timing_keywords = [
        "holiday", "business day", "when will", "how long",
        "next day", "weekend", "process", "expect",
    ]

    if any(kw in user_query for kw in timing_keywords):
        return "check_holidays"
    return "generate"
