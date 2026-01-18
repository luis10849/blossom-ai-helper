"""API routes for the Blossom Banking Helper."""

from __future__ import annotations

import json
import logging
import time
import uuid
from typing import AsyncGenerator, Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from slowapi import Limiter
from slowapi.util import get_remote_address

# Rate limiter for endpoints
limiter = Limiter(key_func=get_remote_address)

from src.agent.graph import run_agent, stream_agent, stream_agent_with_tokens
from src.agent.memory import get_memory
from src.api.models import (
    ChatRequest,
    ChatResponse,
    Citation,
    ErrorResponse,
    HealthResponse,
    StreamEvent,
    ToolCall,
)
from src.api.validators import get_validator
from src.config import get_settings
from src.retrieval.vectorstore import VectorStoreManager

logger = logging.getLogger(__name__)

router = APIRouter()

# Get singleton instances
memory = get_memory()
validator = get_validator()


@router.get(
    "/health",
    response_model=HealthResponse,
    tags=["Health"],
    summary="Health check endpoint",
)
async def health_check() -> HealthResponse:
    """Check the health of the API and its components."""
    components = {}

    try:
        manager = VectorStoreManager()
        stats = manager.get_collection_stats()
        if stats["document_count"] > 0:
            components["vectorstore"] = "healthy"
        else:
            components["vectorstore"] = "degraded (empty)"
    except Exception as e:
        logger.error(f"Vectorstore health check failed: {e}")
        components["vectorstore"] = "unhealthy"

    settings = get_settings()
    if settings.openai_api_key:
        components["openai"] = "configured"
    else:
        components["openai"] = "not configured"

    overall_status = "healthy"
    if "unhealthy" in components.values():
        overall_status = "unhealthy"
    elif "degraded" in str(components.values()) or "not configured" in components.values():
        overall_status = "degraded"

    return HealthResponse(
        status=overall_status,
        version="0.1.0",
        components=components,
    )


