"""Pydantic models for API request/response schemas."""

from __future__ import annotations

from typing import Any, Literal, Optional, List

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    """Request schema for chat endpoint."""

    message: str = Field(
        ...,
        min_length=1,
        max_length=2000,
        description="The user's message",
        examples=["I got locked out of my account after entering the wrong password"],
    )
    session_id: str | None = Field(
        default=None,
        description="Optional session ID for conversation tracking",
        examples=["session_123"],
    )
    user_type: Literal["member", "staff"] = Field(
        default="member",
        description="Type of user making the request",
    )


class Citation(BaseModel):
    """Citation from the knowledge base."""

    source: str = Field(..., description="Source document filename")
    content: str = Field(..., description="Relevant content excerpt")
    page_number: int | None = Field(None, description="Page number if from PDF")
    section: str | None = Field(None, description="Section heading if available")


class ToolCall(BaseModel):
    """Information about a tool call made during processing."""

    tool_name: str = Field(..., description="Name of the tool called")
    tool_input: dict[str, Any] = Field(..., description="Input parameters")
    tool_output: str = Field(..., description="Output from the tool")


class ChatResponse(BaseModel):
    """Response schema for chat endpoint."""

    answer: str = Field(..., description="The assistant's response")
    citations: list[Citation] = Field(
        default_factory=list,
        description="Sources used to generate the response",
    )
    tool_calls: list[ToolCall] = Field(
        default_factory=list,
        description="Tools that were called during processing",
    )
    intent: str | None = Field(None, description="Classified intent of the query")
    is_in_scope: bool = Field(True, description="Whether the query was in scope")
    timing_ms: int = Field(..., description="Processing time in milliseconds")
    session_id: str | None = Field(None, description="Session ID if provided")


class HealthResponse(BaseModel):
    """Response schema for health check endpoint."""

    status: Literal["healthy", "degraded", "unhealthy"] = Field(
        ..., description="Overall health status"
    )
    version: str = Field(..., description="API version")
    components: dict[str, str] = Field(
        default_factory=dict,
        description="Health status of individual components",
    )


class ErrorResponse(BaseModel):
    """Response schema for error responses."""

    error: str = Field(..., description="Error message")
    detail: str | None = Field(None, description="Additional error details")
    request_id: str | None = Field(None, description="Request ID for tracking")


class StreamEvent(BaseModel):
    """Event schema for SSE streaming."""

    event: Literal["start", "node", "token", "end", "error"] = Field(
        ..., description="Type of event"
    )
    data: dict[str, Any] = Field(..., description="Event data")
