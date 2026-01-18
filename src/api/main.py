"""FastAPI application for the Blossom Banking Helper."""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from src.api.routes import router
from src.config import get_settings

settings = get_settings()

# Rate limiter configuration
limiter = Limiter(key_func=get_remote_address, default_limits=["60/minute"])

logging.basicConfig(
    level=getattr(logging, settings.log_level.upper()),
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler for startup and shutdown events."""
    logger.info("Starting Blossom Banking Helper API...")
    logger.info(f"LLM Model: {settings.llm_model}")
    logger.info(f"Embedding Model: {settings.embedding_model}")
    logger.info(f"Vector Store: {settings.chroma_persist_dir}")

    from src.retrieval.vectorstore import VectorStoreManager

    try:
        manager = VectorStoreManager()
        stats = manager.get_collection_stats()
        logger.info(f"Vector store initialized with {stats['document_count']} documents")
    except Exception as e:
        logger.warning(f"Could not initialize vector store: {e}")

    yield

    logger.info("Shutting down Blossom Banking Helper API...")


app = FastAPI(
    title="Blossom Banking Helper",
    description="""
    A RAG-powered assistant for banking login and security questions.

    ## Features
    - Answer questions about password reset, account lockouts, and MFA
    - Provide guidance on online banking enrollment
    - Help with device management and security settings
    - Check US federal holidays for business day calculations

    ## Authentication
    This is a demo API and does not require authentication.
    """,
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add rate limiter to app state and exception handler
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler for unhandled errors."""
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "detail": str(exc) if settings.api_debug else None,
        },
    )


app.include_router(router, prefix="/api/v1")

if settings.static_dir.exists():
    app.mount("/", StaticFiles(directory=str(settings.static_dir), html=True), name="static")


@app.get("/", include_in_schema=False)
async def root():
    """Root endpoint - redirect to docs or serve static files."""
    return {"message": "Blossom Banking Helper API", "docs": "/docs"}


def run_server():
    """Run the API server."""
    import uvicorn

    uvicorn.run(
        "src.api.main:app",
        host=settings.api_host,
        port=settings.api_port,
        reload=settings.api_debug,
    )


if __name__ == "__main__":
    run_server()