@router.post(
    "/chat",
    response_model=ChatResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Bad request"},
        429: {"model": ErrorResponse, "description": "Rate limit exceeded"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
    tags=["Chat"],
    summary="Send a message to the banking assistant",
)
@limiter.limit("10/minute")
async def chat(request: Request, chat_request: ChatRequest) -> ChatResponse:
    """Process a chat message and return the assistant's response.

    The assistant can help with:
    - Password reset and recovery
    - Account lockout issues
    - MFA and verification codes
    - Device management
    - Online banking enrollment
    - General security questions
    """
    start_time = time.time()
    request_id = str(uuid.uuid4())[:8]

    logger.info(f"[{request_id}] Chat request: {chat_request.message[:50]}...")

    # Validate input
    is_valid, error_msg, sanitized_message = validator.validate(chat_request.message)
    if not is_valid:
        logger.warning(f"[{request_id}] Validation failed: {error_msg}")
        raise HTTPException(
            status_code=400,
            detail=ErrorResponse(
                error="Invalid input",
                detail=error_msg,
                request_id=request_id,
            ).model_dump(),
        )

    # Get conversation history for context
    session_id = chat_request.session_id or str(uuid.uuid4())
    history = memory.get_history(session_id)

    try:
        result = await run_agent(
            user_query=sanitized_message,
            session_id=session_id,
            conversation_history=history,
        )

        timing_ms = int((time.time() - start_time) * 1000)

        citations = [
            Citation(
                source=c.get("source", ""),
                content=c.get("content", ""),
                page_number=c.get("page_number"),
                section=c.get("section"),
            )
            for c in result.get("citations", [])
        ]

        tool_calls = [
            ToolCall(
                tool_name=tc.get("tool_name", ""),
                tool_input=tc.get("tool_input", {}),
                tool_output=tc.get("tool_output", ""),
            )
            for tc in result.get("tool_calls", [])
        ]

        # Store exchange in memory
        memory.add_exchange(session_id, sanitized_message, result.get("answer", ""))

        logger.info(
            f"[{request_id}] Response generated in {timing_ms}ms, "
            f"intent={result.get('intent')}, citations={len(citations)}"
        )

        return ChatResponse(
            answer=result.get("answer", ""),
            citations=citations,
            tool_calls=tool_calls,
            intent=result.get("intent"),
            is_in_scope=result.get("is_in_scope", True),
            timing_ms=timing_ms,
            session_id=session_id,
        )

    except Exception as e:
        logger.error(f"[{request_id}] Error processing chat: {e}")
        raise HTTPException(
            status_code=500,
            detail=ErrorResponse(
                error="Failed to process message",
                detail=str(e),
                request_id=request_id,
            ).model_dump(),
        )


@router.get(
    "/chat/stream",
    tags=["Chat"],
    summary="Stream a chat response via Server-Sent Events",
)
async def chat_stream(
    message: str,
    session_id: Optional[str] = None,
) -> StreamingResponse:
    """Stream the assistant's response using Server-Sent Events.

    This endpoint provides real-time updates as the agent processes the query,
    including:
    - Intent classification
    - Document retrieval
    - Tool calls
    - Answer generation
    """
    request_id = str(uuid.uuid4())[:8]
    logger.info(f"[{request_id}] Stream request: {message[:50]}...")

    async def event_generator() -> AsyncGenerator[str, None]:
        start_time = time.time()

        yield _format_sse(
            StreamEvent(
                event="start",
                data={"request_id": request_id, "message": message[:50]},
            )
        )

        try:
            final_answer = None
            async for event in stream_agent(message, session_id):
                node = event.get("node", "unknown")
                output = event.get("output", {})

                if node == "generate_answer" and "final_answer" in output:
                    final_answer = output["final_answer"]

                yield _format_sse(
                    StreamEvent(
                        event="node",
                        data={
                            "node": node,
                            "intent": output.get("intent"),
                            "is_in_scope": output.get("is_in_scope"),
                            "citations_count": len(output.get("citations", [])),
                            "tool_calls_count": len(output.get("tool_calls", [])),
                        },
                    )
                )

            timing_ms = int((time.time() - start_time) * 1000)

            yield _format_sse(
                StreamEvent(
                    event="end",
                    data={
                        "answer": final_answer or "",
                        "timing_ms": timing_ms,
                    },
                )
            )

        except Exception as e:
            logger.error(f"[{request_id}] Stream error: {e}")
            yield _format_sse(
                StreamEvent(
                    event="error",
                    data={"error": str(e)},
                )
            )

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


def _format_sse(event: StreamEvent) -> str:
    """Format a StreamEvent as an SSE message."""
    return f"event: {event.event}\ndata: {json.dumps(event.data)}\n\n"


@router.get(
    "/chat/stream/tokens",
    tags=["Chat"],
    summary="Stream chat response with real token-level streaming",
)
async def chat_stream_tokens(
    message: str,
    session_id: Optional[str] = None,
) -> StreamingResponse:
    """Stream the assistant's response with real token-level streaming.

    This endpoint provides real-time token streaming as the LLM generates text,
    allowing for a more responsive chat experience.

    Events:
    - node: Processing steps (classify, retrieve, etc.)
    - token: Individual tokens as they're generated
    - citation: Source citations after answer completion
    - end: Stream complete
    """
    request_id = str(uuid.uuid4())[:8]
    logger.info(f"[{request_id}] Token stream request: {message[:50]}...")

    # Validate input
    is_valid, error_msg, sanitized_message = validator.validate(message)
    if not is_valid:
        logger.warning(f"[{request_id}] Validation failed: {error_msg}")

        async def error_stream():
            yield f"event: error\ndata: {json.dumps({'error': error_msg})}\n\n"

        return StreamingResponse(
            error_stream(),
            media_type="text/event-stream",
        )

    async def token_generator() -> AsyncGenerator[str, None]:
        start_time = time.time()

        # Get conversation history
        sid = session_id or str(uuid.uuid4())
        history = memory.get_history(sid)

        yield f"event: start\ndata: {json.dumps({'request_id': request_id})}\n\n"

        try:
            async for event in stream_agent_with_tokens(sanitized_message, sid, history):
                event_type = event.get("type", "unknown")

                if event_type == "node":
                    yield f"event: node\ndata: {json.dumps({'node': event.get('node'), 'data': event.get('data', {})})}\n\n"
                elif event_type == "token":
                    yield f"event: token\ndata: {json.dumps({'content': event.get('content', '')})}\n\n"
                elif event_type == "citation":
                    citation_data = event.get("data", {})
                    yield f"event: citation\ndata: {json.dumps(citation_data)}\n\n"
                elif event_type == "error":
                    yield f"event: error\ndata: {json.dumps({'error': event.get('content', '')})}\n\n"
                elif event_type == "end":
                    timing_ms = int((time.time() - start_time) * 1000)
                    yield f"event: end\ndata: {json.dumps({'timing_ms': timing_ms})}\n\n"

        except Exception as e:
            logger.error(f"[{request_id}] Token stream error: {e}")
            yield f"event: error\ndata: {json.dumps({'error': str(e)})}\n\n"

    return StreamingResponse(
        token_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get(
    "/stats",
    tags=["Admin"],
    summary="Get vector store statistics",
)
async def get_stats() -> dict:
    """Get statistics about the vector store and knowledge base."""
    try:
        manager = VectorStoreManager()
        return manager.get_collection_stats()
    except Exception as e:
        logger.error(f"Error getting stats: {e}")
        raise HTTPException(status_code=500, detail=str(e))
