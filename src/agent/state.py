"""Agent state definition for LangGraph workflow."""

from __future__ import annotations

from typing import Annotated, Any, List, Literal, Optional

from langchain_core.documents import Document
from langchain_core.messages import BaseMessage
from langgraph.graph import add_messages
from typing_extensions import TypedDict


class Citation(TypedDict):
    """Represents a citation from the knowledge base."""

    source: str
    content: str
    page_number: Optional[int]
    section: Optional[str]


class ToolCallInfo(TypedDict):
    """Information about a tool call."""

    tool_name: str
    tool_input: dict
    tool_output: str


class AgentState(TypedDict):
    """State for the Blossom Banking RAG agent.

    Attributes:
        messages: Conversation history with add_messages reducer
        user_query: The current user query being processed
        conversation_history: Previous conversation messages for context
        intent: Classified intent of the user query
        is_in_scope: Whether the query is in scope for the banking assistant
        retrieved_docs: Documents retrieved from the vector store
        citations: Extracted citations for the response
        tool_calls: Information about any tool calls made
        final_answer: The generated answer to return to the user
        error: Any error message if something went wrong
    """

    messages: Annotated[List[BaseMessage], add_messages]
    user_query: str
    conversation_history: List[BaseMessage]
    intent: Optional[str]
    is_in_scope: bool
    retrieved_docs: List[Document]
    citations: List[Citation]
    tool_calls: List[ToolCallInfo]
    final_answer: Optional[str]
    error: Optional[str]


class IntentClassification(TypedDict):
    """Result of intent classification."""

    intent: Literal[
        "password_reset",
        "account_lockout",
        "mfa_issue",
        "device_management",
        "enrollment",
        "username_recovery",
        "phone_banking",
        "general_security",
        "business_hours",
        "out_of_scope",
    ]
    confidence: float
    needs_holiday_check: bool
    reasoning: str


INTENT_DESCRIPTIONS = {
    "password_reset": "User needs help resetting or changing their password",
    "account_lockout": "User is locked out of their account after failed attempts",
    "mfa_issue": "User having issues with verification codes or MFA",
    "device_management": "Questions about trusted devices, remember this device",
    "enrollment": "Help with signing up for online banking access",
    "username_recovery": "User forgot their username",
    "phone_banking": "Phone banking PIN, access, or lockout issues",
    "general_security": "General questions about security policies or features",
    "business_hours": "Questions about when actions will be processed",
    "out_of_scope": "Query is not related to login/security topics",
}
